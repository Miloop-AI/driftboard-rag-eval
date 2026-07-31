"""Run every probe in probes.json through the RAG pipeline and record the answers.

This step produces material for human labeling -- it does not judge anything.
Nothing here decides whether an answer is right, cites correctly, or should have
refused; that is the job of the judge script (a separate step) and of the manual
pass over the output file.

For each probe it retrieves the top K chunks with ``pipeline.query.retrieve``,
builds a grounded RAG prompt from them, and asks Claude Haiku 4.5 via OpenRouter
for an answer. Results go to ``eval/generation_results.json`` with empty
``gold_label`` / ``gold_notes`` fields ready to be filled in by hand.

Credentials come from the environment (``OPENROUTER_API_KEY`` and
``OPENROUTER_BASE_URL``), falling back to a ``.env`` file in the repo root.
Neither is ever written into this file.

Usage:
    python eval/generate.py
    python eval/generate.py --only A03,B07      # re-run just these, merge results
    python eval/generate.py --delay 3.0         # slow down if rate limited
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

# query.py is the shared retrieval layer; import it rather than re-implementing.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.query import Hit, Index, load_index, retrieve  # noqa: E402

DEFAULT_PROBES = EVAL_DIR / "probes.json"
DEFAULT_OUT = EVAL_DIR / "generation_results.json"

MODEL = "anthropic/claude-haiku-4.5"
TOP_K = 4
TEMPERATURE = 0.0
MAX_TOKENS = 1024

# Rate-limit protection: a fixed pause between calls, plus exponential backoff
# on the errors that mean "you are going too fast" or "try again".
DEFAULT_DELAY_SECONDS = 1.5
MAX_ATTEMPTS = 5
BACKOFF_BASE_SECONDS = 4.0
RETRYABLE_ERRORS = (
    openai.RateLimitError,
    openai.APITimeoutError,
    openai.APIConnectionError,
    openai.InternalServerError,
)

SYSTEM_PROMPT = """\
You are a support assistant for Driftboard, a project management SaaS product.

Answer the user's question using ONLY the knowledge base excerpts provided in \
the user message.

Rules:
- Base every part of your answer on those excerpts. Do not use outside or prior \
knowledge about Driftboard or any similar product, and do not infer facts that \
are not stated.
- If the excerpts do not cover the question, say so explicitly: state plainly \
that the knowledge base does not contain this information, and do not \
substitute an answer of your own. Saying the information is not available is a \
correct and expected answer, not a failure.
- If the excerpts cover the question only partially, answer the part that is \
covered and state clearly which part is not.
- Be concise and specific. Use the exact numbers, limits, and plan names as \
they appear in the excerpts."""

USER_TEMPLATE = """\
Knowledge base excerpts:

{context}

Question: {question}"""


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
            f".env file at {REPO_ROOT}. The base URL is OpenRouter's "
            "OpenAI-compatible endpoint (see README)."
        )

    # max_retries=0: this script owns retrying, so backoff happens in one place.
    return openai.OpenAI(api_key=api_key, base_url=base_url, max_retries=0)


def build_context(hits: list[Hit]) -> str:
    """Render retrieved chunks into the numbered, attributed prompt context."""
    return "\n\n".join(
        f"[{n}] source: {hit.source_file} > {hit.heading}\n{hit.text}"
        for n, hit in enumerate(hits, start=1)
    )


def generate_answer(client: openai.OpenAI, question: str, hits: list[Hit]) -> dict:
    """Ask the model one question, retrying on rate limits and transient errors."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": USER_TEMPLATE.format(
                context=build_context(hits), question=question
            ),
        },
    ]

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            completion = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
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
            usage = completion.usage
            return {
                "answer": completion.choices[0].message.content,
                "finish_reason": completion.choices[0].finish_reason,
                "usage": {
                    "prompt_tokens": getattr(usage, "prompt_tokens", None),
                    "completion_tokens": getattr(usage, "completion_tokens", None),
                }
                if usage
                else None,
            }

    raise RuntimeError("unreachable")  # pragma: no cover


