# FleetSparesAssistant

**Status** limited · **Model** `qwen2.5:3b`

No additional targeted repair was available.

## Coverage

Supported: catalogue SKU lookup, quotation validity, priority freight, vendor returns, storage temperature, procurement approval.
Enabled tools: csv_lookup, calculator.

## Scorecards

| Split | Iteration | Passed | Total |
|---|---:|---:|---:|
| repair | 0 | 15 | 18 |
| repair | 1 | 17 | 18 |
| holdout | 1 | 7 | 7 |

Retained iteration: 1.

## Remaining issues

- E06 · prompt_defect · The response omitted an expected fact or used the wrong response status. Question: What does Priority freight exclude for oversized crates?

## Interpretation

- The judge checks response status, exact quote provenance and expected fact spans. It reads no candidate prompt and has no preference for a model or longer answer.
- A related quote can still be semantically incomplete. Constrained extracts and fixture checks do not measure all paraphrases, adversarial cases, or production accuracy.
- Holdout cases are excluded from repairs. They share the source corpus but use separate questions.

## Model usage

- 36 calls / 14204 input tokens / 1115 output tokens / 46.02 seconds.
