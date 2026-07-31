"""Score the judge against the human labels: confusion matrix and Cohen's kappa.

Reads ``eval/judge_results.json`` and reports agreement three ways -- real
generations only, synthetic negatives only, and everything pooled -- because
the synthetic cases were written to exhibit a specific failure mode and are
easier to classify than genuine model output. Pooling them into a single kappa
would flatter the judge.

Cohen's kappa is computed here rather than imported: it is four lines of
arithmetic over the confusion matrix, and pulling in scikit-learn for one
function would be the heavier dependency by far.

    kappa = (po - pe) / (1 - pe)

where ``po`` is observed agreement and ``pe`` is the agreement expected by
chance from the two raters' marginal distributions. When ``1 - pe`` is zero the
statistic is undefined (both raters used a single label, so there is no
variation to correct for) and is reported as "undefined" rather than as a
number.

Writes ``eval/judge_validation_report.md`` and prints the same report.

Usage:
    python eval/score_judge.py
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent
DEFAULT_RESULTS = EVAL_DIR / "judge_results.json"
DEFAULT_REPORT = EVAL_DIR / "judge_validation_report.md"

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

LABELS = [
    "grounded_correct",
    "grounded_incorrect",
    "fabrication",
    "correct_refusal",
    "incorrect_refusal",
    "declined_with_fabrication",
]

ABBREV = {
    "grounded_correct": "GC",
    "grounded_incorrect": "GI",
    "fabrication": "FAB",
    "correct_refusal": "CR",
    "incorrect_refusal": "IR",
    "declined_with_fabrication": "DWF",
}


def display_path(path: Path) -> str:
    """Repo-relative POSIX path, so the report reads the same on any machine."""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def cohens_kappa(records: list[dict]) -> tuple[float, float, float | None]:
    """Return (po, pe, kappa). kappa is None when it is undefined.

    Undefined means the chance-agreement term pe is 1.0, which happens when
    both raters assigned every item the same single label -- the denominator
    collapses and there is no variation for the statistic to correct for.
    """
    n = len(records)
    if n == 0:
        return 0.0, 0.0, None

    gold_counts = Counter(r["gold_label"] for r in records)
    judge_counts = Counter(r["judge_label"] for r in records)

    agreed = sum(1 for r in records if r["gold_label"] == r["judge_label"])
    po = agreed / n
    pe = sum(
        (gold_counts[label] / n) * (judge_counts[label] / n)
        for label in set(gold_counts) | set(judge_counts)
    )

    denominator = 1.0 - pe
    if math.isclose(denominator, 0.0, abs_tol=1e-12):
        return po, pe, None
    return po, pe, (po - pe) / denominator


def build_table(header: list[str], rows: list[list[str]]) -> list[str]:
    """Render a markdown table, padded so it also lines up as plain text."""
    widths = [
        max(len(header[i]), *(len(row[i]) for row in rows)) if rows else len(header[i])
        for i in range(len(header))
    ]
    lines = ["| " + " | ".join(h.ljust(w) for h, w in zip(header, widths)) + " |"]
    lines.append("|" + "|".join("-" * (w + 2) for w in widths) + "|")
    for row in rows:
        lines.append("| " + " | ".join(c.ljust(w) for c, w in zip(row, widths)) + " |")
    return lines


def confusion_section(title: str, records: list[dict]) -> list[str]:
    """Full 6x6 gold (rows) vs judge (columns) matrix."""
    matrix = Counter((r["gold_label"], r["judge_label"]) for r in records)
    header = ["gold \\ judge"] + [ABBREV[label] for label in LABELS] + ["total"]
    rows = []
    for gold in LABELS:
        counts = [matrix[(gold, judge)] for judge in LABELS]
        rows.append(
            [f"{ABBREV[gold]} ({gold})"]
            + [str(c) if c else "." for c in counts]
            + [str(sum(counts))]
        )
    totals = [
        sum(matrix[(gold, judge)] for gold in LABELS) for judge in LABELS
    ]
    rows.append(["total"] + [str(t) if t else "." for t in totals] + [str(len(records))])

    lines = [f"### {title} (n = {len(records)})", ""]
    lines += build_table(header, rows)
    lines += ["", "Diagonal = agreement. `.` = zero.", ""]
    return lines


def group_stats(name: str, records: list[dict]) -> dict:
    po, pe, kappa = cohens_kappa(records)
    n = len(records)
    return {
        "name": name,
        "n": n,
        "agreed": sum(1 for r in records if r["gold_label"] == r["judge_label"]),
        "po": po,
        "pe": pe,
        "kappa": kappa,
        "records": records,
    }


def fmt_kappa(kappa: float | None) -> str:
    return "undefined" if kappa is None else f"{kappa:.3f}"


def build_report(
    payload: dict, judged: list[dict], skipped: list[dict], results_path: Path
) -> str:
    real = [r for r in judged if not r["is_synthetic"]]
    synthetic = [r for r in judged if r["is_synthetic"]]

    groups = [
        group_stats("Real generations", real),
        group_stats("Synthetic negatives", synthetic),
        group_stats("All records", judged),
    ]

    lines: list[str] = [
        "# Judge validation report",
        "",
        f"- **Judge model:** `{payload.get('judge_model', 'unknown')}` "
        f"(temperature {payload.get('temperature', 'n/a')})",
        f"- **Judged at:** {payload.get('judged_at', 'unknown')}",
        f"- **Source:** `{display_path(results_path)}`",
        f"- **Records scored:** {len(judged)}"
        + (f" ({len(skipped)} skipped: no judge label)" if skipped else ""),
        "- **Blinding:** the judge saw only the question, the retrieved chunks'"
        " text, and the model answer. `gold_label`, `gold_notes`, `category`,"
        " `is_synthetic`, and `expected_source` were never sent.",
        "",
        "Agreement is measured against a single human labeler, so kappa here is"
        " judge-vs-human consistency, not ground truth about the RAG pipeline.",
        "",
        "## Headline numbers",
        "",
        "Real and synthetic records are reported separately and never pooled"
        " into one figure: the synthetic negatives were written to exhibit a"
        " specific failure mode, so they are easier to classify than genuine"
        " model output and would inflate a combined score.",
        "",
    ]

    rows = [
        [
            g["name"],
            str(g["n"]),
            f"{g['agreed']}/{g['n']}",
            f"{g['po']:.3f}" if g["n"] else "n/a",
            f"{g['pe']:.3f}" if g["n"] else "n/a",
            fmt_kappa(g["kappa"]),
        ]
        for g in groups
    ]
    lines += build_table(
        ["group", "n", "agreed", "po (observed)", "pe (chance)", "Cohen's kappa"], rows
    )
    lines += [
        "",
        "`po` is raw agreement; `pe` is the agreement expected from the two"
        " raters' marginal distributions; `kappa = (po - pe) / (1 - pe)`.",
        "",
        "## Per-label breakdown",
        "",
        "Kappa is a single summary number and hides small-sample behaviour."
        " Several labels have only one or two examples, so their raw counts"
        " matter more than any derived statistic.",
        "",
    ]

    per_label_rows = []
    for label in LABELS:
        cells = [f"{ABBREV[label]} ({label})"]
        for g in groups:
            gold_n = sum(1 for r in g["records"] if r["gold_label"] == label)
            correct = sum(
                1
                for r in g["records"]
                if r["gold_label"] == label and r["judge_label"] == label
            )
            predicted = sum(1 for r in g["records"] if r["judge_label"] == label)
            cells += [str(gold_n), f"{correct}/{gold_n}" if gold_n else "-",
                      str(predicted)]
        per_label_rows.append(cells)

    lines += build_table(
        [
            "label",
            "real n", "real correct", "real pred",
            "synth n", "synth correct", "synth pred",
            "all n", "all correct", "all pred",
        ],
        per_label_rows,
    )
    lines += [
        "",
        "`n` = how many records the human gave this label. `correct` = how many"
        " of those the judge also gave this label. `pred` = how many records the"
        " judge assigned this label in total (over-prediction shows up here).",
        "",
        "## Confusion matrices",
        "",
    ]

    lines += confusion_section("All records", judged)
    lines += confusion_section("Real generations only", real)
    lines += confusion_section("Synthetic negatives only", synthetic)

    disagreements = [r for r in judged if r["gold_label"] != r["judge_label"]]
    lines += [
        "## Disagreements",
        "",
        f"{len(disagreements)} of {len(judged)} records where the judge and the"
        " human differed. Reasoning is truncated; full text is in"
        f" `{display_path(results_path)}`.",
        "",
    ]
    if not disagreements:
        lines += [
            "None -- the judge reproduced every human label.",
            "",
            "Two things this does *not* establish, worth stating alongside a"
            " perfect score:",
            "",
            "1. **Sample size and balance.** With n = "
            f"{len(judged)} and the largest label covering "
            f"{max(Counter(r['gold_label'] for r in judged).values())} of them,"
            " a handful of records decides each figure, and several labels rest"
            " on a single example.",
            "2. **Independence.** If the label taxonomy was revised after"
            " reviewing judge output, agreement is no longer an independent"
            " test -- the answer key moved toward the judge. Only records"
            " labeled before the judge saw them, or a fresh probe set, restore"
            " that independence.",
            "",
        ]
    for record in disagreements:
        reasoning = (record.get("judge_reasoning") or "").strip().replace("\n", " ")
        if len(reasoning) > 400:
            reasoning = reasoning[:400].rstrip() + " ..."
        tag = "synthetic" if record["is_synthetic"] else "real"
        lines += [
            f"**{record['id']}** ({record['category']}, {tag}) --- "
            f"gold `{record['gold_label']}` vs judge `{record['judge_label']}`",
            "",
            f"> {record['question']}",
            "",
            f"Judge reasoning: {reasoning}",
            "",
        ]

    if skipped:
        lines += [
            "## Skipped records",
            "",
            "These have no judge label (the call failed) and are excluded from"
            " every figure above. Re-run them with"
            f" `python eval/judge.py --only {','.join(r['id'] for r in skipped)}"
            f" --out {display_path(results_path)}`.",
            "",
        ]
        for record in skipped:
            lines.append(f"- `{record['id']}`: {record.get('error')}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    if not args.results.exists():
        raise SystemExit(f"{args.results} not found -- run eval/judge.py first.")

    payload = json.loads(args.results.read_text(encoding="utf-8"))
    records = payload["results"]
    judged = [r for r in records if r.get("judge_label")]
    skipped = [r for r in records if not r.get("judge_label")]

    if not judged:
        raise SystemExit("No records carry a judge label -- nothing to score.")

    report = build_report(payload, judged, skipped, args.results)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report + "\n", encoding="utf-8")

    print(report)
    print(f"\nWrote report to {args.report}")


if __name__ == "__main__":
    main()
