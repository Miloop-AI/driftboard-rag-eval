"""Split the Driftboard knowledge base into retrievable chunks.

Chunking rule: one chunk per level-2 (`##`) section. The KB is hand-written
reference documentation where each `##` section is already a self-contained
topic, so the author's own structure is a better retrieval boundary than a
fixed-size sliding window would be. Content that appears before the first `##`
(the paragraph under the `#` title) is kept as a leading chunk headed by the
document title.

Usage:
    python pipeline/chunk.py
    python pipeline/chunk.py --kb-dir kb --out pipeline/chunks.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
DEFAULT_KB_DIR = REPO_ROOT / "kb"
DEFAULT_OUT = PIPELINE_DIR / "chunks.json"

H1_RE = re.compile(r"^#\s+(.*)")
H2_RE = re.compile(r"^##\s+(.*)")
FENCE_RE = re.compile(r"^\s*(?:```|~~~)")


def split_sections(markdown: str) -> tuple[str | None, list[tuple[str | None, str]]]:
    """Split markdown on `##` headings.

    Returns ``(doc_title, sections)`` where ``sections`` is a list of
    ``(heading, body)`` pairs. The first pair has ``heading=None`` and holds
    whatever preceded the first `##`. Headings inside fenced code blocks are
    ignored so that shell/JSON samples do not create phantom sections.
    """
    doc_title: str | None = None
    sections: list[tuple[str | None, str]] = []
    heading: str | None = None
    body: list[str] = []
    in_fence = False

    for line in markdown.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            if doc_title is None and heading is None:
                match = H1_RE.match(line)
                if match:
                    doc_title = match.group(1).strip()
                    continue
            match = H2_RE.match(line)
            if match:
                sections.append((heading, "\n".join(body)))
                heading = match.group(1).strip()
                body = []
                continue
        body.append(line)

    sections.append((heading, "\n".join(body)))
    return doc_title, sections


def chunk_file(path: Path) -> list[dict]:
    """Turn one markdown file into a list of chunk records."""
    doc_title, sections = split_sections(path.read_text(encoding="utf-8"))
    title = doc_title or path.stem
    chunks: list[dict] = []

    for heading, body in sections:
        text = body.strip()
        if not text:
            continue
        chunks.append(
            {
                "id": f"{path.stem}#{len(chunks):02d}",
                "source_file": path.name,
                "doc_title": title,
                "heading": heading or title,
                "text": text,
            }
        )
    return chunks


def chunk_kb(kb_dir: Path) -> list[dict]:
    files = sorted(kb_dir.glob("*.md"))
    if not files:
        raise SystemExit(f"No .md files found in {kb_dir}")

    all_chunks: list[dict] = []
    for path in files:
        chunks = chunk_file(path)
        all_chunks.extend(chunks)
        print(f"  {path.name}: {len(chunks)} chunk(s)")
        if len(chunks) <= 1:
            print(
                f"    note: {path.name} has no '##' headings, so it stayed as a "
                f"single chunk. Adding '##' headings there would improve "
                f"retrieval precision.",
                file=sys.stderr,
            )
    return all_chunks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kb-dir", type=Path, default=DEFAULT_KB_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    print(f"Chunking {args.kb_dir} on '##' headings:")
    chunks = chunk_kb(args.kb_dir)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"\nWrote {len(chunks)} chunks to {args.out}")


if __name__ == "__main__":
    main()
