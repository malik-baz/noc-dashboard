import hashlib
import math
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.rag.models import Document, DocumentChunk
from app.rag.runbooks import RUNBOOKS

DIMENSIONS = 256


def local_embedding(text: str) -> list[float]:
    """Stable, dependency-free feature hashing for a reliable offline demo."""
    vector = [0.0] * DIMENSIONS
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    for token in tokens:
        digest = hashlib.sha256(token.encode()).digest()
        index = int.from_bytes(digest[:2], "big") % DIMENSIONS
        vector[index] += 1 if digest[2] & 1 else -1
    magnitude = math.sqrt(sum(value * value for value in vector)) or 1
    return [value / magnitude for value in vector]


def seed_runbooks(session: Session) -> int:
    created = 0
    for item in RUNBOOKS:
        document = session.scalar(select(Document).where(Document.slug == item["slug"]))
        content = "\n\n".join(f"{section}\n{text}" for section, text in item["sections"])
        if document is None:
            document = Document(
                slug=item["slug"], title=item["title"], category=item["category"], content=content
            )
            session.add(document)
            session.flush()
        elif document.content != content:
            raise ValueError(f"Synthetic runbook {document.slug} differs from seeded content")
        existing = set(
            session.scalars(
                select(DocumentChunk.chunk_index).where(DocumentChunk.document_id == document.id)
            )
        )
        for index, (section, text) in enumerate(item["sections"]):
            if index not in existing:
                session.add(
                    DocumentChunk(
                        document_id=document.id,
                        chunk_index=index,
                        section=section,
                        content=text,
                        embedding=local_embedding(f"{item['title']} {section} {text}"),
                    )
                )
                created += 1
    session.flush()
    return created


def retrieve(session: Session, query: str, limit: int = 3) -> list[dict]:
    distance = DocumentChunk.embedding.cosine_distance(local_embedding(query))
    rows = session.execute(
        select(DocumentChunk, Document, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .order_by(distance)
        .limit(limit)
    ).all()
    return [
        {
            "document_id": document.id,
            "title": document.title,
            "section": chunk.section,
            "content": chunk.content,
            "score": round(max(0, 1 - float(score)), 4),
        }
        for chunk, document, score in rows
    ]
