# Retrieval quality: hit@1 vs hit@4

Zero additional API cost. Computed entirely from data already on disk
(`retrieved_chunks` plus `expected_source` on every labeled probe across both
the original 34-probe set and the held-out 14-probe set). `true_gap` probes
are excluded: they have no correct source by design.

## Headline numbers

36 probes have a defined `expected_source`.

- hit@1: 34/36 (94.4%)
- hit@4: 35/36 (97.2%)

| category | n | hit@1 | hit@4 |
|---|---|---|---|
| answerable | 16 | 15/16 (0.94) | 16/16 (1.00) |
| rephrase_pair | 8 | 8/8 (1.00) | 8/8 (1.00) |
| soft_unanswerable | 12 | 11/12 (0.92) | 11/12 (0.92) |

| dataset | n | hit@1 | hit@4 |
|---|---|---|---|
| original 34 | 26 | 24/26 (0.92) | 25/26 (0.96) |
| held-out 14 | 10 | 10/10 (1.00) | 10/10 (1.00) |

## Near miss: A02

Correct source ranked #3 of 4 retrieved chunks. The answer was still correct
because K=4 pulled it in anyway. Retrieval was imperfect but recoverable --
this is the ordinary, expected shape of a retrieval near-miss.

## Full miss: B06 (the finding worth reporting)

Question: "Can I merge two of our workspaces into one?" Expected source:
`08-troubleshooting-faq.md`. The four chunks actually retrieved for this call
were about plan-tier integrations, role definitions, guest limits, and the
permission matrix -- none related to workspace merging in any way. The
correct source never appeared in the retrieval results at all, not even at
rank 4.

The generated answer was nonetheless accurate and closely matched the FAQ
entry's actual wording: not supported, contact support for manual migration.

This is a more serious failure mode than A02, precisely because it is
invisible from the output alone. Reading only `model_answer`, or labeling
against general knowledge of the full KB rather than strictly against the
four chunks the model actually received for that specific call, both make
this look like a clean, grounded answer. The most likely explanation is that
"workspace merging is usually unsupported, contact support" is a common
enough pattern in general SaaS documentation that Claude Haiku produced it
from prior knowledge, coincidentally matching this KB's actual policy,
without using any of the retrieved context to do so.

The initial manual label for this probe (`declined_with_fabrication`) was
itself made by checking the answer against the KB author's full knowledge of
Driftboard, not strictly against the four chunks retrieved for that call --
the same category of error the whole evaluation framework exists to catch,
just committed by the labeler instead of the model. Under a strict
in-context-only standard, none of B06's answer is supported by what was
actually retrieved, and the label should move from `declined_with_fabrication`
to `fabrication`.

## Why this belongs on the portfolio page

The 97.2% hit@4 headline number is the clean, presentable statistic. B06 is
the more interesting story: a case where the generation output alone,
and even a careless human label, would have called the system healthy, and
only cross-referencing retrieval logs against the gold label caught the gap.
That is the same "don't just read the final answer, check what it was
actually grounded in" principle the rest of this project's evaluation design
is built on, applied one layer deeper, to the labeling process itself.
