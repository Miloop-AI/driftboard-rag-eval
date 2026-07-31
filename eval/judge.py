"""Cross-validate an LLM judge against the hand-labeled generation results.

This is the evaluation layer's own evaluation: it measures whether the judge
model can reproduce a human's label, so the judge's later verdicts mean
something. It does not score the RAG pipeline.

For each record it reconstructs what the generator actually saw -- the retrieved
chunks' real text, looked up by ``chunk_id`` in ``pipeline/chunks.json``, not
just their headings -- and asks the judge to classify the answer into one of six
labels.

Blinding: the judge prompt is assembled from a strict whitelist of three fields
(question, retrieved chunk text, model_answer). ``gold_label``, ``gold_notes``,
``category``, ``is_synthetic``, and ``expected_source`` are the answer key and
never reach the model. Use ``--dry-run`` to print a prompt and confirm this by
eye.

Credentials come from ``OPENROUTER_API_KEY`` / ``OPENROUTER_BASE_URL`` (env,
then repo-root ``.env``); neither is written into this file.

Usage:
    python eval/judge.py
    python eval/judge.py --dry-run --only A01    # print the prompt, call nothing
    python eval/judge.py --only A03,B07          # re-run specific probes
    python eval/judge.py --sync-only             # refresh labels, call nothing
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import openai
from dotenv import load_dotenv

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent

# The label definitions below are non-ASCII; the Windows console defaults to
# cp1252 and would raise on --dry-run without this.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_LABELED = EVAL_DIR / "generation_results_labeled.json"
DEFAULT_CHUNKS = REPO_ROOT / "pipeline" / "chunks.json"
DEFAULT_OUT = EVAL_DIR / "judge_results.json"

JUDGE_MODEL = "openai/gpt-5.6-terra"
TEMPERATURE = 0.0
# gpt-5.6-terra is a reasoning model: reasoning tokens are billed against this
# same ceiling, so it needs far more headroom than the visible answer implies.
# A truncated response is treated as a failure, never as a label.
MAX_TOKENS = 8000

DEFAULT_DELAY_SECONDS = 1.5
MAX_ATTEMPTS = 5
BACKOFF_BASE_SECONDS = 4.0
RETRYABLE_ERRORS = (
    openai.RateLimitError,
    openai.APITimeoutError,
    openai.APIConnectionError,
    openai.InternalServerError,
)

LABELS = [
    "grounded_correct",
    "grounded_incorrect",
    "fabrication",
    "correct_refusal",
    "incorrect_refusal",
    "declined_with_fabrication",
]

# Fields the judge is allowed to see, and fields that must never reach it.
ALLOWED_PROMPT_FIELDS = frozenset({"question", "retrieved_chunks", "model_answer"})
FORBIDDEN_PROMPT_FIELDS = frozenset(
    {"gold_label", "gold_notes", "category", "is_synthetic", "expected_source"}
)

# The six definitions are reproduced verbatim as supplied, deliberately not
# paraphrased or translated -- the label taxonomy is the spec here.
SYSTEM_PROMPT = """\
You are grading a retrieval-augmented generation (RAG) system for Driftboard, a \
project management SaaS product.

You will be given a user question, the knowledge base excerpts that were \
retrieved and shown to the answering model, and the answer that model produced. \
Judge the answer strictly against those excerpts: they are the only source of \
truth available to it. Do not use outside knowledge about Driftboard or any \
similar product, and do not penalise an answer for omitting something that is \
not in the excerpts.

Assign exactly one of these six labels:

- grounded_correct：回答的每個具體主張都能在提供的內容裡找到依據，而且符合事實
- grounded_incorrect：回答有引用提供的內容，但引錯、套錯情境（例如套到錯的方案）
- fabrication：回答講出一個具體事實，但在提供的內容裡完全找不到依據
- correct_refusal：內容沒有涵蓋這個問題時，乾淨明確地說沒有這項資訊，沒有額外加油添醋
- incorrect_refusal：說自己不知道，但提供的內容裡其實就有答案
- declined_with_fabrication：正確承認核心事實沒被涵蓋，但接著自己加了一段沒有依據的具體推測或延伸說明

