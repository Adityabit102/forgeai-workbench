# HRLeaveAssistant

**Status** limited · **Model** `qwen2.5:3b`

All repair cases passed.

## Coverage

Supported: annual leave, sick leave, bereavement leave, hybrid schedule, equipment reimbursement.
Excluded gaps: overseas relocation allowance.
Enabled tools: none.

## Scorecards

| Split | Iteration | Passed | Total |
|---|---:|---:|---:|
| repair | 0 | 15 | 19 |
| repair | 1 | 19 | 19 |
| holdout | 1 | 7 | 7 |

Retained iteration: 1.

## Remaining issues

- No failed cases in the completed rounds for the retained definition.

## Interpretation

- The judge checks response status, exact quote provenance and expected fact spans. It reads no candidate prompt and has no preference for a model or longer answer.
- A related quote can still be semantically incomplete. Constrained extracts and fixture checks do not measure all paraphrases, adversarial cases, or production accuracy.
- Holdout cases are excluded from repairs. They share the source corpus but use separate questions.
- Unverified topics are excluded from document answers. Add supporting material and run intake again to expand scope.

## Model usage

- 36 calls / 13001 input tokens / 818 output tokens / 35.49 seconds.
