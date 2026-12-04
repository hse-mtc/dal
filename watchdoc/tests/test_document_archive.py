import io
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from document_archive import ArchiveError, DocumentArchiveService, ROOT


EMAIL = "sample@edu.hse.ru"
FOLDER = f"{ROOT}/Москва/Прежняя Фамилия {EMAIL}"


def doc(name, content):
    return {
        "type": "file",
        "name": name,
        "size": len(content),
        "resource_id": name,
        "md5": "digest",
    }


class Disk:
    def __init__(self):
        self.directories = {
            f"{ROOT}/Москва": [{"type": "dir", "name": FOLDER.rsplit("/", 1)[1]}],
            FOLDER: [
                doc("Анкета.docx", b"old-document"),
                doc("Заявление.docx", b"application"),
            ],
        }
        self.downloads = []

    def list_directory(self, path, max_items):
        return self.directories.get(path, [])

    def download_file(self, path, target):
        self.downloads.append(path)
        target.write(
            b"old-document" if path.endswith("Анкета.docx") else b"application"
        )


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.disk = Disk()
        self.service = DocumentArchiveService(self.disk)

    def test_legacy_folder_individual_and_archive_preserve_existing_bytes(self):
        _, items = self.service.list_documents(EMAIL)
        with self.service.download_document(
            EMAIL, self.service.document_id(items[0])
        ) as data:
            self.assertEqual(data.read(), b"old-document")
        with self.service.create_archive(EMAIL) as data, ZipFile(data) as archive:
            self.assertEqual(set(archive.namelist()), {"Анкета.docx", "Заявление.docx"})
            self.assertEqual(archive.read("Анкета.docx"), b"old-document")
        self.assertTrue(
            all(path.startswith(FOLDER + "/") for path in self.disk.downloads)
        )

    def test_exact_email_suffix_does_not_match_another_person(self):
        for email in (
            "ample@edu.hse.ru",
            "sample@edu.hse.ru.evil",
            "../sample@edu.hse.ru",
        ):
            with self.subTest(email=email), self.assertRaises(ArchiveError):
                self.service.create_archive(email)
        self.assertEqual(self.disk.downloads, [])

    def test_multiple_campuses_or_renamed_copies_are_ambiguous(self):
        self.disk.directories[f"{ROOT}/Пермь"] = [
            {"type": "dir", "name": f"Новая Фамилия {EMAIL}"}
        ]
        with self.assertRaises(ArchiveError) as error:
            self.service.create_archive(EMAIL)
        self.assertEqual(error.exception.code, "ambiguous_documents")
        self.assertEqual(self.disk.downloads, [])

    def test_empty_folder_and_removed_selection_fail_without_download(self):
        self.disk.directories[FOLDER] = [{"type": "file", "name": "photo", "size": 1}]
        with self.assertRaises(ArchiveError) as error:
            self.service.create_archive(EMAIL)
        self.assertEqual(error.exception.status, 404)
        self.disk.directories[FOLDER] = [doc("Другой.docx", b"changed")]
        with self.assertRaises(ArchiveError) as error:
            self.service.download_document(EMAIL, "0" * 64)
        self.assertEqual(error.exception.status, 409)
        self.assertEqual(self.disk.downloads, [])

    def test_untrusted_disk_paths_never_escape_folder(self):
        self.disk.directories[FOLDER] = [doc("../Чужой.docx", b"secret")]
        with self.assertRaises(ArchiveError):
            self.service.create_archive(EMAIL)
        self.assertEqual(self.disk.downloads, [])

    def test_limit_is_enforced_on_actual_bytes_when_metadata_understates_size(self):
        self.disk.directories[FOLDER] = [doc("Анкета.docx", b"x")]
        with patch("document_archive.MAX_DOCUMENT_BYTES", 4), self.assertRaises(
            ArchiveError
        ) as error:
            self.service.create_archive(EMAIL)
        self.assertEqual(error.exception.status, 413)

    def test_sdk_adapter_limits_and_download_compatibility(self):
        import yadisk
        from disk import DiskService
        from document_archive import LimitedWriter

        service = DiskService("synthetic-test-token")
        metadata = yadisk.objects.ResourceObject(
            {"_embedded": {"total": 10001, "items": [], "limit": 0, "offset": 0}}
        )
        with patch.object(
            service._service, "get_meta", return_value=metadata
        ), self.assertRaises(ArchiveError):
            list(service.list_directory("synthetic", 10000))
        response = type(
            "Response",
            (),
            {
                "iter_content": lambda self, chunk_size: iter([b"real-sdk-bytes"]),
                "close": lambda self: None,
                "status_code": 200,
            },
        )()
        with patch(
            "yadisk.functions.resources.get_download_link",
            return_value="https://synthetic.invalid/file",
        ), patch("requests.Session.get", return_value=response):
            target = io.BytesIO()
            service.download_file("synthetic.docx", LimitedWriter(target, 100))
            self.assertEqual(target.getvalue(), b"real-sdk-bytes")


if __name__ == "__main__":
    unittest.main()


class ApiTests(unittest.TestCase):
    def test_api_fails_closed_and_rejects_paths(self):
        import os
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from archive_api import router

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        with patch.dict(os.environ, {"WATCHDOC_DOWNLOAD_TOKEN": ""}):
            self.assertEqual(
                client.post("/applicant-documents/", json={"email": EMAIL}).status_code,
                503,
            )
        with patch.dict(os.environ, {"WATCHDOC_DOWNLOAD_TOKEN": "test-secret"}), patch(
            "archive_api.document_service"
        ) as service:
            self.assertEqual(
                client.post("/applicant-documents/", json={"email": EMAIL}).status_code,
                403,
            )
            result = client.post(
                "/applicant-documents/download/",
                headers={"X-Watchdoc-Download-Token": "test-secret"},
                json={"email": EMAIL, "path": "disk:/secret"},
            )
            self.assertEqual(result.status_code, 422)
            service.assert_not_called()
