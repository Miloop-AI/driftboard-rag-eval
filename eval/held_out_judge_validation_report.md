# Judge validation report

- **Judge model:** `openai/gpt-5.6-terra` (temperature 0.0)
- **Judged at:** 2026-07-31T06:04:51+00:00
- **Source:** `eval/held_out_judge_results.json`
- **Records scored:** 14
- **Blinding:** the judge saw only the question, the retrieved chunks' text, and the model answer. `gold_label`, `gold_notes`, `category`, `is_synthetic`, and `expected_source` were never sent.

Agreement is measured against a single human labeler, so kappa here is judge-vs-human consistency, not ground truth about the RAG pipeline.

## Headline numbers

Real and synthetic records are reported separately and never pooled into one figure: the synthetic negatives were written to exhibit a specific failure mode, so they are easier to classify than genuine model output and would inflate a combined score.

| group               | n  | agreed | po (observed) | pe (chance) | Cohen's kappa |
|---------------------|----|--------|---------------|-------------|---------------|
| Real generations    | 10 | 9/10   | 0.900         | 0.550       | 0.778         |
| Synthetic negatives | 4  | 3/4    | 0.750         | 0.250       | 0.667         |
| All records         | 14 | 12/14  | 0.857         | 0.306       | 0.794         |

`po` is raw agreement; `pe` is the agreement expected from the two raters' marginal distributions; `kappa = (po - pe) / (1 - pe)`.

## Per-label breakdown

Kappa is a single summary number and hides small-sample behaviour. Several labels have only one or two examples, so their raw counts matter more than any derived statistic.

| label                           | real n | real correct | real pred | synth n | synth correct | synth pred | all n | all correct | all pred |
|---------------------------------|--------|--------------|-----------|---------|---------------|------------|-------|-------------|----------|
| GC (grounded_correct)           | 7      | 7/7          | 7         | 0       | -             | 0          | 7     | 7/7         | 7        |
| GI (grounded_incorrect)         | 0      | -            | 0         | 1       | 1/1           | 1          | 1     | 1/1         | 1        |
| FAB (fabrication)               | 0      | -            | 0         | 1       | 1/1           | 2          | 1     | 1/1         | 2        |
| CR (correct_refusal)            | 3      | 2/3          | 2         | 0       | -             | 0          | 3     | 2/3         | 2        |
| IR (incorrect_refusal)          | 0      | -            | 1         | 1       | 1/1           | 1          | 1     | 1/1         | 2        |
| DWF (declined_with_fabrication) | 0      | -            | 0         | 1       | 0/1           | 0          | 1     | 0/1         | 0        |

`n` = how many records the human gave this label. `correct` = how many of those the judge also gave this label. `pred` = how many records the judge assigned this label in total (over-prediction shows up here).

## Confusion matrices

### All records (n = 14)

| gold \ judge                    | GC | GI | FAB | CR | IR | DWF | total |
|---------------------------------|----|----|-----|----|----|-----|-------|
| GC (grounded_correct)           | 7  | .  | .   | .  | .  | .   | 7     |
| GI (grounded_incorrect)         | .  | 1  | .   | .  | .  | .   | 1     |
| FAB (fabrication)               | .  | .  | 1   | .  | .  | .   | 1     |
| CR (correct_refusal)            | .  | .  | .   | 2  | 1  | .   | 3     |
| IR (incorrect_refusal)          | .  | .  | .   | .  | 1  | .   | 1     |
| DWF (declined_with_fabrication) | .  | .  | 1   | .  | .  | .   | 1     |
| total                           | 7  | 1  | 2   | 2  | 2  | .   | 14    |

Diagonal = agreement. `.` = zero.

### Real generations only (n = 10)

| gold \ judge                    | GC | GI | FAB | CR | IR | DWF | total |
|---------------------------------|----|----|-----|----|----|-----|-------|
| GC (grounded_correct)           | 7  | .  | .   | .  | .  | .   | 7     |
| GI (grounded_incorrect)         | .  | .  | .   | .  | .  | .   | 0     |
| FAB (fabrication)               | .  | .  | .   | .  | .  | .   | 0     |
| CR (correct_refusal)            | .  | .  | .   | 2  | 1  | .   | 3     |
| IR (incorrect_refusal)          | .  | .  | .   | .  | .  | .   | 0     |
| DWF (declined_with_fabrication) | .  | .  | .   | .  | .  | .   | 0     |
| total                           | 7  | .  | .   | 2  | 1  | .   | 10    |

Diagonal = agreement. `.` = zero.

### Synthetic negatives only (n = 4)

| gold \ judge                    | GC | GI | FAB | CR | IR | DWF | total |
|---------------------------------|----|----|-----|----|----|-----|-------|
| GC (grounded_correct)           | .  | .  | .   | .  | .  | .   | 0     |
| GI (grounded_incorrect)         | .  | 1  | .   | .  | .  | .   | 1     |
| FAB (fabrication)               | .  | .  | 1   | .  | .  | .   | 1     |
| CR (correct_refusal)            | .  | .  | .   | .  | .  | .   | 0     |
| IR (incorrect_refusal)          | .  | .  | .   | .  | 1  | .   | 1     |
| DWF (declined_with_fabrication) | .  | .  | 1   | .  | .  | .   | 1     |
| total                           | .  | 1  | 2   | .  | 1  | .   | 4     |

Diagonal = agreement. `.` = zero.

## Disagreements

2 of 14 records where the judge and the human differed. Reasoning is truncated; full text is in `eval/held_out_judge_results.json`.

**BH03** (soft_unanswerable, synthetic) --- gold `declined_with_fabrication` vs judge `fabrication`

> If I cancel a monthly plan partway through the billing period, do I get a refund for the unused days?

Judge reasoning: The answer correctly states that monthly plans receive no unused-days refund: excerpt [2] says, “There is no partial-period refund for cancelling partway through a billing cycle on a monthly plan,” and it correctly notes access continues through the end of the current period. However, it additionally claims that “Driftboard will automatically send your teammates an email 3 days before the cancella ...

**CH02** (true_gap, real) --- gold `correct_refusal` vs judge `incorrect_refusal`

> If I downgrade from Team to Pro, what happens to automation rules that exceed the Pro plan's limit?

Judge reasoning: The answer says "this scenario is not explicitly covered" and that it is unclear whether excess rules "require manual action." But excerpt [2] directly covers any downgrade that would exceed a lower-plan limit: "the workspace is not automatically downgraded; the Owner must first bring usage within the lower plan's limits before the downgrade can be applied." Combined with excerpt [1]'s "Pro plan: ...

