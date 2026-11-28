"""Schema-constrained, metered access to local and hosted models."""

import json
import math
import os
import time
from pathlib import Path
from typing import Literal, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

DEFAULT_MODEL = "qwen2.5:3b"
GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_URL = "https://api.groq.com/openai/v1"
Provider = Literal["ollama", "groq"]
T = TypeVar("T", bound=BaseModel)


class ModelError(RuntimeError):
    pass


class InvalidOutput(ModelError):
    pass


class BudgetExhausted(ModelError):
    pass


class Budget:
    def __init__(self, *, tokens: int = 180_000, seconds: int = 600):
        self.token_limit = tokens
        self.second_limit = seconds
        self.started = time.monotonic()
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    @property
    def remaining_seconds(self) -> float:
        return self.second_limit - (time.monotonic() - self.started)

    def allowance(self, estimated_input: int, requested: int) -> int:
        remaining = self.token_limit - self.input_tokens - self.output_tokens - estimated_input
        if remaining < 32 or self.remaining_seconds <= 0:
            raise BudgetExhausted("The configured model token or wall-time budget is exhausted.")
        return min(remaining, requested)

    def metrics(self) -> dict[str, int | float]:
        return {
            "calls": self.calls, "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens, "token_limit": self.token_limit,
            "seconds": round(time.monotonic() - self.started, 2),
            "second_limit": self.second_limit,
        }


class Model(Protocol):
    model: str
    provider: Provider
    budget: Budget

    def available(self) -> bool: ...
    def ask(self, system: str, data: dict, schema: type[T], limit: int = 500) -> T: ...
    def close(self) -> None: ...


def model_name(provider: Provider) -> str:
    return GROQ_MODEL if provider == "groq" else DEFAULT_MODEL


def create_model(provider: Provider, model: str | None = None, budget: Budget | None = None) -> Model:
    name = model or model_name(provider)
    return Groq(name, budget) if provider == "groq" else Ollama(name, budget)


def prompt(name: str) -> str:
    return (Path(__file__).parent / "prompts" / f"{name}.txt").read_text().strip()


class Ollama:
    provider: Provider = "ollama"

    def __init__(self, model: str = DEFAULT_MODEL, budget: Budget | None = None):
        self.model = model
        self.budget = budget or Budget()
        self.url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        self.client = httpx.Client(trust_env=False)

    def close(self) -> None:
        self.client.close()

    def available(self) -> bool:
        try:
            response = self.client.get(f"{self.url}/api/tags", timeout=2)
            response.raise_for_status()
            return any(row["name"] == self.model for row in response.json()["models"])
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            return False

    def ask(self, system: str, data: dict, schema: type[T], limit: int = 500) -> T:
        content = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        output_schema = schema.model_json_schema()
        estimated = len((system + content + json.dumps(output_schema)).encode("utf-8")) + 250
        allowance = self.budget.allowance(estimated, limit)
        self.budget.calls += 1
        try:
            response = self.client.post(
                f"{self.url}/api/chat",
                json={
                    "model": self.model, "stream": False, "format": output_schema,
                    "options": {"temperature": 0, "seed": 41, "num_predict": allowance,
                                "num_ctx": 8192},
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": content}],
                    "keep_alive": "10m",
                },
                timeout=min(120, max(0.1, self.budget.remaining_seconds)),
            )
            response.raise_for_status()
            body = response.json()
        except httpx.TimeoutException as exc:
            if self.budget.remaining_seconds < 1:
                raise BudgetExhausted("Model request reached the run time limit.") from exc
            raise ModelError("Ollama timed out. Check that the local model can run on this machine.") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelError(f"Ollama request failed. Start Ollama and run ollama pull {self.model}.") from exc
        self.budget.input_tokens += int(body.get("prompt_eval_count", 0))
        self.budget.output_tokens += int(body.get("eval_count", 0))
        try:
            return schema.model_validate_json(body["message"]["content"])
        except (ValidationError, KeyError, TypeError) as exc:
            raise InvalidOutput("The model returned incomplete or invalid structured output.") from exc


