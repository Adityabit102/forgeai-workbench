"""Bounded tools. Definitions grant access and user intent triggers execution."""

import ast
import datetime as dt
import math
import operator
import re

import httpx

from forge.corpus import Index, normalized, terms
from forge.schemas import Citation, Reply, Retrieval, ToolName

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Mod: operator.mod}
NATURAL_EXPRESSION = re.compile(r"-?\d+(?:\.\d+)?(?:\s*[-+*/%x×÷]\s*-?\d+(?:\.\d+)?)+", re.I)
WEATHER = re.compile(r"(?:^/weather\s+|\b(?:weather|temperature)\b.*?)(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)", re.I)
LOOKUP = re.compile(r"^/lookup\s+(.+)$|\b(?:look\s*up|find)\s+(?:(?:sku|part)\s+)?([a-z]+[\w]*[-_]\w+)", re.I)


def arithmetic(expression: str) -> float:
    if len(expression) > 120 or not re.fullmatch(r"[\d.()+*/%\-\s]+", expression):
        raise ValueError("Use numbers and +, −, ×, ÷, %, or parentheses.")
    root = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(root)) > 45:
        raise ValueError("This expression is too long.")

    def evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
            value = float(node.value)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            if isinstance(node.op, ast.USub):
                value = -value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            value = OPS[type(node.op)](evaluate(node.left), evaluate(node.right))
        else:
            raise ValueError("This calculator accepts basic arithmetic only.")
        if not math.isfinite(value) or abs(value) > 1e15:
            raise ValueError("The result exceeds the calculator's supported range.")
        return value

    return evaluate(root.body)


def execute(question: str, enabled: list[ToolName], index: Index) -> Reply | None:
    query = normalized(question)
    if "current_date" in enabled and re.fullmatch(
        r"(?:/date|(?:what is |what's )?(?:today(?:'s)? date|(?:the )?(?:current|utc) date))\??", query
    ):
        now = dt.datetime.now(dt.timezone.utc).date()
        return Reply(status="answer", answer=f"{now.isoformat()} (UTC)", tool="current_date")
    if "calculator" in enabled:
        command = query.removeprefix("/calc ").strip() if query.startswith("/calc ") else None
        if not command and query.startswith(("calculate ", "what is ", "what's ", "compute ")):
            match = NATURAL_EXPRESSION.search(query)
            if match and query[match.end():].strip(" ?. =") == "":
                command = match.group(0)
        if command:
            try:
                value = arithmetic(command.replace("x", "*").replace("×", "*").replace("÷", "/"))
                return Reply(status="answer", answer=f"{value:,.12g}", tool="calculator")
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
                message = "Division by zero is undefined." if isinstance(exc, ZeroDivisionError) else "Enter a valid basic arithmetic expression."
                return Reply(status="clarify", answer=message, tool="calculator")
    if "csv_lookup" in enabled and (match := LOOKUP.search(query)):
        key = (match.group(1) or match.group(2)).strip("'\042 ?")
        rows = Index([row for row in index.chunks if row.name.lower().endswith(".csv")]).search(
            key, Retrieval(top_k=5, per_source_limit=5)
        )
        values = [row for row in rows if set(terms(key)) <= set(terms(row.text))]
        if values:
            citations = [Citation(source_id=row.id, document=row.name, locator=row.locator, quote=row.text)
                         for row in values[:3]]
            return Reply(status="answer", answer="\n\n".join(c.quote for c in citations),
                         citations=citations, retrieved=rows, tool="csv_lookup")
        return Reply(status="refusal", answer="I couldn't find a matching row in the approved CSV files.", tool="csv_lookup")
    if "weather" in enabled:
        match = WEATHER.search(query)
        if not match and (query.startswith("/weather") or query.startswith("current weather")):
            return Reply(status="clarify", answer="Enter a latitude and longitude, for example /weather 9.93, 76.27.", tool="weather")
        if match:
            latitude, longitude = map(float, match.groups())
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                return Reply(status="clarify", answer="Latitude must be −90 to 90 and longitude −180 to 180.", tool="weather")
            try:
                result = httpx.get("https://api.open-meteo.com/v1/forecast", timeout=5,
                                   params={"latitude": latitude, "longitude": longitude, "current": "temperature_2m,wind_speed_10m"})
                result.raise_for_status()
                fields = result.json()["current"]
                return Reply(status="answer", tool="weather",
                             answer=f"Open-Meteo modelled conditions at {fields['time']} UTC: "
                                    f"{float(fields['temperature_2m']):g} °C and wind {float(fields['wind_speed_10m']):g} km/h.")
            except (httpx.HTTPError, KeyError, ValueError, TypeError):
                return Reply(status="refusal", answer="Current conditions are unavailable. Try again shortly.", tool="weather")
    return None
