import re
import hashlib
from tempfile import TemporaryFile
from zipfile import ZipFile, ZIP_STORED

from campuses import Campus


MAX_FOLDER_ITEMS = 10000
MAX_DOCUMENTS = 32
MAX_DOCUMENT_BYTES = 64 * 1024 * 1024
ROOT = "watchdoc/Абитуриенты/Кампусы"


class ArchiveError(Exception):
    def __init__(self, code, status):
        self.code = code
        self.status = status


def validate_email(email):
    if len(email) > 254 or not re.fullmatch(
        r"[A-Za-z0-9.!#$%&'*+=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
        email,
    ):
        raise ArchiveError("invalid_identity", 409)
    return email


class LimitedWriter:
    def __init__(self, target, remaining):
        self.target = target
        self.remaining = remaining

    def tell(self):
        return self.target.tell()

    def seek(self, offset, whence=0):
        return self.target.seek(offset, whence)

    def write(self, data):
        if len(data) > self.remaining:
            raise ArchiveError("documents_too_large", 413)
        self.remaining -= len(data)
        return self.target.write(data)


class DocumentArchiveService:
    def __init__(self, disk):
        self.disk = disk

    def find_folder(self, email):
        validate_email(email)
        matches = []
        for campus in Campus.labels():
            root = f"{ROOT}/{campus}"
            for item in self.disk.list_directory(root, MAX_FOLDER_ITEMS):
                name = item["name"]
                if item["type"] == "dir" and name.endswith(f" {email}"):
                    self.validate_name(name)
                    matches.append(f"{root}/{name}")
                    if len(matches) > 1:
                        raise ArchiveError("ambiguous_documents", 409)
        if not matches:
            raise ArchiveError("documents_not_found", 404)
        return matches[0]

    @staticmethod
    def validate_name(name):
        if name in ("", ".", "..") or any(
            char in name for char in ("/", "\\", "\x00", "\r", "\n")
        ):
            raise ArchiveError("invalid_document_name", 409)

    def list_documents(self, email):
        folder = self.find_folder(email)
        documents = []
        for item in self.disk.list_directory(folder, MAX_FOLDER_ITEMS):
            if item["type"] != "file" or not item["name"].lower().endswith(".docx"):
                continue
            self.validate_name(item["name"])
            documents.append(item)
            if len(documents) > MAX_DOCUMENTS:
                raise ArchiveError("documents_too_large", 413)
        if not documents:
            raise ArchiveError("documents_not_found", 404)
        if sum(item["size"] for item in documents) > MAX_DOCUMENT_BYTES:
            raise ArchiveError("documents_too_large", 413)
        return folder, documents

    @staticmethod
    def document_id(item):
        identity = f"{item['resource_id']}:{item['md5']}"
        return hashlib.sha256(identity.encode()).hexdigest()

    def download_document(self, email, document_id):
        folder, documents = self.list_documents(email)
        for item in documents:
            if self.document_id(item) == document_id:
                document = TemporaryFile()
                try:
                    self.disk.download_file(
                        f"{folder}/{item['name']}",
                        LimitedWriter(document, MAX_DOCUMENT_BYTES),
                    )
                    document.seek(0)
                    return document
                except Exception:
                    document.close()
                    raise
        raise ArchiveError("documents_changed", 409)

    def create_archive(self, email):
        folder, documents = self.list_documents(email)
        archive = TemporaryFile()
        remaining = MAX_DOCUMENT_BYTES
        try:
            with ZipFile(archive, "w", compression=ZIP_STORED) as output:
                for item in sorted(documents, key=lambda doc: doc["name"]):
                    with TemporaryFile() as document:
                        writer = LimitedWriter(document, remaining)
                        self.disk.download_file(f"{folder}/{item['name']}", writer)
                        remaining = writer.remaining
                        document.seek(0)
                        with output.open(item["name"], "w") as entry:
                            while chunk := document.read(64 * 1024):
                                entry.write(chunk)
            archive.seek(0)
            return archive
        except Exception:
            archive.close()
            raise
