"""RAG ingestion, clause-preserving chunking, and PostgreSQL/pgvector similarity retrieval."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import pymupdf as fitz
from docx import Document as DocxDocument
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import detect_pgvector_support
from app.models.compliance import Regulation, RegulationChunk
from app.rag.embeddings import cosine_similarity, generate_embedding

CLAUSE_PATTERN = re.compile(
    r"(?:Section|Sec\.|Clause|Reg\.|Regulation|Rule|Table)\s+[A-Za-z0-9.\-()]+",
    re.IGNORECASE,
)


def _format_pgvector_literal(vec: List[float]) -> str:
    return "[" + ",".join(f"{float(v):.6f}" for v in vec) + "]"


def extract_document_pages(file_path: Path) -> List[Dict[str, Any]]:
    """Extract text page-by-page from PDF, DOCX, or TXT regulatory documents."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        doc = fitz.open(str(file_path))
        if doc.is_encrypted:
            raise ValueError("Regulatory PDF is encrypted and cannot be ingested.")
        pages = []
        for idx, page in enumerate(doc):
            txt = page.get_text("text").strip()
            if txt:
                pages.append({"page_number": idx + 1, "text": txt})
        return pages

    if ext == ".docx":
        docx = DocxDocument(str(file_path))
        paragraphs = [p.text.strip() for p in docx.paragraphs if p.text.strip()]
        full_text = "\n\n".join(paragraphs)
        return [{"page_number": 1, "text": full_text}] if full_text else []

    if ext in {".txt", ".md"}:
        content = file_path.read_text(encoding="utf-8", errors="ignore").strip()
        return [{"page_number": 1, "text": content}] if content else []

    raise ValueError(f"Unsupported regulatory document format '{ext}'. Supported: .pdf, .docx, .txt, .md")


def chunk_pages(pages: List[Dict[str, Any]], max_chars: int = 900, overlap: int = 120) -> List[Dict[str, Any]]:
    """Split extracted regulatory pages into overlapping semantic chunks preserving clause references."""
    chunks: List[Dict[str, Any]] = []
    chunk_idx = 0
    for page in pages:
        page_num = page["page_number"]
        text_body = page["text"]
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text_body) if p.strip()]
        buffer = ""
        last_clause: Optional[str] = None

        for para in paragraphs:
            found_clauses = CLAUSE_PATTERN.findall(para)
            if found_clauses:
                last_clause = found_clauses[0]

            if len(buffer) + len(para) + 2 <= max_chars:
                buffer = f"{buffer}\n\n{para}".strip() if buffer else para
            else:
                if buffer:
                    c_match = CLAUSE_PATTERN.search(buffer)
                    chunks.append({
                        "chunk_index": chunk_idx,
                        "page_number": page_num,
                        "clause_ref": c_match.group(0) if c_match else last_clause,
                        "content": buffer,
                    })
                    chunk_idx += 1
                tail = buffer[-overlap:] if len(buffer) > overlap else ""
                buffer = f"{tail}\n\n{para}".strip() if tail else para

        if buffer:
            c_match = CLAUSE_PATTERN.search(buffer)
            chunks.append({
                "chunk_index": chunk_idx,
                "page_number": page_num,
                "clause_ref": c_match.group(0) if c_match else last_clause,
                "content": buffer,
            })
            chunk_idx += 1

    return chunks


def ingest_regulation_document(
    db: Session,
    *,
    regulation: Regulation,
    pages: List[Dict[str, Any]],
) -> int:
    """Chunk, embed, and store regulatory passages in PostgreSQL (and native pgvector if supported)."""
    chunks = chunk_pages(pages)
    if not chunks:
        raise ValueError("No readable text content found in regulatory document.")

    pgvector_active = detect_pgvector_support()
    expected_dim = get_settings().embedding_dimension
    created_chunks: List[tuple[RegulationChunk, List[float]]] = []

    for ch in chunks:
        emb_vec, model_name = generate_embedding(ch["content"])
        chunk_row = RegulationChunk(
            regulation_id=regulation.id,
            chunk_index=ch["chunk_index"],
            clause_ref=ch["clause_ref"],
            page_number=ch["page_number"],
            content=ch["content"],
            embedding_vector=emb_vec,
            embedding_model=model_name,
            metadata_json={"jurisdiction": regulation.jurisdiction, "authority": regulation.authority},
        )
        db.add(chunk_row)
        created_chunks.append((chunk_row, emb_vec))

    regulation.chunk_count = len(chunks)
    db.flush()

    if pgvector_active:
        for chunk_row, emb_vec in created_chunks:
            if len(emb_vec) == expected_dim:
                db.execute(
                    text(
                        "UPDATE regulation_chunks SET embedding_pgvector = CAST(:vec AS vector) WHERE id = :cid"
                    ),
                    {"vec": _format_pgvector_literal(emb_vec), "cid": chunk_row.id},
                )

    return len(chunks)


STOP_WORDS = {"why", "did", "what", "how", "the", "and", "for", "with", "this", "that", "from", "are", "was", "under", "can"}


