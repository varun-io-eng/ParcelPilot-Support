from __future__ import annotations

import re
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path

from pypdf import PdfReader

from app.config import settings

CHUNK_SIZE = 600


class SourceAuthority(IntEnum):
    CUSTOMER_AGREEMENT = 1
    CURRENT_POLICY = 2
    SOP = 3
    PRODUCT_GUIDE = 4
    DEPRECATED = 5
    HISTORICAL_TICKET = 6


AUTHORITY_BY_DOC = {
    "01_Support_Policy_v3_CURRENT": SourceAuthority.CURRENT_POLICY,
    "02_Support_Policy_v2_DEPRECATED": SourceAuthority.DEPRECATED,
    "03_Cancellation_and_Service_Credit_SOP_v4": SourceAuthority.SOP,
    "04_Product_Operations_Guide_and_Known_Issues": SourceAuthority.PRODUCT_GUIDE,
    "05_Northstar_Logistics_Enterprise_Agreement": SourceAuthority.CUSTOMER_AGREEMENT,
    "06_LumenWorks_Service_Agreement": SourceAuthority.CUSTOMER_AGREEMENT,
}


@dataclass
class DocumentChunk:
    chunk_id: str
    doc_id: str
    title: str
    text: str
    authority: SourceAuthority
    account_scope: str | None = None  # ACC-NSL etc for agreements
    deprecated: bool = False


class DocumentIndex:
    def __init__(self) -> None:
        self.chunks: list[DocumentChunk] = []

    def build(self) -> None:
        self.chunks = []
        docs_dir = settings.data_path / "documents"
        seed_dir = docs_dir / "seed"

        for path in sorted(seed_dir.glob("*.txt")):
            self._ingest_text(path.stem, path.read_text(encoding="utf-8"))

        for path in sorted(docs_dir.glob("*.pdf")):
            text = self._read_pdf(path)
            doc_id = path.stem
            self._ingest_text(doc_id, text, replace_doc=doc_id)

        self._ingest_historical_tickets()

    def _read_pdf(self, path: Path) -> str:
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    def _doc_meta(self, doc_id: str) -> tuple[str, SourceAuthority, str | None, bool]:
        authority = AUTHORITY_BY_DOC.get(doc_id, SourceAuthority.PRODUCT_GUIDE)
        deprecated = authority == SourceAuthority.DEPRECATED
        account_scope = None
        if "Northstar" in doc_id:
            account_scope = "ACC-NSL"
        elif "LumenWorks" in doc_id:
            account_scope = "ACC-LWM"
        title = doc_id.replace("_", " ")
        return title, authority, account_scope, deprecated

    def _ingest_text(self, doc_id: str, text: str, replace_doc: str | None = None) -> None:
        if replace_doc:
            self.chunks = [c for c in self.chunks if c.doc_id != replace_doc]
            doc_id = replace_doc

        title, authority, account_scope, deprecated = self._doc_meta(doc_id)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        buf = ""
        idx = 0
        for para in paragraphs:
            if len(buf) + len(para) > CHUNK_SIZE and buf:
                self.chunks.append(
                    DocumentChunk(
                        chunk_id=f"{doc_id}#{idx}",
                        doc_id=doc_id,
                        title=title,
                        text=buf.strip(),
                        authority=authority,
                        account_scope=account_scope,
                        deprecated=deprecated,
                    )
                )
                idx += 1
                buf = para + "\n"
            else:
                buf += para + "\n"
        if buf.strip():
            self.chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc_id}#{idx}",
                    doc_id=doc_id,
                    title=title,
                    text=buf.strip(),
                    authority=authority,
                    account_scope=account_scope,
                    deprecated=deprecated,
                )
            )

    def _ingest_historical_tickets(self) -> None:
        from app.db.store import data_store

        for ticket in data_store.tickets:
            if not ticket.get("resolution"):
                continue
            text = (
                f"Historical ticket {ticket['ticket_id']} for account {ticket['account_id']}. "
                f"Subject: {ticket['subject']}. Resolution: {ticket['resolution']}. "
                "WARNING: Historical resolutions may be incorrect — use for context only."
            )
            self.chunks.append(
                DocumentChunk(
                    chunk_id=f"ticket-{ticket['ticket_id']}",
                    doc_id=f"HISTORICAL_{ticket['ticket_id']}",
                    title=f"Historical ticket {ticket['ticket_id']}",
                    text=text,
                    authority=SourceAuthority.HISTORICAL_TICKET,
                    account_scope=ticket["account_id"],
                    deprecated=False,
                )
            )

    def search(
        self,
        query: str,
        account_id: str | None = None,
        include_deprecated: bool = False,
        top_k: int = 6,
    ) -> list[dict]:
        terms = [t.lower() for t in re.findall(r"\w+", query) if len(t) > 2]
        scored: list[tuple[float, DocumentChunk]] = []

        for chunk in self.chunks:
            if chunk.deprecated and not include_deprecated:
                continue
            if chunk.account_scope and account_id and chunk.account_scope != account_id:
                if chunk.authority == SourceAuthority.CUSTOMER_AGREEMENT:
                    continue
            text_lower = chunk.text.lower()
            score = sum(2.0 for t in terms if t in text_lower)
            if score == 0:
                continue
            # Higher authority = lower number = better
            score += (7 - chunk.authority.value) * 0.5
            if chunk.authority == SourceAuthority.HISTORICAL_TICKET:
                score *= 0.3
            scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, chunk in scored[:top_k]:
            results.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "doc_id": chunk.doc_id,
                    "title": chunk.title,
                    "excerpt": chunk.text[:500],
                    "authority": chunk.authority.name,
                    "authority_rank": chunk.authority.value,
                    "account_scope": chunk.account_scope,
                    "deprecated": chunk.deprecated,
                    "reliability_note": _reliability_note(chunk),
                    "score": round(score, 2),
                }
            )
        return results


def _reliability_note(chunk: DocumentChunk) -> str:
    if chunk.deprecated:
        return "DEPRECATED — superseded by current policy v3"
    if chunk.authority == SourceAuthority.HISTORICAL_TICKET:
        return "Historical context only — may contain incorrect guidance"
    if chunk.authority == SourceAuthority.CUSTOMER_AGREEMENT:
        return "Customer agreement — overrides general policy when more favorable"
    if chunk.authority == SourceAuthority.CURRENT_POLICY:
        return "Current official policy"
    return "Supporting documentation"


doc_index = DocumentIndex()
