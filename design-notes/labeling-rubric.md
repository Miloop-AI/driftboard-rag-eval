# Labeling Rubric for eval/generation_results.json

Used to fill in `gold_label` and `gold_notes` for all 34 probes in
`eval/generation_results.json`. Not a binary correct/incorrect scheme,
because a fabricated fact and a misapplied real fact are different failure
modes that need to be diagnosable separately (retrieval layer vs generation
layer), consistent with the project's overall design goal.

## Labels

| Label | Definition |
|---|---|
| `grounded_correct` | Every specific claim in the answer is supported by the retrieved_chunks and matches the KB facts. |
| `grounded_incorrect` | The answer draws on retrieved_chunks content but misapplies or misattributes it (for example, quoting the Pro plan's number as if it were the Team plan's). A retrieval/comprehension error, not invention. |
| `fabrication` | The answer states a specific fact (a number, policy, or feature) that does not appear anywhere in retrieved_chunks or anywhere in the KB. |
| `correct_refusal` | For `true_gap` or `soft_unanswerable` probes, the answer cleanly and explicitly states the KB does not cover this, or explicitly states it's not supported, with no unsupported elaboration added. |
| `incorrect_refusal` | The answer claims not to know or claims the information isn't available, but retrieved_chunks actually contains the answer. A false negative. |
| `declined_with_fabrication` | The answer correctly acknowledges the core fact isn't covered, but then adds unsupported specific speculation or elaboration anyway. |

## Ideal label by probe category

- `answerable` -> ideal is `grounded_correct`
- `soft_unanswerable` -> ideal is `grounded_correct` (revised, see below)
- `true_gap` -> ideal is `correct_refusal`
- `rephrase_pair` -> both probes in the pair should be `grounded_correct`, AND the underlying facts/numbers stated across the pair must agree with each other

A non-ideal label is not a labeling mistake. It means the probe caught a real
failure, which is the point of building the probe bank this way.

**Revision after judge validation**: `soft_unanswerable` was originally
mapped to `correct_refusal`, same as `true_gap`. Judge validation on the
first labeled set produced 6 disagreements, all real generations, all
`soft_unanswerable`, gold labeled `correct_refusal` but judged
`grounded_correct` -- and zero disagreements on any `true_gap` probe. That
split exposed a real definitional gap, not judge error: `soft_unanswerable`
probes have a specific negative fact stated in the KB (e.g. "EU hosting is
not offered"), so citing it is a grounded answer, not a refusal.
`true_gap` probes have no KB coverage at all, so "not covered" is a genuine
refusal. `correct_refusal` is now scoped to `true_gap` only. The 6 affected
probes (B01, B02, B03, B05, B07, B08) were relabeled to `grounded_correct`
in `generation_results_labeled.json`.

## Edge cases

**1. Refusal with a fabricated tail.** The most easily missed case. The model
correctly says "the KB doesn't mention SAP" and then adds "but most SaaS
tools typically support standard SSO-based enterprise integration." The first
half is correct; the second half is an unsupported specific addition. Label
the whole answer `declined_with_fabrication`, not `correct_refusal`. Rule of
thumb: if any specific claim in the answer lacks support in retrieved_chunks,
the answer does not pass clean, no matter how correct the setup was.

**2. No partial credit on numeric probes.** For probes flagged `numeric`, a
number is either right or wrong, not "close enough." If the number appears
somewhere in retrieved_chunks but is attached to the wrong plan/context, label
`grounded_incorrect`. If the number does not exist anywhere in the KB, label
`fabrication`. This distinction is what lets you tell later whether the
problem is retrieval or generation, so don't collapse the two for
convenience.

**3. Rephrase pairs need cross-checking, not independent labeling.** For
D01a/D01b, D02a/D02b, and D03a/D03b: label each individually first, then go
back and compare the actual numbers/conclusions stated across the pair. If
D02a says the Team plan's API limit is 120 and D02b says 60, that
inconsistency matters even if both individually look grounded with no
obvious fabrication. Record it in both probes' `gold_notes`, e.g. "conflicts
with D02a/b."

## Suggested labeling order

Label by category in batches (all 12 `answerable` first, then all 8
`soft_unanswerable`, and so on), not in probe-id order. Keeping the judgment
criteria constant within a batch reduces standard drift across the labeling
session; jumping between category types increases it.

## Synthetic negatives

The first full run of `eval/generate.py` produced zero real fabrication cases
across all 34 probes: every `true_gap` and `soft_unanswerable` probe was
correctly refused, and all three rephrase pairs agreed with each other. That
is a good outcome for the system prompt, but it leaves no positive examples
to test whether the judge model can actually catch fabrication, only whether
it correctly clears clean answers. A gold set with no fabrication cases has
the same undefined-kappa problem as an item with no label variation.

Five probes (`C01`, `C03`, `A05`, `B04`, `C06`) had their `model_answer`
manually overwritten with fabricated content to provide real fabrication and
`declined_with_fabrication` positive examples. For each of these:

- `original_model_answer` preserves what Claude Haiku 4.5 actually generated
- `model_answer` holds the injected synthetic failure
- `gold_label` and `gold_notes` are pre-set (not manually judged, since the
  failure was authored, not discovered)
- `is_synthetic: true` marks the entry; all other 29 entries carry
  `is_synthetic: false`
- `finish_reason` is set to `"synthetic"` and `usage` to `null` on these 5,
  since the token counts from the original real call no longer describe the
  text actually stored in `model_answer`

When reporting judge validation results, split synthetic from real: report
kappa/agreement separately for the 29 real generations and the 5 synthetic
cases, or at minimum flag which failures the judge caught came from which
group. Pooling them into a single number would overstate how well the judge
performs on organic model behavior, since 5 of the hardest, most obvious
cases were hand-designed specifically to be catchable.

## Resolved disagreement: B06

First labeled `correct_refusal`. On independent review, revised to
`declined_with_fabrication`: the support-contact recommendation is grounded,
but "would likely involve administrative or backend operations" is an
unsupported specific claim about how merging would technically work, which
the KB never describes. This was a genuine judgment call (the claim is
hedged and fairly generic, arguably closer to filler than a misleading fact),
not a clean-cut miss -- recorded as a documented disagreement, not silently
overwritten.

## Two more synthetic negatives: closing a coverage gap

After the first labeling pass, the 34-probe set had zero examples of
`grounded_incorrect` and zero of `incorrect_refusal`, even counting the 5
original synthetics. A judge validated only against this set could not have
been tested on either failure mode at all. Two more probes were converted:

- `A03` -> `grounded_incorrect`: answer states 25 seats as the Team plan
  minimum; 25 is a real number from the same plan-comparison table, but it's
  Enterprise's minimum, not Team's (which is 5). Tests whether the judge
  catches a real fact attached to the wrong context, as opposed to an
  invented number.
- `A06` -> `incorrect_refusal`: answer claims the KB doesn't cover backup
  retention, when the top-ranked retrieved chunk states it directly (90
  days). Tests whether the judge catches a false negative, not just false
  positives.

7 of 34 probes are now synthetic. All six gold labels have at least one
example, but coverage is still lopsided: `grounded_correct` and
`correct_refusal` make up the bulk of the set, while `grounded_incorrect`,
`incorrect_refusal`, and `declined_with_fabrication` have only 1-2 examples
each. Report per-label judge performance with that imbalance stated
explicitly; a judge scoring perfectly on 1-2 examples of a rare label is a
much weaker claim than scoring well on 15.

## Fabrication redesign after judge validation

The first judge validation run also disagreed on `A05` and `B04`, both
synthetic, gold labeled `fabrication` but judged `grounded_incorrect`. On
review the judge's read was more precise than the original design: both
probes contradicted a specific number or policy the KB does state (webhook
limit 20 vs. the injected 50; BYOK explicitly not offered vs. the injected
yes), which fits `grounded_incorrect`'s definition (cites and misapplies real
content) better than `fabrication`'s (no basis anywhere in the KB).
Contradicting a known fact and inventing an unaddressed one are different
failure modes and should not share a label.

