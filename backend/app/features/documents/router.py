from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.auth import UserResponse, get_current_user
from app.features.documents.repository import DocumentsRepository
from app.features.documents.schemas import (
    ChunkDetailResponse,
    DocumentResponse,
    ScrapeUrlRequest,
)
from app.features.documents.service import DocumentsService
from app.features.sessions import SessionResponse, get_active_session
from app.shared.embedder import Embedder, get_embedder
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(prefix="/documents", tags=["documents"])


def get_documents_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
    embedder: Embedder = Depends(get_embedder),
) -> DocumentsService:
    repo = DocumentsRepository(db)
    return DocumentsService(repo, embedder)


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: DocumentsService = Depends(get_documents_service),
) -> DocumentResponse:
    return await service.ingest_document_stream(
        file=file,
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
    )


@router.post("/scrape", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def scrape_document_url(
    payload: ScrapeUrlRequest,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: DocumentsService = Depends(get_documents_service),
) -> DocumentResponse:
    return await service.ingest_web_url(
        payload=payload,
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
    )


@router.get("", response_model=PaginatedResponse[DocumentResponse])
async def list_documents(
    pagination: PaginationParams = Depends(),
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: DocumentsService = Depends(get_documents_service),
) -> PaginatedResponse[DocumentResponse]:
    return await service.list_documents(
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
        pagination=pagination,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: DocumentsService = Depends(get_documents_service),
) -> DocumentResponse:
    return await service.get_document(
        doc_id_str=document_id,
        session_id_str=active_session.id,
        owner_id_str=current_user.id,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: DocumentsService = Depends(get_documents_service),
) -> None:
    await service.delete_document(
        doc_id_str=document_id,
        session_id_str=active_session.id,
        owner_id_str=current_user.id,
    )


@router.get("/{document_id}/chunks/{chunk_id}", response_model=ChunkDetailResponse)
async def get_chunk_source(
    _document_id: str,
    chunk_id: str,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: DocumentsService = Depends(get_documents_service),
) -> ChunkDetailResponse:
    return await service.get_chunk(
        chunk_id_str=chunk_id,
        session_id_str=active_session.id,
        owner_id_str=current_user.id,
    )