def _tokenize_stems(text_val: str) -> set[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", text_val.lower())
    stems: set[str] = set()
    for t in raw_tokens:
        if len(t) < 3 or t in STOP_WORDS:
            continue
        stem = re.sub(r"(ing|ed|es|s)$", "", t) if len(t) > 4 else t
        stems.add(stem)
    return stems


def search_regulatory_passages(
    db: Session,
    *,
    query: str,
    jurisdiction: Optional[str] = None,
    top_k: int = 5,
    min_score: float = 0.12,
    jurisdictions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Retrieve matching regulatory chunks using pgvector cosine distance when supported, else JSONB fallback."""
    pgvector_active = detect_pgvector_support()
    jur_list: List[str] = list(jurisdictions or ([jurisdiction] if jurisdiction else []))
    if jur_list and "India-RERA-2016" not in jur_list:
        jur_list.append("India-RERA-2016")
    query_vec, model_name = generate_embedding(query)
    expected_dim = get_settings().embedding_dimension
    query_tokens = _tokenize_stems(query)

    scored: List[tuple[float, RegulationChunk, Regulation]] = []

    if pgvector_active and len(query_vec) == expected_dim:
        q_literal = _format_pgvector_literal(query_vec)
        sql = """
            SELECT rc.id, (1 - (rc.embedding_pgvector <=> CAST(:qvec AS vector))) AS vec_score
            FROM regulation_chunks rc
            JOIN regulations r ON r.id = rc.regulation_id
            WHERE rc.embedding_pgvector IS NOT NULL
        """
        params: Dict[str, Any] = {"qvec": q_literal, "cand_limit": max(25, top_k * 5)}
        if jur_list:
            sql += " AND r.jurisdiction = ANY(:jurs)"
            params["jurs"] = jur_list
        sql += " ORDER BY rc.embedding_pgvector <=> CAST(:qvec AS vector) ASC LIMIT :cand_limit"

        pg_rows = db.execute(text(sql), params).fetchall()
        if pg_rows:
            chunk_ids = [r[0] for r in pg_rows]
            vec_score_map = {r[0]: float(r[1]) for r in pg_rows}
            db_rows = db.execute(
                select(RegulationChunk, Regulation)
                .join(Regulation, RegulationChunk.regulation_id == Regulation.id)
                .where(RegulationChunk.id.in_(chunk_ids))
            ).all()
            for chunk, reg in db_rows:
                vec_score = vec_score_map.get(chunk.id, 0.0)
                chunk_tokens = _tokenize_stems(chunk.content)
                lexical_overlap = (
                    len(query_tokens & chunk_tokens) / max(1, len(query_tokens))
                    if query_tokens
                    else 0.0
                )
                combined = round(0.72 * vec_score + 0.28 * lexical_overlap, 4)
                if combined >= min_score:
                    scored.append((combined, chunk, reg))

    if not scored:
        stmt = (
            select(RegulationChunk, Regulation)
            .join(Regulation, RegulationChunk.regulation_id == Regulation.id)
        )
        if jur_list:
            stmt = stmt.where(Regulation.jurisdiction.in_(jur_list))

        rows = db.execute(stmt).all()
        if not rows:
            return {
                "evidence_found": False,
                "message": "Information not available — manual verification required. No regulatory documents are indexed for this location yet.",
                "pgvector_active": pgvector_active,
                "embedding_model": model_name,
                "results": [],
            }

        for chunk, reg in rows:
            vec_score = cosine_similarity(query_vec, chunk.embedding_vector or [])
            chunk_tokens = _tokenize_stems(chunk.content)
            lexical_overlap = (
                len(query_tokens & chunk_tokens) / max(1, len(query_tokens))
                if query_tokens
                else 0.0
            )
            combined = round(0.72 * vec_score + 0.28 * lexical_overlap, 4)
            if combined >= min_score:
                scored.append((combined, chunk, reg))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_items = scored[:top_k]

    if not top_items:
        return {
            "evidence_found": False,
            "message": "Information not available — manual verification required. No indexed passage matched this question closely enough.",
            "pgvector_active": pgvector_active,
            "embedding_model": model_name,
            "results": [],
        }

    return {
        "evidence_found": True,
        "message": f"Retrieved {len(top_items)} regulatory passage(s). Check each passage's verification status before relying on it.",
        "pgvector_active": pgvector_active,
        "embedding_model": model_name,
        "results": [
            {
                "chunk_id": chunk.id,
                "regulation_id": reg.id,
                "regulation_title": reg.title,
                "authority": reg.authority,
                "jurisdiction": reg.jurisdiction,
                "source_url": reg.source_url,
                "clause_ref": chunk.clause_ref,
                "page_number": chunk.page_number,
                "content": chunk.content,
                "similarity_score": score,
                "verification_status": reg.verification_status,
                "effective_date": reg.effective_date,
                "document_type": reg.document_type,
                "state_code": getattr(reg, "state_code", None),
                "regulation_level": getattr(reg, "regulation_level", None),
            }
            for score, chunk, reg in top_items
        ],
    }