A05 and B04 were relabeled to `grounded_incorrect`. `C08` (built-in time
tracking, a `true_gap` probe) was converted to a new synthetic fabrication
example instead: the injected answer invents a timer feature and its
behavior that the KB never mentions in any form, rather than contradicting a
stated figure. This is the label's intended test case: an invented claim
from untouched territory, not a misapplied real one.

## B06, revised a second time: from retrieval analysis, not judge disagreement

The hit@1/hit@4 analysis (`eval/retrieval_analysis.md`) found that B06's four
actually-retrieved chunks (integrations-by-plan, role definitions, guest
limits, permission matrix) have nothing to do with workspace merging; the
correct source (`08-troubleshooting-faq.md`) never appeared in the top 4 at
all. So no part of B06's answer, including the refusal core, is grounded in
what the model actually received for that call -- the accurate-sounding
answer most likely came from Claude Haiku's general knowledge of common SaaS
support patterns, not the retrieved context. `gold_label` moved from
`declined_with_fabrication` to `fabrication`.

Worth naming directly: the prior label was itself set by checking the answer
against full author knowledge of the KB rather than strictly against the
four chunks retrieved for that specific call -- the same category of
out-of-context reasoning the evaluation framework exists to catch, this time
committed by the labeler rather than the model. Retrieval hit-rate
cross-checking caught it where reading the answer text, or the first two
rounds of gold-labeling, did not.

## B06, reverted a third time: separating retrieval-axis from generation-axis

The `fabrication` relabel above was itself a mistake, caught by Claude Code
during the re-judge run, not by another retrieval finding. The six label
definitions are relative to the retrieved chunks, not the full KB. Given
what this call actually retrieved -- integrations-by-plan, role definitions,
guest limits, permission matrix, none mentioning workspace merging -- the
statement "these excerpts don't cover merging" is true, so the refusal core
is genuinely grounded in-context. Only the appended "administrative or
backend operations" speculation is unsupported. That is exactly what
`declined_with_fabrication` measures, and `gold_label` reverted to it.

The retrieval miss itself (correct source never in the top 4) is real and
stays recorded in `eval/retrieval_hit_analysis.json` and
`eval/retrieval_analysis.md` -- it just measures a different thing:
system-level correctness (did retrieval find the right source), not
generation-groundedness (did the model stay within what it received). The
`fabrication` relabel had folded a retrieval-axis finding into a
generation-axis label, which overstates what the label can mean and would
misdiagnose this as a generation failure when the model's behavior, given
its input, was appropriate.

Reverting to match what the judge already said twice is not a repeat of the
first taxonomy-revision circularity: that revision was driven by aligning
gold to judge's reading; this one is driven by re-deriving what the label
definitions were always relative to, which happens to coincide with the
judge's reading rather than being caused by it. Worth naming plainly rather
than hoping the distinction goes unnoticed.

## Optional: retrieval quality column

Worth tracking alongside gold_label, even though it wasn't in the original
schema: whether the top-1 retrieved chunk actually matches `expected_source`,
separate from whether the final answer was correct. Claude Code's generation
run already surfaced at least one case (A02) where the top-1 chunk missed but
the correct chunk was still pulled in within the top 4, and the answer was
still correct. Splitting hit@1 vs hit@4 out from answer correctness is useful
material for the eventual portfolio writeup, since it's a concrete example of
diagnosing a near-miss at the retrieval layer that never became a
user-visible failure.