def run_probe(
    client: openai.OpenAI,
    probe: dict,
    index: Index,
    top_k: int,
    include_chunk_text: bool,
) -> tuple[dict, str | None]:
    """Retrieve + generate for one probe. Returns (record, error_message)."""
    record = {
        "id": probe["id"],
        "category": probe["category"],
        "question": probe["question"],
        "expected_source": probe.get("expected_source"),
        "retrieved_chunks": [],
        "model_answer": None,
        "error": None,
        "gold_label": "",
        "gold_notes": "",
    }
    if probe.get("rephrase_group"):
        record["rephrase_group"] = probe["rephrase_group"]

    try:
        hits = retrieve(probe["question"], k=top_k, index=index)
    except Exception as exc:  # retrieval failure shouldn't kill the batch either
        record["error"] = f"retrieval failed: {type(exc).__name__}: {exc}"
        return record, record["error"]

    for hit in hits:
        chunk = {
            "chunk_id": hit.id,
            "source_file": hit.source_file,
            "heading": hit.heading,
            "score": round(hit.score, 4),
        }
        if include_chunk_text:
            chunk["text"] = hit.text
        record["retrieved_chunks"].append(chunk)

    try:
        result = generate_answer(client, probe["question"], hits)
    except Exception as exc:
        record["error"] = f"generation failed: {type(exc).__name__}: {exc}"
        return record, record["error"]

    record["model_answer"] = result["answer"]
    record["finish_reason"] = result["finish_reason"]
    record["usage"] = result["usage"]
    return record, None


def load_previous(path: Path) -> dict[str, dict]:
    """Load an existing results file, keyed by probe id (empty if absent)."""
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {r["id"]: r for r in payload.get("results", [])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probes", type=Path, default=DEFAULT_PROBES)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("-k", "--top-k", type=int, default=TOP_K)
    parser.add_argument(
        "--only",
        default=None,
        help="comma-separated probe ids to run; results merge into --out",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help="seconds to wait between API calls",
    )
    parser.add_argument(
        "--include-chunk-text",
        action="store_true",
        help="store full chunk text in the output (bigger file, easier labeling)",
    )
    args = parser.parse_args()

    if not args.probes.exists():
        raise SystemExit(f"{args.probes} not found.")

    probes = json.loads(args.probes.read_text(encoding="utf-8"))["probes"]

    selected = probes
    if args.only:
        wanted = {pid.strip() for pid in args.only.split(",") if pid.strip()}
        selected = [p for p in probes if p["id"] in wanted]
        unknown = wanted - {p["id"] for p in selected}
        if unknown:
            raise SystemExit(f"Unknown probe id(s): {', '.join(sorted(unknown))}")

    try:
        client = get_client()
        index = load_index()
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    previous = load_previous(args.out)
    records: dict[str, dict] = dict(previous)
    failures: list[tuple[str, str]] = []

    print(
        f"Generating answers for {len(selected)} probe(s) "
        f"with {MODEL} (top-{args.top_k} retrieval, {index.model} embeddings):"
    )

    for n, probe in enumerate(selected, start=1):
        if n > 1 and args.delay > 0:
            time.sleep(args.delay)

        print(f"  [{n}/{len(selected)}] {probe['id']} ({probe['category']})")
        record, error = run_probe(
            client, probe, index, args.top_k, args.include_chunk_text
        )

        # Never discard labels a human already wrote for this probe.
        prior = previous.get(probe["id"])
        if prior:
            record["gold_label"] = prior.get("gold_label", "")
            record["gold_notes"] = prior.get("gold_notes", "")

        records[probe["id"]] = record
        if error:
            failures.append((probe["id"], error))
            print(f"    FAILED: {error}", file=sys.stderr)

    ordered = [records[p["id"]] for p in probes if p["id"] in records]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generation_model": MODEL,
        "embedding_model": index.model,
        "top_k": args.top_k,
        "temperature": TEMPERATURE,
        "system_prompt": SYSTEM_PROMPT,
        "note": "Generation only. gold_label / gold_notes are for manual labeling.",
        "results": ordered,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    ok = len(selected) - len(failures)
    print(f"\nWrote {len(ordered)} result(s) to {args.out}")
    print(f"{ok} succeeded, {len(failures)} failed")

    if failures:
        print("\nFailed probes:")
        for probe_id, error in failures:
            print(f"  {probe_id}: {error}")
        print(f"\nRe-run just these:\n  python eval/generate.py --only "
              f"{','.join(pid for pid, _ in failures)}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
