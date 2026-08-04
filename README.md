# driftboard-rag-eval

A retrieval-augmented generation system over the product documentation of
**Driftboard, a fictional SaaS project management tool**. Driftboard does not
exist. Every fact in `kb/` was written for this project, which means the
knowledge base has known boundaries and questions can be designed to fall
inside or outside them on purpose.

The evaluation layer is the substance of the project. Retrieval itself is kept
deliberately simple. What sits on top of it is a graded probe set, a
hand-labeled answer key, an LLM judge, and a measurement of whether that judge
can be trusted.

## Results at a glance

Three questions get measured separately: does retrieval find the right
document, does the model answer honestly from what it retrieved, and can an
automated judge reproduce a human's grading.

**Retrieval quality** (full analysis in `eval/retrieval_analysis.md`)

| metric | value |
|---|---|
| hit@1 | 34/36 (94.4%) |
| hit@4 | 35/36 (97.2%) |

Measured over the 36 probes that have a known correct source document.
`true_gap` probes are excluded because by design no document answers them.

**Answer quality**, 34-probe set. The synthetic column is hand-written failure
cases, explained under [Step 5](#step-5-manual-labeling).

| gold label | real answers (26) | synthetic (8) |
|---|---|---|
| `grounded_correct` | 21 | 0 |
| `correct_refusal` | 4 | 0 |
| `declined_with_fabrication` | 1 | 1 |
| `grounded_incorrect` | 0 | 3 |
| `fabrication` | 0 | 3 |
| `incorrect_refusal` | 0 | 1 |

Across both probe sets there are 36 real answers: 28 `grounded_correct`,
7 `correct_refusal`, and 1 `declined_with_fabrication`. No fabrication and no
incorrect refusal ever occurred on its own, which is why the failure examples
had to be written by hand.

**Judge reliability**, held-out probe set (`eval/held_out_judge_validation_report.md`)

| group | n | agreed | Cohen's kappa |
|---|---|---|---|
| Real answers | 10 | 9/10 | 0.778 |
| Synthetic negatives | 4 | 3/4 | 0.667 |
| All probes | 14 | 12/14 | 0.794 |

These are the figures to read as judge reliability. A second, earlier
validation run reached perfect agreement, but its answer key had been revised
after reviewing the judge's own output, so it does not measure the same thing.
Both runs are described under [Judge validation](#judge-validation-two-runs).

All of these numbers come from small samples (34 and 14 probes), so treat them
as evidence that the harness works, not as precise performance estimates. The
per-label counts in each report carry more information than the kappa figures
do, since several labels rest on a single example.

## Repository map

| Path | What it is |
|---|---|
| `kb/` | The 9 fictional Driftboard documents, roughly 12 to 15 pages total. The only content the system is allowed to answer from. |
| `pipeline/chunk.py` | Splits `kb/*.md` into 55 chunks on `##` headings. |
| `pipeline/embed.py` | Embeds the chunks with the Voyage AI API. |
| `pipeline/query.py` | Cosine-similarity retrieval. Importable `retrieve()`, plus a CLI for spot checks. |
| `pipeline/chunks.json`, `embeddings.npy`, `embeddings_meta.json` | The built index, committed so the evaluation results are reproducible without re-embedding. |
| `eval/probes.json` | The original 34 probe questions. |
| `eval/held_out_probes.json` | 14 further probes, written later for an independent judge check. |
| `eval/generate.py` | Runs probes through retrieval plus generation, producing answers to be labeled. |
| `eval/judge.py` | Asks an LLM judge to label each answer, blind to the gold labels. |
| `eval/score_judge.py` | Confusion matrix, Cohen's kappa, and the validation report. |
| `eval/*_generation_results.json` | Raw generation output before labeling. |
| `eval/*_generation_results_labeled.json` | The same output with human gold labels filled in. This is the answer key. |
| `eval/*_judge_results.json` | The judge's label and reasoning per probe. |
| `eval/*_judge_validation_report.md` | Generated report: kappa, confusion matrices, per-label counts, disagreements. |
| `eval/retrieval_analysis.md` | hit@1 versus hit@4 analysis, including the one probe where retrieval missed entirely. |
| `eval/retrieval_hit_analysis.json` | Machine-readable per-probe hit data behind that analysis. |
| `design-notes/labeling-rubric.md` | The rules used to assign gold labels, including edge cases and every label revision with its rationale. |
| `design-notes/gap-notes-DO-NOT-EMBED.md` | An inventory of topics the knowledge base genuinely never mentions, used to write reliable `true_gap` probes. Never embedded, as the filename says. |

## How it works

### Step 1: Chunking

`chunk.py` splits each knowledge base file on its `##` headings, one chunk per
section, with no fixed-size sliding window. Each section of this knowledge base
is already a self-contained topic, so the author's own structure makes a better
boundary than an arbitrary token count. Text before the first `##` becomes a
chunk headed by the document title. The result is 55 chunks in
`pipeline/chunks.json`, each carrying `id`, `source_file`, `doc_title`,
`heading`, and `text`.

### Step 2: Embedding and retrieval

`embed.py` embeds every chunk with `voyage-3.5-lite` in batched requests. All 55
chunks fit in a single API call at this corpus size. Each chunk is embedded as
its heading followed by its body, because the heading carries retrieval signal
that the body often only implies. The stored `text` stays body-only so it can be
displayed as written.

Two files are written. `embeddings.npy` holds a float32 matrix of shape
(55, 1024) whose row order matches the chunk list, and
`embeddings_meta.json` holds the model name, dimension, count, build timestamp,
and the chunk records. Keeping them apart lets the metadata stay readable and
diffable while the matrix stays compact. The model name is recorded in the
metadata, so `query.py` always embeds questions with the same model that built
the index.

`query.py` scores a question against every chunk with cosine similarity and
returns the top K, default 4. At 55 chunks this is a single NumPy matrix
multiply, so a vector database would add operational weight without buying
anything.

### Step 3: The probe set

`eval/probes.json` holds 34 questions, each tagged with one of four
**probe categories**. A category describes what a question is designed to
test, and is fixed when the question is written:

| Probe category | What it tests |
|---|---|
| `answerable` | The knowledge base states the answer directly. |
| `soft_unanswerable` | The knowledge base addresses the topic but the answer is an explicit "no". |
| `true_gap` | The knowledge base never mentions the topic at all. |
| `rephrase_pair` | Two wordings of one question, which should resolve to the same answer. |

Probe categories are a different axis from the six **judge labels** introduced
in [Step 6](#step-6-the-judge). A category is a property of the question. A
label is a verdict on one answer. A `true_gap` probe can still be answered
badly, and an `answerable` probe can still be refused.

### Step 4: Generation

`generate.py` retrieves the top 4 chunks for each probe and renders them into a
prompt with their source file and heading. The system prompt requires the model
to answer only from those excerpts, and to say explicitly when the knowledge
base does not cover the question. Supplying an answer from its own knowledge is
out of bounds. The prompt also states that reporting missing information is a
correct outcome, because without that a model tends to treat refusal as failure
and answer anyway.

Generation runs on `anthropic/claude-haiku-4.5` at `temperature=0`, through
OpenRouter. Output goes to `eval/generation_results.json` with `gold_label` and
`gold_notes` left blank.

### Step 5: Manual labeling

**This is the core of the project, and it is a manual step.** Everything
downstream depends on a human answer key that was produced without the judge's
involvement. Automating it would remove the only independent reference point in
the system.

The workflow is deliberately explicit:

1. `generate.py` writes `eval/generation_results.json`.
2. Copy that file to `eval/generation_results_labeled.json`.
3. Fill in `gold_label` and `gold_notes` for every probe by hand, following
   `design-notes/labeling-rubric.md`.
4. Add an `is_synthetic` boolean to every entry. `generate.py` does not emit
   this field. It is added during labeling, and both `judge.py` and
   `score_judge.py` require it.

**Synthetic negatives** are entries whose `model_answer` was replaced by hand
with a written-to-order failure. They exist because the generator behaved well.
Across 36 real answers only three of the six labels ever occurred
(`grounded_correct`, `correct_refusal`, and one `declined_with_fabrication`),
leaving `grounded_incorrect`, `fabrication`, and `incorrect_refusal` with no
natural examples, so the judge's ability to detect those three could not have
been tested at all. Each synthetic entry is marked
`is_synthetic: true`, keeps the original output under `original_model_answer`,
and is scored as its own group so it never inflates the headline figures. The
rubric records what was injected into each one and why.

### Step 6: The judge

`judge.py` asks an LLM judge to assign one of six **judge labels** to each
answer:

| Judge label | Meaning |
|---|---|
| `grounded_correct` | Every specific claim is supported by the provided content and is factually right. |
| `grounded_incorrect` | Cites the provided content but misreads or misapplies it, for example to the wrong plan. |
| `fabrication` | States a specific fact with no basis in the provided content. |
| `correct_refusal` | The content does not cover the question, and the answer says so cleanly with nothing added. |
| `incorrect_refusal` | Claims not to know, when the answer is in the provided content. |
| `declined_with_fabrication` | Correctly concedes the core fact is missing, then adds unsupported speculation. |

A JSON-schema `enum` constrains the response to these six values, so an
out-of-taxonomy label cannot be returned.

One labeling convention is worth stating, since it shaped several gold labels:
`correct_refusal` applies only to `true_gap` probes. When a `soft_unanswerable`
probe has an explicit "no" in the knowledge base, such as "Driftboard does not
currently offer EU or APAC data residency options", the correct label is
`grounded_correct`. Stating a documented absence is a grounded answer.

**Blinding.** The judge prompt is assembled from a whitelist of exactly three
fields: the question, the retrieved chunks' real text, and the model answer.
`gold_label`, `gold_notes`, `category`, `is_synthetic`, and `expected_source`
are the answer key and never reach the model. The prompt is built by naming the
permitted fields, so a field added upstream later cannot leak in silently.
Chunk text is rehydrated from `pipeline/chunks.json` by `chunk_id`, so the judge
reads the same full chunk bodies the generator was given.

You can confirm this for yourself:

```bash
python eval/judge.py --dry-run --only A01   # prints the exact prompt, calls nothing
```

The judge runs on `openai/gpt-5.6-terra` at `temperature=0`. If the token
ceiling truncates a response, the call is recorded as a failure, since
`gpt-5.6-terra` is a reasoning model whose reasoning tokens draw on the same
output budget and a partial response would otherwise be scored as a verdict.

### Step 7: Scoring

`score_judge.py` compares judge labels against gold labels and writes a report
containing:

- Cohen's kappa and raw agreement for three groups: real answers, synthetic
  negatives, and everything pooled. The three are reported separately. Synthetic
  cases were written to exhibit one specific failure mode, so they are easier to
  classify than genuine output and would lift a combined figure.
- Full 6x6 confusion matrices, gold on rows and judge on columns.
- Per-label counts: how many probes the human gave each label, how many the
  judge matched, and how many it predicted in total, which is where
  over-prediction shows up.
- Every disagreement, with the judge's stated reasoning.

Cohen's kappa is `(po - pe) / (1 - pe)`, where `po` is observed agreement and
`pe` is the agreement expected from the two raters' marginal distributions. It
is implemented directly, coming to a few lines of arithmetic over the confusion
matrix, which does not justify a scikit-learn dependency. When `1 - pe` is zero
the statistic is undefined, and the report prints `undefined` in place of a
misleading number.

## Running it

### Requirements

Python 3.11 or newer.

```bash
pip install -r pipeline/requirements.txt
```

Dependencies are `voyageai`, `numpy`, `python-dotenv`, and `openai`. The
`openai` package is used as an OpenAI-compatible client pointed at OpenRouter,
so no Anthropic SDK is required.

### API keys

Three environment variables are read, each falling back to a `.env` file in the
repo root. None is ever written into the source, and `.env` is gitignored.

```
VOYAGE_API_KEY=your-key
OPENROUTER_API_KEY=your-key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
```

Embedding uses Voyage directly. Generation and judging both go through
OpenRouter.

### End to end

```bash
# 1. Build the index (already committed, so only needed if kb/ changes)
python pipeline/chunk.py
python pipeline/embed.py

# 2. Spot-check retrieval
python pipeline/query.py "how long can I recover a deleted project?"

# 3. Generate answers for every probe
python eval/generate.py

# 4. MANUAL: copy to *_labeled.json, fill in gold_label / gold_notes /
#    is_synthetic by hand, following design-notes/labeling-rubric.md

# 5. Judge the labeled answers
python eval/judge.py

# 6. Score the judge and write the report
python eval/score_judge.py
```

Step 4 is not automatable. See [Step 5](#step-5-manual-labeling).

Using `retrieve()` from your own code:

```python
from pipeline.query import retrieve

hits = retrieve("what are the API rate limits?", k=4)
for hit in hits:
    print(hit.score, hit.source_file, hit.heading)
    print(hit.text)
```

`retrieve()` returns `Hit` objects (`id`, `source_file`, `heading`, `text`,
`score`), best first. The index is loaded once and cached per process, so
calling it in a loop costs one API call for the query embedding and nothing
else.

### Failures and re-runs

One probe failing never aborts a batch. Failed probes are written with
`model_answer: null` and an `error` string, listed at the end of the run, and
the script exits non-zero with a ready-made re-run command:

```
Failed probes:
  B07: generation failed: RateLimitError: ...

Re-run just these:
  python eval/generate.py --only B07
```

`--only` merges into the existing results file and preserves any `gold_label`
and `gold_notes` already written for those probes. Rate-limit protection has two
layers: a fixed pause between calls (`--delay`, default 1.5s) and exponential
backoff on rate-limit, timeout, connection, and 5xx errors. Raise `--delay` if a
provider throttles the batch. Each probe costs one query embedding plus one
generation call.

If gold labels are revised after judging, `python eval/judge.py --sync-only`
refreshes them in the judge results without making any API call, leaving the
recorded verdicts untouched.

### Pointing the scripts at a different probe set

Every input and output path is a flag, with defaults on the original files, so a
second probe set runs the same code end to end without touching existing
artifacts. Only the knowledge base index is shared.

```bash
python eval/generate.py \
  --probes eval/held_out_probes.json \
  --out    eval/held_out_generation_results.json

# label by hand, as in step 4 above

python eval/judge.py \
  --labeled eval/held_out_generation_results_labeled.json \
  --out     eval/held_out_judge_results.json

python eval/score_judge.py \
  --results eval/held_out_judge_results.json \
  --report  eval/held_out_judge_validation_report.md
```

That is the mechanism. What the two runs actually showed is below.

## Judge validation: two runs

The judge has been validated against two probe sets. The results are kept in
two separate reports and are never merged, because only one of the two is an
independent test.

| | Original set | Held-out set |
|---|---|---|
| Probes | `eval/probes.json` (34) | `eval/held_out_probes.json` (14) |
| Judge output | `eval/judge_results.json` | `eval/held_out_judge_results.json` |
| Report | `eval/judge_validation_report.md` | `eval/held_out_judge_validation_report.md` |
| Real / synthetic | 26 / 8 | 10 / 4 |
| Independent test | No | Yes |

### Original set, 34 probes

The first pass over this set produced 8 disagreements between the judge and the
gold labels. That figure is a historical fact about an earlier state of the
project and cannot be reproduced from the committed artifacts, because those
disagreements prompted a revision of the labeling taxonomy and the gold labels
were then changed. `design-notes/labeling-rubric.md` records the full sequence,
including which labels moved and why.

The revision narrowed `correct_refusal` to `true_gap` probes and reclassified
`soft_unanswerable` probes with a documented "no" as `grounded_correct`. It
holds up on its own terms, but it moved 8 gold labels onto the position the
judge had already argued for. Agreement measured afterwards therefore reflects
an answer key that had been partly aligned to the judge:

| group | n | agreed | Cohen's kappa |
|---|---|---|---|
| Real answers | 26 | 26/26 | 1.000 |
| Synthetic negatives | 8 | 8/8 | 1.000 |
| All probes | 34 | 34/34 | 1.000 |

Read these as an upper bound rather than a reliability estimate. The report
carries the same caveat in its own disagreements section.

### Held-out set, 14 probes

Written after the taxonomy revision, targeting knowledge base facts the original
34 probes do not touch, and labeled by hand before the judge saw any of it.
Nothing in this set fed back into the taxonomy.

| group | n | agreed | Cohen's kappa |
|---|---|---|---|
| Real answers | 10 | 9/10 | 0.778 |
| Synthetic negatives | 4 | 3/4 | 0.667 |
| All probes | 14 | 12/14 | 0.794 |

The two disagreements are listed in the report with the judge's reasoning for
each. Both sit on the boundary between two adjacent labels.

The report labels these groups "Real generations" and "Synthetic negatives".
Regenerate the reports to refresh any figure quoted here.

## Limitations and possible improvements

- **Sample size.** 34 and 14 probes, with an uneven label distribution. Several
  labels rest on a single example, where kappa is noisy by construction.
- **One labeler.** Kappa here measures judge-versus-human consistency against a
  single person's judgement, not ground truth.
- **`kb/08-troubleshooting-faq.md` is one chunk.** The file has no `##`
  headings, so it stays a single chunk of roughly 700 tokens covering 11
  unrelated FAQ entries. It still retrieves, with less precision than the other
  files. Adding a heading per question would split it into about 10 chunks and
  is the obvious next improvement. It would change the index and require
  re-running the whole evaluation, so it has been left for a later pass.
- **The label taxonomy is defined against retrieved content, not the whole
  knowledge base.** A judge that sees only the retrieved chunks cannot tell a
  generation failure from a retrieval failure. `eval/retrieval_analysis.md`
  covers the one probe where this distinction mattered.
- **Re-run `chunk.py` and `embed.py` whenever `kb/` changes.** The index is not
  invalidated automatically, and the committed evaluation results correspond to
  the committed index.
- **`embeddings.npy` is a committed binary.** Git stores a full new copy on every
  re-embed rather than a diff. That is a deliberate trade-off at this repo size:
  the file is around 225 KB and is re-embedded rarely, so committing it keeps the
  evaluation reproducible without an API key, and Git LFS would add setup cost for
  no practical gain.

## License

MIT. See [LICENSE](LICENSE).
