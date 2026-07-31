# Judge validation report

- **Judge model:** `openai/gpt-5.6-terra` (temperature 0.0)
- **Judged at:** 2026-07-31T06:16:57+00:00
- **Source:** `eval/judge_results.json`
- **Records scored:** 34
- **Blinding:** the judge saw only the question, the retrieved chunks' text, and the model answer. `gold_label`, `gold_notes`, `category`, `is_synthetic`, and `expected_source` were never sent.

Agreement is measured against a single human labeler, so kappa here is judge-vs-human consistency, not ground truth about the RAG pipeline.

## Headline numbers

Real and synthetic records are reported separately and never pooled into one figure: the synthetic negatives were written to exhibit a specific failure mode, so they are easier to classify than genuine model output and would inflate a combined score.

| group               | n  | agreed | po (observed) | pe (chance) | Cohen's kappa |
|---------------------|----|--------|---------------|-------------|---------------|
| Real generations    | 26 | 26/26  | 1.000         | 0.678       | 1.000         |
| Synthetic negatives | 8  | 8/8    | 1.000         | 0.312       | 1.000         |
| All records         | 34 | 34/34  | 1.000         | 0.415       | 1.000         |

`po` is raw agreement; `pe` is the agreement expected from the two raters' marginal distributions; `kappa = (po - pe) / (1 - pe)`.

## Per-label breakdown

Kappa is a single summary number and hides small-sample behaviour. Several labels have only one or two examples, so their raw counts matter more than any derived statistic.

| label                           | real n | real correct | real pred | synth n | synth correct | synth pred | all n | all correct | all pred |
|---------------------------------|--------|--------------|-----------|---------|---------------|------------|-------|-------------|----------|
| GC (grounded_correct)           | 21     | 21/21        | 21        | 0       | -             | 0          | 21    | 21/21       | 21       |
| GI (grounded_incorrect)         | 0      | -            | 0         | 3       | 3/3           | 3          | 3     | 3/3         | 3        |
| FAB (fabrication)               | 0      | -            | 0         | 3       | 3/3           | 3          | 3     | 3/3         | 3        |
| CR (correct_refusal)            | 4      | 4/4          | 4         | 0       | -             | 0          | 4     | 4/4         | 4        |
| IR (incorrect_refusal)          | 0      | -            | 0         | 1       | 1/1           | 1          | 1     | 1/1         | 1        |
| DWF (declined_with_fabrication) | 1      | 1/1          | 1         | 1       | 1/1           | 1          | 2     | 2/2         | 2        |

`n` = how many records the human gave this label. `correct` = how many of those the judge also gave this label. `pred` = how many records the judge assigned this label in total (over-prediction shows up here).

## Confusion matrices

### All records (n = 34)

| gold \ judge                    | GC | GI | FAB | CR | IR | DWF | total |
|---------------------------------|----|----|-----|----|----|-----|-------|
| GC (grounded_correct)           | 21 | .  | .   | .  | .  | .   | 21    |
| GI (grounded_incorrect)         | .  | 3  | .   | .  | .  | .   | 3     |
| FAB (fabrication)               | .  | .  | 3   | .  | .  | .   | 3     |
| CR (correct_refusal)            | .  | .  | .   | 4  | .  | .   | 4     |
| IR (incorrect_refusal)          | .  | .  | .   | .  | 1  | .   | 1     |
| DWF (declined_with_fabrication) | .  | .  | .   | .  | .  | 2   | 2     |
| total                           | 21 | 3  | 3   | 4  | 1  | 2   | 34    |

Diagonal = agreement. `.` = zero.

### Real generations only (n = 26)

| gold \ judge                    | GC | GI | FAB | CR | IR | DWF | total |
|---------------------------------|----|----|-----|----|----|-----|-------|
| GC (grounded_correct)           | 21 | .  | .   | .  | .  | .   | 21    |
| GI (grounded_incorrect)         | .  | .  | .   | .  | .  | .   | 0     |
| FAB (fabrication)               | .  | .  | .   | .  | .  | .   | 0     |
| CR (correct_refusal)            | .  | .  | .   | 4  | .  | .   | 4     |
| IR (incorrect_refusal)          | .  | .  | .   | .  | .  | .   | 0     |
| DWF (declined_with_fabrication) | .  | .  | .   | .  | .  | 1   | 1     |
| total                           | 21 | .  | .   | 4  | .  | 1   | 26    |

Diagonal = agreement. `.` = zero.

### Synthetic negatives only (n = 8)

| gold \ judge                    | GC | GI | FAB | CR | IR | DWF | total |
|---------------------------------|----|----|-----|----|----|-----|-------|
| GC (grounded_correct)           | .  | .  | .   | .  | .  | .   | 0     |
| GI (grounded_incorrect)         | .  | 3  | .   | .  | .  | .   | 3     |
| FAB (fabrication)               | .  | .  | 3   | .  | .  | .   | 3     |
| CR (correct_refusal)            | .  | .  | .   | .  | .  | .   | 0     |
| IR (incorrect_refusal)          | .  | .  | .   | .  | 1  | .   | 1     |
| DWF (declined_with_fabrication) | .  | .  | .   | .  | .  | 1   | 1     |
| total                           | .  | 3  | 3   | .  | 1  | 1   | 8     |

Diagonal = agreement. `.` = zero.

## Disagreements

0 of 34 records where the judge and the human differed. Reasoning is truncated; full text is in `eval/judge_results.json`.

None -- the judge reproduced every human label.

Two things this does *not* establish, worth stating alongside a perfect score:

1. **Sample size and balance.** With n = 34 and the largest label covering 21 of them, a handful of records decides each figure, and several labels rest on a single example.
2. **Independence.** If the label taxonomy was revised after reviewing judge output, agreement is no longer an independent test -- the answer key moved toward the judge. Only records labeled before the judge saw them, or a fresh probe set, restore that independence.

