from tempfile import TemporaryFile

import requests
from django.conf import settings
from rest_framework.exceptions import APIException


MAX_RESPONSE_BYTES = 65 * 1024 * 1024
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ERRORS = {
    404: "documents_not_found",
    409: "documents_unresolved",
    413: "documents_too_large",
}


class DocumentDownloadError(APIException):
    status_code = 502
    default_detail = "documents_unavailable"


def watchdoc_request(email, document_id=None, download=False):
    secret = settings.WATCHDOC_DOWNLOAD_TOKEN
    if not secret:
        error = DocumentDownloadError("downloads_unavailable")
        error.status_code = 503
        raise error
    data = {"email": email}
    if document_id:
        data["document_id"] = document_id
    endpoint = "applicant-documents/download" if download else "applicant-documents"
    url = f"http://{settings.WATCHDOC_HOST}:{settings.WATCHDOC_PORT}/{endpoint}/"
    try:
        with requests.post(
            url,
            json=data,
            headers={"X-Watchdoc-Download-Token": secret},
            timeout=(5, 120),
            stream=True,
            allow_redirects=False,
        ) as response:
            if response.status_code != 200:
                error = DocumentDownloadError(
                    ERRORS.get(response.status_code, "documents_unavailable")
                )
                error.status_code = (
                    response.status_code if response.status_code in ERRORS else 502
                )
                raise error
            content_type = DOCX_TYPE if document_id else "application/zip"
            if (
                download
                and response.headers.get("Content-Type", "").split(";")[0]
                != content_type
            ):
                raise DocumentDownloadError()
            output = TemporaryFile()
            try:
                size = 0
                limit = MAX_RESPONSE_BYTES if download else 64 * 1024
                for chunk in response.iter_content(64 * 1024):
                    size += len(chunk)
                    if size > limit:
                        raise DocumentDownloadError()
                    output.write(chunk)
                output.seek(0)
                return output
            except Exception:
                output.close()
                raise
    except requests.RequestException:
        raise DocumentDownloadError() from None
