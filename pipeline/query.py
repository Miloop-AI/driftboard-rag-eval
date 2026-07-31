"""Dense retrieval over the embedded Driftboard knowledge base.

This module is the retrieval layer the rest of the project builds on -- the
evaluation harness and (later) the live API import ``retrieve()`` rather than
shelling out to a script. It is also runnable directly for quick manual checks:

    python pipeline/query.py "how long are deleted projects recoverable?"
    python pipeline/query.py "refund policy" -k 6 --full

From other code:

    from pipeline.query import retrieve
    hits = retrieve("what are the API rate limits?", k=4)

The index (embeddings + metadata) is loaded once and cached per process, so
calling ``retrieve()`` in a loop costs one API call for the query embedding and
nothing else. Scoring is plain cosine similarity over ~60 vectors -- at this
corpus size a vector database would be pure overhead.

Retrieval only: no generation model is called here.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import voyageai
from dotenv import load_dotenv

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
DEFAULT_EMBEDDINGS = PIPELINE_DIR / "embeddings.npy"
DEFAULT_META = PIPELINE_DIR / "embeddings_meta.json"
DEFAULT_K = 4
# The SDK retries rate limits with exponential backoff (1s, 2s, 4s, ...). An
# eval loop issues one query embedding per probe in quick succession and can
# trip the embedding rate limit, so allow enough attempts to ride that out
# rather than failing the whole run.
MAX_RETRIES = 6

# Cached across calls so repeated retrieve() calls do not reload the index or
# rebuild the HTTP client.
_INDEX_CACHE: dict[tuple[str, str], "Index"] = {}
_CLIENT: voyageai.Client | None = None


@dataclass(frozen=True)
class Hit:
    """One retrieved chunk and its similarity score."""

    id: str
    source_file: str
    heading: str
    text: str
    score: float

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source_file": self.source_file,
            "heading": self.heading,
            "text": self.text,
            "score": self.score,
        }


@dataclass
class Index:
    """L2-normalized embedding matrix plus the chunk records it came from."""

    model: str
    matrix: np.ndarray
    chunks: list[dict] = field(repr=False)


# Duplicated from embed.py on purpose: this module is the one imported by the
# eval harness and the API, and it should not pull in the ingestion script.
def get_client() -> voyageai.Client:
    """Build a Voyage client from VOYAGE_API_KEY (env var, then repo .env)."""
    global _CLIENT
    if _CLIENT is not None:
        return _CLIENT

    api_key = os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        load_dotenv(REPO_ROOT / ".env")
        api_key = os.environ.get("VOYAGE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "VOYAGE_API_KEY is not set. Export it, or put it in a .env file at "
            f"{REPO_ROOT}."
        )

    _CLIENT = voyageai.Client(api_key=api_key, max_retries=MAX_RETRIES)
    return _CLIENT


def load_index(
    embeddings_path: Path = DEFAULT_EMBEDDINGS,
    meta_path: Path = DEFAULT_META,
) -> Index:
    """Load and cache the embedding index written by ``embed.py``."""
    key = (str(embeddings_path), str(meta_path))
    if key in _INDEX_CACHE:
        return _INDEX_CACHE[key]

    if not embeddings_path.exists() or not meta_path.exists():
        raise FileNotFoundError(
            f"Index not found ({embeddings_path}, {meta_path}). Run "
            "pipeline/chunk.py then pipeline/embed.py first."
        )

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    matrix = np.load(embeddings_path).astype(np.float32)
    chunks = meta["chunks"]

    if matrix.shape[0] != len(chunks):
        raise ValueError(
            f"Index is inconsistent: {matrix.shape[0]} vectors vs "
            f"{len(chunks)} chunks. Re-run pipeline/embed.py."
        )

    # Voyage returns unit vectors already; normalizing keeps the dot product a
    # true cosine even if that ever changes.
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    matrix = matrix / np.maximum(norms, 1e-12)

    index = Index(model=meta["model"], matrix=matrix, chunks=chunks)
    _INDEX_CACHE[key] = index
    return index


def embed_query(question: str, model: str) -> np.ndarray:
    """Embed a question with the same model the index was built with."""
    result = get_client().embed([question], model=model, input_type="query")
    vector = np.asarray(result.embeddings[0], dtype=np.float32)
    return vector / max(float(np.linalg.norm(vector)), 1e-12)


def retrieve(
    question: str,
    k: int = DEFAULT_K,
    index: Index | None = None,
) -> list[Hit]:
    """Return the ``k`` chunks most similar to ``question``, best first.

    Pass a pre-loaded ``index`` to retrieve against a non-default index;
    otherwise the cached default one is used.
    """
    if not question.strip():
        raise ValueError("question must not be empty")
    if k < 1:
        raise ValueError("k must be at least 1")

    index = index or load_index()
    scores = index.matrix @ embed_query(question, index.model)

    k = min(k, len(index.chunks))
    top = np.argsort(-scores)[:k]
    return [
        Hit(
            id=index.chunks[i]["id"],
            source_file=index.chunks[i]["source_file"],
            heading=index.chunks[i]["heading"],
            text=index.chunks[i]["text"],
            score=float(scores[i]),
        )
        for i in top
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieve chunks for a question.")
    parser.add_argument("question", help="the question to retrieve context for")
    parser.add_argument("-k", type=int, default=DEFAULT_K, help="number of chunks")
    parser.add_argument(
        "--full", action="store_true", help="print full chunk text, not a preview"
    )
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    parser.add_argument("--embeddings", type=Path, default=DEFAULT_EMBEDDINGS)
    parser.add_argument("--meta", type=Path, default=DEFAULT_META)
    args = parser.parse_args()

    try:
        index = load_index(args.embeddings, args.meta)
        hits = retrieve(args.question, k=args.k, index=index)
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    if args.json:
        print(json.dumps([h.to_dict() for h in hits], indent=2, ensure_ascii=False))
        return

    print(f"Question: {args.question}")
    print(f"Model: {index.model}  |  top {len(hits)} of {len(index.chunks)} chunks\n")
    for rank, hit in enumerate(hits, start=1):
        preview = hit.text if args.full else hit.text[:300].rstrip()
        if not args.full and len(hit.text) > 300:
            preview += " ..."
        print(f"[{rank}] {hit.score:.4f}  {hit.source_file} > {hit.heading}  ({hit.id})")
        print(f"{preview}\n")


if __name__ == "__main__":
    main()
