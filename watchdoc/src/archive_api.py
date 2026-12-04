import hmac
import os
from typing import Optional

import requests
import yadisk
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, constr
from starlette.background import BackgroundTask

from disk import DiskService
from document_archive import ArchiveError, DocumentArchiveService


router = APIRouter()
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class DocumentRequest(BaseModel):
    email: constr(max_length=254)
    document_id: Optional[constr(regex=r"^[0-9a-f]{64}$")] = None

    class Config:
        extra = "forbid"


def require_download_token(x_watchdoc_download_token: str = Header("")):
    secret = os.environ.get("WATCHDOC_DOWNLOAD_TOKEN", "")
    if not secret:
        raise HTTPException(status_code=503, detail="downloads_unavailable")
    if not hmac.compare_digest(x_watchdoc_download_token.encode(), secret.encode()):
        raise HTTPException(status_code=403, detail="forbidden")


def document_chunks(document):
    while chunk := document.read(64 * 1024):
        yield chunk


def document_service():
    return DocumentArchiveService(DiskService(os.environ["YADISK_TOKEN"]))


def document_error(error):
    if isinstance(error, ArchiveError):
        return HTTPException(status_code=error.status, detail=error.code)
    return HTTPException(status_code=502, detail="disk_unavailable")


DISK_ERRORS = (
    ArchiveError,
    yadisk.exceptions.YaDiskError,
    requests.RequestException,
    OSError,
)


@router.post("/applicant-documents/", dependencies=[Depends(require_download_token)])
def list_documents(data: DocumentRequest):
    try:
        service = document_service()
        _, documents = service.list_documents(data.email)
        return [
            {
                "id": service.document_id(item),
                "name": item["name"],
                "size": item["size"],
            }
            for item in documents
        ]
    except DISK_ERRORS as error:
        raise document_error(error) from None


@router.post(
    "/applicant-documents/download/", dependencies=[Depends(require_download_token)]
)
def download_documents(data: DocumentRequest):
    try:
        service = document_service()
        document = (
            service.download_document(data.email, data.document_id)
            if data.document_id
            else service.create_archive(data.email)
        )
    except DISK_ERRORS as error:
        raise document_error(error) from None
    return StreamingResponse(
        document_chunks(document),
        media_type=DOCX_TYPE if data.document_id else "application/zip",
        headers={"Cache-Control": "no-store"},
        background=BackgroundTask(document.close),
    )
