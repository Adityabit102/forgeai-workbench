# Fleet Spares Assistant

**Status** passed · **Model** `openai/gpt-oss-20b` (groq)

All repair cases passed.

## Coverage

Supported: catalogue SKU lookup, quotation validity, priority freight, vendor returns, storage temperature, procurement approval.
Enabled tools: csv_lookup, calculator.

## Scorecards

| Split | Iteration | Passed | Total |
|---|---:|---:|---:|
| repair | 0 | 18 | 18 |
| holdout | 0 | 7 | 7 |

Retained iteration: 0.

## Remaining issues

- No failed cases in the completed rounds for the retained definition.

## Interpretation

- The judge checks response status, exact quote provenance and expected fact spans. It reads no candidate prompt and has no preference for a model or longer answer.
- A related quote can still be semantically incomplete. Constrained extracts and fixture checks do not measure all paraphrases, adversarial cases, or production accuracy.
- Holdout cases are excluded from repairs. They share the source corpus but use separate questions.

## Model usage

- 46 calls / 9945 input tokens / 1452 output tokens / 75.03 seconds.
