import io
import json
from unittest.mock import patch, MagicMock

import pytest
from django.test import override_settings

from auth.models import Permission
from ams.document_downloads import watchdoc_request, DocumentDownloadError


pytestmark = pytest.mark.django_db
DOCUMENT = {"id": "a" * 64, "name": "Анкета.docx", "size": 8}


@pytest.fixture
def office(test_user, applicant):
    test_user.campuses = ["MO"]
    test_user.save()
    for viewset in ("applicants", "applicant_documents"):
        test_user.permissions.add(
            Permission.objects.create(
                viewset=viewset, method="get", scope=Permission.Scope.ALL
            )
        )
    applicant.contact_info.corporate_email = applicant.user.email
    applicant.contact_info.save()
    return test_user


@pytest.mark.parametrize(
    "endpoint", ["documents/", "documents/archive/", f"documents/{'a' * 64}/"]
)
@pytest.mark.parametrize(
    "access",
    [
        "allowed",
        "other_campus",
        "self",
        "missing_read",
        "missing_download",
        "self_download",
        "anonymous",
    ],
)
def test_document_authorization(test_client, office, applicant, endpoint, access):
    if access == "other_campus":
        office.campuses = ["PE"]
        office.save()
    elif access == "self_download":
        office.permissions.filter(viewset="applicant_documents").delete()
        office.permissions.add(
            Permission.objects.create(
                viewset="applicant_documents", method="get", scope=Permission.Scope.SELF
            )
        )
    elif access == "self":
        office.permissions.filter(viewset="applicants").delete()
        office.permissions.add(
            Permission.objects.create(
                viewset="applicants", method="get", scope=Permission.Scope.SELF
            )
        )
        applicant.user = office
        applicant.contact_info.corporate_email = office.email
        applicant.contact_info.save()
        applicant.save()
    elif access.startswith("missing"):
        office.permissions.filter(
            viewset="applicants" if access == "missing_read" else "applicant_documents"
        ).delete()
    elif access == "anonymous":
        from django.test import Client

        test_client = Client()

    def source(*args, **kwargs):
        return io.BytesIO(
            b"document" if kwargs.get("download") else json.dumps([DOCUMENT]).encode()
        )

    with patch("ams.views.applicants.watchdoc_request", side_effect=source) as upstream:
        response = test_client.get(f"/api/ams/applicants/{applicant.pk}/{endpoint}")
        if access == "allowed":
            assert response.status_code == 200
            assert response["Cache-Control"] == "no-store"
            if response.streaming:
                assert b"".join(response.streaming_content) == b"document"
        else:
            assert response.status_code == (
                404
                if access == "other_campus"
                else 401
                if access == "anonymous"
                else 403
            )
            upstream.assert_not_called()


def test_legacy_identity_mismatch_is_not_guessed(test_client, office, applicant):
    applicant.contact_info.corporate_email = "different@edu.hse.ru"
    applicant.contact_info.save()
    with patch("ams.views.applicants.watchdoc_request") as upstream:
        response = test_client.get(f"/api/ams/applicants/{applicant.pk}/documents/")
    assert response.status_code == 409
    upstream.assert_not_called()


def test_pdf_preview_uses_private_temporary_directory(test_client, office, applicant):
    def source(*args, **kwargs):
        return io.BytesIO(
            b"original-docx"
            if kwargs.get("download")
            else json.dumps([DOCUMENT]).encode()
        )

    def convert(source_path, original_name, media_root, file_id):
        assert source_path.read_bytes() == b"original-docx"
        output = media_root / "preview.pdf"
        output.write_bytes(b"%PDF-test-preview")
        return output

    with patch("ams.views.applicants.watchdoc_request", side_effect=source), patch(
        "ams.views.applicants.get_or_create_pdf_preview", side_effect=convert
    ):
        response = test_client.get(
            f"/api/ams/applicants/{applicant.pk}/documents/{DOCUMENT['id']}/?preview=1"
        )
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert b"".join(response.streaming_content) == b"%PDF-test-preview"


def test_service_error_body_and_credentials_are_not_forwarded():
    upstream = MagicMock()
    upstream.__enter__.return_value = upstream
    upstream.status_code = 403
    upstream.text = "private path and service token"
    with override_settings(WATCHDOC_DOWNLOAD_TOKEN="local-test-secret"), patch(
        "ams.document_downloads.requests.post", return_value=upstream
    ):
        with pytest.raises(DocumentDownloadError) as error:
            watchdoc_request("test@edu.hse.ru", download=True)
    assert error.value.status_code == 502
    assert str(error.value.detail) == "documents_unavailable"
