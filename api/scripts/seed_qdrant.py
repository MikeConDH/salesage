"""Seed Qdrant Cloud with embeddings of data/past_wins.jsonl.

Run once:
    cd /Users/mcshrub/fieldsage/api
    .venv/bin/python scripts/seed_qdrant.py

Re-running drops + recreates the collection (idempotent — safe to re-run after
editing past_wins.jsonl).

Embedding model: text-embedding-3-small (1536-dim, $0.02/M tokens — cheap).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load .env from repo root before importing anything that needs the keys.
ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT / ".env")

from openai import AsyncOpenAI  # noqa: E402
from qdrant_client import AsyncQdrantClient, models  # noqa: E402


COLLECTION = "past_wins"
EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536


def _doc_text(record: dict) -> str:
    """Build the embedding-input text for a past_wins record.

    Goal: capture the dimensions Pattern Matcher will query against —
    sector, persona/role, contact-state, plays, cluster tags. NOT
    raw deal_size or days_to_close (those are post-close metadata).
    """
    parts = [
        f"Company sector: {record.get('sector', '')}",
        f"Size: {record.get('size', '')}",
        f"Contact role: {record.get('contact_role', '')}",
        f"Buyer state at level 4: {', '.join(record.get('contact_state_at_l4', []))}",
        f"Sequence played: {' -> '.join(record.get('sequence_played', []))}",
        f"Cluster tags: {', '.join(record.get('cluster_tags', []))}",
        f"Outcome: {record.get('outcome', '')}",
    ]
    return ". ".join(p for p in parts if len(p.split(": ", 1)[1]) > 0)


async def embed_batch(client: AsyncOpenAI, texts: list[str]) -> list[list[float]]:
    response = await client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [d.embedding for d in response.data]


async def main() -> None:
    qdrant_url = os.environ.get("QDRANT_URL")
    qdrant_key = os.environ.get("QDRANT_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    if not (qdrant_url and qdrant_key and openai_key):
        print("Missing QDRANT_URL, QDRANT_API_KEY, or OPENAI_API_KEY in .env", file=sys.stderr)
        sys.exit(1)

    past_wins_path = ROOT / "data" / "past_wins.jsonl"
    if not past_wins_path.exists():
        print(f"Missing {past_wins_path}", file=sys.stderr)
        sys.exit(1)

    records: list[dict] = []
    with past_wins_path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    print(f"Loaded {len(records)} past_wins records")

    docs = [_doc_text(r) for r in records]
    print("Sample doc text (first record):")
    print(f"  {docs[0]}")

    openai_client = AsyncOpenAI(api_key=openai_key)
    print(f"Embedding {len(docs)} records via {EMBED_MODEL} ...")
    vectors = await embed_batch(openai_client, docs)
    print(f"  -> got {len(vectors)} vectors of dim {len(vectors[0])}")

    qdrant = AsyncQdrantClient(url=qdrant_url, api_key=qdrant_key)

    # Drop + recreate collection (idempotent re-runs).
    if await qdrant.collection_exists(COLLECTION):
        print(f"Dropping existing collection {COLLECTION!r}")
        await qdrant.delete_collection(COLLECTION)

    print(f"Creating collection {COLLECTION!r} (dim={EMBED_DIM}, distance=Cosine)")
    await qdrant.create_collection(
        collection_name=COLLECTION,
        vectors_config=models.VectorParams(size=EMBED_DIM, distance=models.Distance.COSINE),
    )

    points = [
        models.PointStruct(id=i, vector=vectors[i], payload=records[i])
        for i in range(len(records))
    ]
    await qdrant.upsert(collection_name=COLLECTION, points=points, wait=True)
    print(f"Upserted {len(points)} points")

    info = await qdrant.get_collection(COLLECTION)
    print(f"Collection status: {info.status}, points: {info.points_count}")

    # Sample search: query with the first record's vector; should return itself top-1.
    sample = await qdrant.query_points(
        collection_name=COLLECTION,
        query=vectors[0],
        limit=3,
    )
    print("Sample self-query (record[0] as query):")
    for hit in sample.points:
        print(f"  score={hit.score:.3f} -> {hit.payload.get('company')}")

    await qdrant.close()
    await openai_client.close()
    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
