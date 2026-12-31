from __future__ import annotations

import asyncio
import gc
import hashlib
import io
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import UploadFile

from app.core.config import get_settings
from app.features.documents.chunker import TextChunk, chunk_document_pages
from app.features.documents.extractors.docx_extractor import extract_docx_pages_in_memory
from app.features.documents.extractors.pdf_extractor import extract_pdf_pages_in_memory
from app.features.documents.extractors.text_extractor import extract_plain_text_in_memory
from app.features.documents.extractors.web_scraper import scrape_web_url
from app.features.documents.repository import DocumentsRepository
from app.features.documents.schemas import (
    ChunkDetailResponse,
    DocumentResponse,
    ScrapeUrlRequest,
)
from app.features.usage import UsageService, create_usage_service
from app.shared.clock import utc_now
from app.shared.embedder import Embedder
from app.shared.errors import AppError, NotFoundError
from app.shared.pagination import PaginatedResponse, PaginationParams

logger = logging.getLogger(__name__)
_background_tasks: set[asyncio.Task[Any]] = set()
INLINE_CHUNK_THRESHOLD = 4
STREAM_CHUNK_BYTES = 1024 * 1024


@dataclass(frozen=True)
class ExtractedDocumentPayload:
    title: str
    original_filename: str
    content_type: str
    size_bytes: int
    file_hash: str
    page_count: int
    total_chars: int
    chunks: list[TextChunk]


