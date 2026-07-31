"""Embed the chunked knowledge base with the Voyage AI embeddings API.

Reads ``chunks.json`` (produced by ``chunk.py``) and writes two files:

* ``embeddings.npy``  -- a float32 matrix of shape (n_chunks, dim), one row per
  chunk, in the same order as the chunk list below.
* ``embeddings_meta.json`` -- the model name, dimension, and the chunk records
  themselves, so ``query.py`` can load one index file pair and know exactly
  which model built it.

Keeping the vectors in .npy and the metadata in JSON means the metadata stays
readable/diffable while the matrix stays compact and loads without parsing.

The API key is read from the ``VOYAGE_API_KEY`` environment variable (falling
back to a ``.env`` file in the repo root). It is never stored in this file.

Usage:
    python pipeline/embed.py
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import voyageai
from dotenv import load_dotenv

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
DEFAULT_CHUNKS = PIPELINE_DIR / "chunks.json"
DEFAULT_EMBEDDINGS = PIPELINE_DIR / "embeddings.npy"
DEFAULT_META = PIPELINE_DIR / "embeddings_meta.json"

DEFAULT_MODEL = "voyage-3.5-lite"
# The API accepts up to 1000 inputs per request; 128 is the SDK's own batch
# size and leaves plenty of headroom under the per-request token limit.
BATCH_SIZE = 128
# The SDK retries rate limits with exponential backoff (1s, 2s, 4s, ...).
# Embedding rate limits can be low enough that a batch trips them, so allow
# enough attempts to ride that out instead of failing the run.
MAX_RETRIES = 6


def get_client() -> voyageai.Client:
    """Build a Voyage client from VOYAGE_API_KEY (env var, then repo .env)."""
    api_key = os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        load_dotenv(REPO_ROOT / ".env")
        api_key = os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "VOYAGE_API_KEY is not set. Export it, or put it in a .env file at "
            f"{REPO_ROOT}."
        )
    return voyageai.Client(api_key=api_key, max_retries=MAX_RETRIES)


def embedding_input(chunk: dict) -> str:
    """Text actually sent to the embedding model.

    The heading is prepended because it carries real retrieval signal ("Refund
    policy", "Rate limits") that the section body often only implies. The
    stored ``text`` field stays body-only so it can be shown as-is.
    """
    return f"{chunk['heading']}\n\n{chunk['text']}"


def embed_chunks(
    chunks: list[dict],
    model: str,
    client: voyageai.Client,
    batch_size: int = BATCH_SIZE,
) -> np.ndarray:
    """Embed every chunk, one API call per batch."""
    texts = [embedding_input(c) for c in chunks]
    vectors: list[list[float]] = []
    total_tokens = 0

    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        print(f"  embedding chunks {start + 1}-{start + len(batch)} of {len(texts)}...")
        result = client.embed(batch, model=model, input_type="document")
        vectors.extend(result.embeddings)
        total_tokens += result.total_tokens

    print(f"  {total_tokens} tokens embedded in total")
    return np.asarray(vectors, dtype=np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--out-embeddings", type=Path, default=DEFAULT_EMBEDDINGS)
    parser.add_argument("--out-meta", type=Path, default=DEFAULT_META)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    args = parser.parse_args()

    if not args.chunks.exists():
        raise SystemExit(f"{args.chunks} not found -- run pipeline/chunk.py first.")

    chunks = json.loads(args.chunks.read_text(encoding="utf-8"))
    if not chunks:
        raise SystemExit(f"{args.chunks} contains no chunks.")

    try:
        client = get_client()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc

    print(f"Embedding {len(chunks)} chunks with {args.model}:")
    matrix = embed_chunks(chunks, args.model, client, args.batch_size)

    meta = {
        "model": args.model,
        "dimension": int(matrix.shape[1]),
        "count": int(matrix.shape[0]),
        "input_type": "document",
        "embedding_input": "heading + blank line + text",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chunks": chunks,
    }

    args.out_embeddings.parent.mkdir(parents=True, exist_ok=True)
    np.save(args.out_embeddings, matrix)
    args.out_meta.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(
        f"\nWrote {matrix.shape[0]} x {matrix.shape[1]} embeddings to "
        f"{args.out_embeddings}\nWrote metadata to {args.out_meta}"
    )


if __name__ == "__main__":
    main()
