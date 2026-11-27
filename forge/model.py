"""Schema-constrained, metered access to a local Ollama model."""

import json
import os
import time
from pathlib import Path
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

DEFAULT_MODEL = "qwen2.5:3b"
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


def prompt(name: str) -> str:
    return (Path(__file__).parent / "prompts" / f"{name}.txt").read_text().strip()


class Ollama:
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