class DocumentsService:
    def __init__(
        self,
        repository: DocumentsRepository,
        embedder: Embedder,
        usage_service: UsageService | None = None,
    ) -> None:
        self.repository = repository
        self.embedder = embedder
        repo_db = getattr(repository, "db", None)
        self.usage_service = usage_service or (
            create_usage_service(repo_db) if repo_db is not None else None
        )
        self.settings = get_settings()

    async def _enforce_daily_upload_quota(self, owner_id: ObjectId) -> None:
        now = utc_now()
        start_of_day = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
        daily_files_count = await self.repository.count_daily_uploads(owner_id, start_of_day)
        if daily_files_count >= self.settings.daily_file_upload_limit:
            limit = self.settings.daily_file_upload_limit
            raise AppError(
                429,
                "DAILY_FILE_LIMIT_EXCEEDED",
                f"Daily limit of {limit} uploaded files reached across all chats. "
                "Please try again tomorrow.",
                details={"limit": limit, "period": "daily"},
            )

    async def _enforce_daily_scrape_quota(self, owner_id: ObjectId) -> None:
        now = utc_now()
        start_of_day = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
        daily_scrapes_count = await self.repository.count_daily_scrapes(owner_id, start_of_day)
        if daily_scrapes_count >= self.settings.daily_link_scrape_limit:
            limit = self.settings.daily_link_scrape_limit
            raise AppError(
                429,
                "DAILY_SCRAPE_LIMIT_EXCEEDED",
                f"Daily limit of {limit} website link scrapes reached across all sessions. "
                "Please try again tomorrow.",
                details={"limit": limit, "period": "daily"},
            )

    async def _read_upload_buffer(self, file: UploadFile) -> tuple[io.BytesIO, str, int]:
        buffer = io.BytesIO()
        hasher = hashlib.sha256()
        total_size = 0

        while chunk := await file.read(STREAM_CHUNK_BYTES):
            total_size += len(chunk)
            if total_size > self.settings.max_file_size_bytes:
                buffer.close()
                limit_mb = self.settings.max_file_size_bytes // STREAM_CHUNK_BYTES
                raise AppError(
                    413,
                    "FILE_TOO_LARGE",
                    f"File exceeds maximum allowed size of {limit_mb} MB",
                )
            hasher.update(chunk)
            buffer.write(chunk)

        if total_size == 0:
            buffer.close()
            raise AppError(400, "EMPTY_FILE", "Uploaded file is empty")

        return buffer, hasher.hexdigest(), total_size

    async def _extract_and_chunk_buffer(
        self, buffer: io.BytesIO, filename: str = ""
    ) -> tuple[str, int, int, list[TextChunk]]:
        buffer.seek(0)
        magic_bytes = buffer.read(8)
        buffer.seek(0)

        lower_name = (filename or "").lower()
        is_pdf = magic_bytes.startswith(b"%PDF-") or lower_name.endswith(".pdf")
        is_docx = magic_bytes.startswith(b"PK\x03\x04") or lower_name.endswith(".docx")
        is_markdown = lower_name.endswith((".md", ".markdown"))

        if is_pdf:
            content_type = "application/pdf"
            extractor = extract_pdf_pages_in_memory
        elif is_docx:
            content_type = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
            extractor = extract_docx_pages_in_memory
        elif is_markdown:
            content_type = "text/markdown"
            extractor = extract_plain_text_in_memory
        else:
            content_type = "text/plain"
            extractor = extract_plain_text_in_memory

        try:
            pages = await asyncio.to_thread(extractor, buffer)
        finally:
            buffer.close()
            gc.collect()

        page_count = len(pages)
        total_chars = sum(len(content) for _, content in pages)
        doc_title = filename.rsplit(".", 1)[0] if "." in filename else filename
        chunks = await asyncio.to_thread(
            chunk_document_pages, pages, 1400, 180, doc_title or None
        )
        del pages
        gc.collect()

        if not chunks:
            raise AppError(400, "NO_EXTRACTABLE_TEXT", "Document produced no usable chunks")

        return content_type, page_count, total_chars, chunks

    def _build_chunk_records(
        self,
        owner_id: ObjectId,
        session_id: ObjectId,
        doc_id: ObjectId,
        chunks: list[TextChunk],
        embeddings: list[list[float]],
        now: datetime,
    ) -> list[dict[str, Any]]:
        return [
            {
                "owner_id": owner_id,
                "session_id": session_id,
                "document_id": doc_id,
                "ordinal": c.ordinal,
                "text": c.text,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "char_start": c.char_start,
                "char_end": c.char_end,
                "text_hash": c.text_hash,
                "token_estimate": c.token_estimate,
                "embedding": emb,
                "embedding_model": self.settings.embedding_model,
                "embedding_dimension": self.settings.embedding_dimension,
                "searchable": True,
                "is_deleted": False,
                "created_at": now,
            }
            for c, emb in zip(chunks, embeddings, strict=True)
        ]

    def _build_document_record(
        self,
        doc_id: ObjectId,
        owner_id: ObjectId,
        session_id: ObjectId,
        extracted: ExtractedDocumentPayload,
        status: str,
        chunks_embedded: int,
        now: datetime,
    ) -> dict[str, Any]:
        return {
            "_id": doc_id,
            "owner_id": owner_id,
            "session_id": session_id,
            "title": extracted.title,
            "original_filename": extracted.original_filename,
            "content_type": extracted.content_type,
            "size_bytes": extracted.size_bytes,
            "file_sha256": extracted.file_hash,
            "active_file_hash": extracted.file_hash,
            "page_count": extracted.page_count,
            "char_count": extracted.total_chars,
            "chunks_total": len(extracted.chunks),
            "chunks_embedded": chunks_embedded,
            "status": status,
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        }

    async def _persist_inline_document(
        self,
        doc_id: ObjectId,
        owner_id: ObjectId,
        session_id: ObjectId,
        extracted: ExtractedDocumentPayload,
    ) -> DocumentResponse:
        now = utc_now()
        chunk_texts = [c.text for c in extracted.chunks]
        embeddings = await asyncio.to_thread(self.embedder.embed_documents, chunk_texts)

        if self.usage_service is not None:
            total_tokens = sum(c.token_estimate for c in extracted.chunks)
            await self.usage_service.record_embedding(
                user_id=owner_id,
                session_id=session_id,
                token_count=total_tokens,
                kind="embedding_document",
            )

        chunk_docs = self._build_chunk_records(
            owner_id, session_id, doc_id, extracted.chunks, embeddings, now
        )
        await self.repository.insert_chunks(chunk_docs)

        doc_record = self._build_document_record(
            doc_id, owner_id, session_id, extracted, "ready", len(extracted.chunks), now
        )
        await self.repository.insert_document(doc_record)
        return self._to_document_response(doc_record)

    async def ingest_document_stream(
        self,
        file: UploadFile,
        owner_id_str: str,
        session_id_str: str,
    ) -> DocumentResponse:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)

        await self._enforce_daily_upload_quota(owner_id)
        buffer, file_hash, total_size = await self._read_upload_buffer(file)

        existing = await self.repository.get_by_hash(owner_id, session_id, file_hash)
        if existing:
            buffer.close()
            if existing.get("status") != "failed":
                return self._to_document_response(existing)
            await self.repository.delete_document(existing["_id"], session_id, owner_id)

        content_type, page_count, total_chars, chunks = await self._extract_and_chunk_buffer(
            buffer, file.filename or ""
        )
        extracted = ExtractedDocumentPayload(
            title=file.filename or "Untitled Document",
            original_filename=file.filename or "unknown",
            content_type=content_type,
            size_bytes=total_size,
            file_hash=file_hash,
            page_count=page_count,
            total_chars=total_chars,
            chunks=chunks,
        )
        return await self._persist_or_schedule_document(owner_id, session_id, extracted)

    async def ingest_web_url(
        self,
        payload: ScrapeUrlRequest,
        owner_id_str: str,
        session_id_str: str,
    ) -> DocumentResponse:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)

        await self._enforce_daily_scrape_quota(owner_id)
        scraped = await scrape_web_url(payload.url, payload.title)
        url_hash = hashlib.sha256(scraped.url.encode("utf-8")).hexdigest()

        existing = await self.repository.get_by_hash(owner_id, session_id, url_hash)
        if existing:
            if existing.get("status") != "failed":
                return self._to_document_response(existing)
            await self.repository.delete_document(existing["_id"], session_id, owner_id)

        chunks = await asyncio.to_thread(
            chunk_document_pages, scraped.pages, 1400, 180, scraped.title
        )
        if not chunks:
            raise AppError(400, "NO_EXTRACTABLE_TEXT", "Scraped URL produced no usable chunks")

        extracted = ExtractedDocumentPayload(
            title=scraped.title,
            original_filename=scraped.url,
            content_type="text/html;source=web",
            size_bytes=scraped.total_chars,
            file_hash=url_hash,
            page_count=len(scraped.pages),
            total_chars=scraped.total_chars,
            chunks=chunks,
        )
        return await self._persist_or_schedule_document(owner_id, session_id, extracted)

    async def _persist_or_schedule_document(
        self,
        owner_id: ObjectId,
        session_id: ObjectId,
        extracted: ExtractedDocumentPayload,
    ) -> DocumentResponse:
        doc_id = ObjectId()
        doc_record = self._build_document_record(
            doc_id, owner_id, session_id, extracted, "processing", 0, utc_now()
        )
        await self.repository.insert_document(doc_record)

        task = asyncio.create_task(
            self._index_chunks_background(
                doc_id=doc_id,
                owner_id=owner_id,
                session_id=session_id,
                chunks=extracted.chunks,
            )
        )
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)
        return self._to_document_response(doc_record)

    async def _index_chunks_background(
        self,
        doc_id: ObjectId,
        owner_id: ObjectId,
        session_id: ObjectId,
        chunks: list[TextChunk],
    ) -> None:
        try:
            embedded_count = 0
            now = utc_now()

            for i in range(0, len(chunks), INLINE_CHUNK_THRESHOLD):
                batch_chunks = chunks[i : i + INLINE_CHUNK_THRESHOLD]
                batch_texts = [c.text for c in batch_chunks]
                batch_embeddings = await asyncio.to_thread(
                    self.embedder.embed_documents, batch_texts
                )
                batch_docs = self._build_chunk_records(
                    owner_id, session_id, doc_id, batch_chunks, batch_embeddings, now
                )
                await self.repository.insert_chunks(batch_docs)
                embedded_count += len(batch_docs)
                await self.repository.update_document_status(
                    doc_id=doc_id,
                    status="processing",
                    chunks_embedded=embedded_count,
                    updated_at=utc_now(),
                )
                gc.collect()
                await asyncio.sleep(0.02)

            if self.usage_service is not None:
                total_tokens = sum(c.token_estimate for c in chunks)
                await self.usage_service.record_embedding(
                    user_id=owner_id,
                    session_id=session_id,
                    token_count=total_tokens,
                    kind="embedding_document",
                )

            await self.repository.update_document_status(
                doc_id=doc_id,
                status="ready",
                chunks_embedded=len(chunks),
                updated_at=utc_now(),
            )
        except Exception as e:
            logger.exception("Background chunk indexing failed for doc %s: %s", doc_id, e)
            await self.repository.update_document_status(
                doc_id=doc_id,
                status="failed",
                updated_at=utc_now(),
            )

    async def list_documents(
        self, owner_id_str: str, session_id_str: str, pagination: PaginationParams
    ) -> PaginatedResponse[DocumentResponse]:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)
        items, total = await self.repository.list_by_session(
            owner_id, session_id, pagination.skip, pagination.limit
        )
        doc_responses = [self._to_document_response(d) for d in items]
        pages = (total + pagination.limit - 1) // pagination.limit if total > 0 else 0
        return PaginatedResponse(
            items=doc_responses,
            total=total,
            page=pagination.page,
            limit=pagination.limit,
            pages=pages,
        )

    async def get_document(
        self, doc_id_str: str, session_id_str: str, owner_id_str: str
    ) -> DocumentResponse:
        try:
            doc_id = ObjectId(doc_id_str)
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Document not found") from e

        doc = await self.repository.get_by_id(doc_id, session_id, owner_id)
        if not doc:
            raise NotFoundError("Document not found")
        return self._to_document_response(doc)

    async def delete_document(
        self, doc_id_str: str, session_id_str: str, owner_id_str: str
    ) -> None:
        try:
            doc_id = ObjectId(doc_id_str)
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Document not found") from e

        deleted = await self.repository.delete_document(doc_id, session_id, owner_id)
        if not deleted:
            raise NotFoundError("Document not found")

    async def get_chunk(
        self, chunk_id_str: str, session_id_str: str, owner_id_str: str
    ) -> ChunkDetailResponse:
        try:
            chunk_id = ObjectId(chunk_id_str)
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Chunk not found") from e

        chunk = await self.repository.get_chunk_by_id(chunk_id, session_id, owner_id)
        if not chunk:
            raise NotFoundError("Chunk not found")

        doc = await self.repository.get_by_id(chunk["document_id"], session_id, owner_id)
        doc_title = doc["title"] if doc else "Document"

        return ChunkDetailResponse(
            id=str(chunk["_id"]),
            document_id=str(chunk["document_id"]),
            document_title=doc_title,
            ordinal=chunk["ordinal"],
            text=chunk["text"],
            page_start=chunk["page_start"],
            page_end=chunk["page_end"],
            char_start=chunk["char_start"],
            char_end=chunk["char_end"],
        )

    def _to_document_response(self, doc: dict[str, Any]) -> DocumentResponse:
        return DocumentResponse(
            id=str(doc["_id"]),
            owner_id=str(doc["owner_id"]),
            session_id=str(doc["session_id"]),
            title=doc["title"],
            original_filename=doc.get("original_filename", "unknown"),
            content_type=doc.get("content_type", "application/octet-stream"),
            size_bytes=doc.get("size_bytes", 0),
            page_count=doc.get("page_count", 0),
            char_count=doc.get("char_count", 0),
            chunks_total=doc.get("chunks_total", 0),
            status=doc.get("status", "ready"),
            created_at=doc["created_at"],
        )