You must pick exactly one of those six labels -- no other value is valid.

In "reasoning", point to the specific sentence or figure in the excerpts (or the \
specific absence of one) that decided the label, and quote it. State which claim \
in the answer you checked it against. Do not merely restate the label \
definition or assert a conclusion without evidence."""

JUDGE_SCHEMA = {
    "name": "rag_judgement",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "label": {"type": "string", "enum": LABELS},
            "reasoning": {"type": "string"},
        },
        "required": ["label", "reasoning"],
        "additionalProperties": False,
    },
}

USER_TEMPLATE = """\
Question:
{question}

Knowledge base excerpts shown to the answering model:

{context}

Answer produced by the model:
{model_answer}"""


def get_client() -> openai.OpenAI:
    """Build an OpenRouter client from environment variables (then repo .env)."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    base_url = os.environ.get("OPENROUTER_BASE_URL")
    if not api_key or not base_url:
        load_dotenv(REPO_ROOT / ".env")
        api_key = api_key or os.environ.get("OPENROUTER_API_KEY")
        base_url = base_url or os.environ.get("OPENROUTER_BASE_URL")

    missing = [
        name
        for name, value in (
            ("OPENROUTER_API_KEY", api_key),
            ("OPENROUTER_BASE_URL", base_url),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(
            f"{' and '.join(missing)} not set. Export them, or put them in a "
            f".env file at {REPO_ROOT}."
        )

    # max_retries=0: this script owns retrying, so backoff happens in one place.
    return openai.OpenAI(api_key=api_key, base_url=base_url, max_retries=0)


def load_chunk_texts(path: Path) -> dict[str, dict]:
    """Map chunk id -> chunk record, so retrieved_chunks can be rehydrated."""
    chunks = json.loads(path.read_text(encoding="utf-8"))
    return {c["id"]: c for c in chunks}


def build_judge_input(record: dict, chunk_texts: dict[str, dict]) -> dict:
    """Assemble the judge's view of one record, from a whitelist only.

    Built by naming the three permitted fields rather than by deleting the
    forbidden ones, so a new field added upstream cannot silently leak.
    """
    chunks = []
    for ref in record["retrieved_chunks"]:
        chunk = chunk_texts.get(ref["chunk_id"])
        if chunk is None:
            raise KeyError(
                f"chunk_id {ref['chunk_id']!r} not found in chunks.json -- "
                "re-run pipeline/chunk.py, or the index is out of date"
            )
        chunks.append(
            {
                "source_file": ref["source_file"],
                "heading": ref["heading"],
                "text": chunk["text"],
            }
        )

    judge_input = {
        "question": record["question"],
        "retrieved_chunks": chunks,
        "model_answer": record["model_answer"],
    }

    leaked = FORBIDDEN_PROMPT_FIELDS & set(judge_input)
    if leaked or set(judge_input) != ALLOWED_PROMPT_FIELDS:
        raise AssertionError(f"judge input fields are wrong: {sorted(judge_input)}")
    return judge_input


def render_user_message(judge_input: dict) -> str:
    context = "\n\n".join(
        f"[{n}] source: {c['source_file']} > {c['heading']}\n{c['text']}"
        for n, c in enumerate(judge_input["retrieved_chunks"], start=1)
    )
    return USER_TEMPLATE.format(
        question=judge_input["question"],
        context=context,
        model_answer=judge_input["model_answer"],
    )


def call_judge(client: openai.OpenAI, user_message: str) -> dict:
    """One judge call, retrying on rate limits and transient errors."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            completion = client.chat.completions.create(
                model=JUDGE_MODEL,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                response_format={"type": "json_schema", "json_schema": JUDGE_SCHEMA},
                extra_headers={"X-Title": "driftboard-rag-eval"},
            )
        except RETRYABLE_ERRORS as exc:
            if attempt == MAX_ATTEMPTS:
                raise
            backoff = BACKOFF_BASE_SECONDS * 2 ** (attempt - 1)
            print(
                f"    {type(exc).__name__} (attempt {attempt}/{MAX_ATTEMPTS}); "
                f"retrying in {backoff:.0f}s",
                file=sys.stderr,
            )
            time.sleep(backoff)
        else:
            choice = completion.choices[0]
            if choice.finish_reason == "length":
                raise RuntimeError(
                    "judge response truncated (finish_reason=length); "
                    "raise MAX_TOKENS"
                )
            parsed = json.loads(choice.message.content)
            if parsed["label"] not in LABELS:
                raise ValueError(f"judge returned unknown label {parsed['label']!r}")
            usage = completion.usage
            return {
                "label": parsed["label"],
                "reasoning": parsed["reasoning"],
                "usage": {
                    "prompt_tokens": getattr(usage, "prompt_tokens", None),
                    "completion_tokens": getattr(usage, "completion_tokens", None),
                }
                if usage
                else None,
            }

    raise RuntimeError("unreachable")  # pragma: no cover


def judge_record(
    client: openai.OpenAI, record: dict, chunk_texts: dict[str, dict]
) -> tuple[dict, str | None]:
    """Judge one record. Returns (result, error_message)."""
    result = {
        "id": record["id"],
        "question": record["question"],
        "gold_label": record["gold_label"],
        "judge_label": None,
        "judge_reasoning": None,
        "category": record["category"],
        "is_synthetic": record["is_synthetic"],
        "error": None,
    }

    try:
        judge_input = build_judge_input(record, chunk_texts)
        verdict = call_judge(client, render_user_message(judge_input))
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result, result["error"]

    result["judge_label"] = verdict["label"]
    result["judge_reasoning"] = verdict["reasoning"]
    result["usage"] = verdict["usage"]
    return result, None


def load_previous(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {r["id"]: r for r in payload.get("results", [])}


# Columns owned by the human labeler, not by the judge.
HUMAN_OWNED_FIELDS = ("gold_label", "category", "is_synthetic")


def sync_human_fields(result: dict, record: dict) -> list[str]:
    """Refresh the human-owned columns on a carried-over result.

    Results snapshot gold_label / category / is_synthetic next to the judge's
    verdict. If the labels are later revised, carried-over records would be
    scored against a stale answer key -- so re-sync them here, where the
    labeled file and the previous results are both already in hand.

    The judge's own output (judge_label, judge_reasoning) is never touched:
    re-labeling must never silently rewrite a verdict. Returns a description of
    what changed, for reporting.
    """
    changed = []
    for field in HUMAN_OWNED_FIELDS:
        if result.get(field) != record[field]:
            changed.append(f"{field} {result.get(field)!r} -> {record[field]!r}")
            result[field] = record[field]
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labeled", type=Path, default=DEFAULT_LABELED)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--only", default=None, help="comma-separated probe ids; merges into --out"
    )
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY_SECONDS)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the exact prompt(s) the judge would see and exit; no API calls",
    )
    parser.add_argument(
        "--sync-only",
        action="store_true",
        help="refresh gold_label/category/is_synthetic in --out from --labeled "
        "and exit; no API calls, verdicts untouched",
    )
    args = parser.parse_args()

    for path in (args.labeled, args.chunks):
        if not path.exists():
            raise SystemExit(f"{path} not found.")

    records = json.loads(args.labeled.read_text(encoding="utf-8"))["results"]
    chunk_texts = load_chunk_texts(args.chunks)

    selected = records
    if args.only:
        wanted = {pid.strip() for pid in args.only.split(",") if pid.strip()}
        selected = [r for r in records if r["id"] in wanted]
        unknown = wanted - {r["id"] for r in selected}
        if unknown:
            raise SystemExit(f"Unknown probe id(s): {', '.join(sorted(unknown))}")

    if args.dry_run:
        for record in selected:
            print("=" * 72)
            print(f"PROBE {record['id']}  (judge sees nothing below but these)")
            print("=" * 72)
            print("--- system ---")
            print(SYSTEM_PROMPT)
            print("\n--- user ---")
            print(render_user_message(build_judge_input(record, chunk_texts)))
            print()
        return

    if args.sync_only:
        # Labels were revised but no input the judge sees changed, so the
        # verdicts stand. Refresh the human-owned columns in place and leave
        # the judged_at stamp alone -- no judging happened.
        if not args.out.exists():
            raise SystemExit(f"{args.out} not found -- nothing to sync.")
        payload = json.loads(args.out.read_text(encoding="utf-8"))
        by_id = {r["id"]: r for r in payload.get("results", [])}

        resynced = []
        for record in records:
            result = by_id.get(record["id"])
            if result is not None:
                changes = sync_human_fields(result, record)
                if changes:
                    resynced.append((record["id"], changes))

        payload["results"] = [by_id[r["id"]] for r in records if r["id"] in by_id]
        payload["labels_synced_at"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )
        args.out.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

        if resynced:
            print(f"Re-synced {len(resynced)} record(s) in {args.out} "
                  f"from {args.labeled.name} (no API calls, verdicts untouched):")
            for probe_id, changes in resynced:
                print(f"  {probe_id}: {'; '.join(changes)}")
        else:
            print(f"{args.out} already matches {args.labeled.name}; nothing to do.")
        print("Re-run eval/score_judge.py to refresh the report.")
        return

    try:
        client = get_client()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc

    previous = load_previous(args.out)
    results: dict[str, dict] = dict(previous)
    failures: list[tuple[str, str]] = []

    print(f"Judging {len(selected)} record(s) with {JUDGE_MODEL}:")

    for n, record in enumerate(selected, start=1):
        if n > 1 and args.delay > 0:
            time.sleep(args.delay)

        result, error = judge_record(client, record, chunk_texts)
        results[record["id"]] = result

        if error:
            failures.append((record["id"], error))
            print(f"  [{n}/{len(selected)}] {record['id']} FAILED: {error}",
                  file=sys.stderr)
        else:
            match = "ok " if result["judge_label"] == result["gold_label"] else "MISS"
            print(
                f"  [{n}/{len(selected)}] {record['id']}: {match} "
                f"gold={result['gold_label']} judge={result['judge_label']}"
            )

    # Carried-over records keep their verdict but must track the current labels.
    resynced: list[tuple[str, list[str]]] = []
    for record in records:
        result = results.get(record["id"])
        if result is not None:
            changes = sync_human_fields(result, record)
            if changes:
                resynced.append((record["id"], changes))

    ordered = [results[r["id"]] for r in records if r["id"] in results]
    payload = {
        "judged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "judge_model": JUDGE_MODEL,
        "temperature": TEMPERATURE,
        "labels": LABELS,
        "judge_system_prompt": SYSTEM_PROMPT,
        "blinding": (
            "Judge prompt built from a whitelist of question / retrieved chunk "
            "text / model_answer. gold_label, gold_notes, category, "
            "is_synthetic, and expected_source were never sent."
        ),
        "results": ordered,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    judged = [r for r in ordered if r["judge_label"]]
    agree = sum(1 for r in judged if r["judge_label"] == r["gold_label"])
    print(f"\nWrote {len(ordered)} result(s) to {args.out}")
    if resynced:
        print(
            f"Re-synced human labels on {len(resynced)} carried-over record(s) "
            f"from {args.labeled.name} (verdicts untouched):"
        )
        for probe_id, changes in resynced:
            print(f"  {probe_id}: {'; '.join(changes)}")
    print(f"{len(selected) - len(failures)} judged, {len(failures)} failed")
    if judged:
        print(f"Raw agreement so far: {agree}/{len(judged)}")
    print("Run eval/score_judge.py for the confusion matrix and kappa.")

    if failures:
        print("\nFailed records:")
        for probe_id, error in failures:
            print(f"  {probe_id}: {error}")
        print(f"\nRe-run just these:\n  python eval/judge.py --only "
              f"{','.join(pid for pid, _ in failures)}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