def strict_schema(schema: dict) -> dict:
    """Map Pydantic schemas to Groq's strict, all-fields-required subset."""
    result = {key: schema[key] for key in ("type", "$ref", "enum") if key in schema}
    if "const" in schema:
        result["enum"] = [schema["const"]]
    for key in ("$defs", "properties"):
        if key in schema:
            result[key] = {name: strict_schema(node) for name, node in schema[key].items()}
    for key in ("anyOf", "oneOf", "allOf"):
        if key in schema:
            result[key] = [strict_schema(node) for node in schema[key]]
    if isinstance(schema.get("items"), dict):
        result["items"] = strict_schema(schema["items"])
    if schema.get("type") == "object":
        result["additionalProperties"] = False
        result["required"] = list(result.get("properties", {}))
    return result


def retry_delay(header: str | None) -> float:
    try:
        delay = float(header) if header else 3.0
        return max(0.5, delay) if math.isfinite(delay) else 3.0
    except ValueError:
        return 3.0


class Groq:
    provider: Provider = "groq"

    def __init__(self, model: str = GROQ_MODEL, budget: Budget | None = None):
        self.model = model
        self.budget = budget or Budget()
        self.key = os.getenv("GROQ_API_KEY", "").strip()
        self.client = httpx.Client(
            base_url=GROQ_URL + "/", headers={"Authorization": f"Bearer {self.key}"}, trust_env=False
        )

    def close(self) -> None:
        self.client.close()

    def available(self) -> bool:
        if not self.key:
            return False
        try:
            response = self.client.get("models", timeout=3)
            response.raise_for_status()
            return any(row["id"] == self.model for row in response.json()["data"])
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            return False

    def ask(self, system: str, data: dict, schema: type[T], limit: int = 500) -> T:
        if not self.key:
            raise ModelError("Set GROQ_API_KEY on the server to use hosted inference.")
        content = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        output_schema = strict_schema(schema.model_json_schema())
        estimated = len((system + content + json.dumps(output_schema)).encode("utf-8")) + 250
        allowance = self.budget.allowance(estimated, limit + 512)
        payload = {
            "model": self.model, "stream": False, "temperature": 0,
            "max_completion_tokens": allowance, "reasoning_effort": "low",
            "include_reasoning": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": schema.__name__, "strict": True, "schema": output_schema,
            }},
        }
        for attempt in range(4):
            if self.budget.remaining_seconds <= 0:
                raise BudgetExhausted("Model request reached the run time limit.")
            self.budget.calls += 1
            try:
                response = self.client.post("chat/completions", json=payload,
                                            timeout=min(120, self.budget.remaining_seconds))
                if response.status_code == 429:
                    delay = retry_delay(response.headers.get("Retry-After"))
                    if attempt == 3 or delay + 1 >= self.budget.remaining_seconds:
                        raise ModelError("Groq rate limit reached. Try again after the free quota resets.")
                    time.sleep(delay)
                    continue
                response.raise_for_status()
                body = response.json()
                break
            except httpx.TimeoutException as exc:
                if self.budget.remaining_seconds < 1:
                    raise BudgetExhausted("Model request reached the run time limit.") from exc
                raise ModelError("The Groq model request timed out. Try again.") from exc
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in {401, 403}:
                    raise ModelError("Groq rejected the server credentials. Check GROQ_API_KEY.") from exc
                raise ModelError(f"Groq rejected the model request (HTTP {exc.response.status_code}).") from exc
            except (httpx.HTTPError, ValueError) as exc:
                raise ModelError("The Groq model is unavailable. Try again.") from exc
        try:
            usage = body["usage"]
            self.budget.input_tokens += int(usage["prompt_tokens"])
            self.budget.output_tokens += int(usage["completion_tokens"])
            return schema.model_validate_json(body["choices"][0]["message"]["content"])
        except (ValidationError, IndexError, KeyError, TypeError, ValueError) as exc:
            raise InvalidOutput("The model returned incomplete or invalid structured output.") from exc
