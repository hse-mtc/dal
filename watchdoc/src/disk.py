import yadisk


class DiskService:
    """Yandex Disk API wrapper.

    Usage:
        ds = DiskService(token=yadisk_token)
    """

    def __init__(self, token) -> None:
        self._service = yadisk.YaDisk(token=token)

    def obtain_folder(self, path, **kwargs):
        if not self._service.exists(path):
            self._service.mkdir(path, **kwargs)
        return path

    def upload_docx(self, local_path, remote_path, **kwargs):
        with open(local_path, "rb") as f:
            return self._service.upload(f, remote_path, **kwargs)

    def delete_file(self, path, **kwargs):
        self._service.remove(path, **kwargs)

    def read_share_folder_with_anyone(self, remote_path):
        self._service.publish(remote_path)
        public_key = self._service.get_meta(remote_path)["public_key"]
        public_resource = self._service.get_public_meta(public_key)
        return public_resource["public_url"]

    def list_directory(self, path, max_items):
        from document_archive import ArchiveError
        from yadisk.exceptions import PathNotFoundError

        try:
            meta = self._service.get_meta(
                path, limit=0, fields=["_embedded.total"], timeout=(5, 15), n_retries=0
            )
        except PathNotFoundError:
            return
        if meta["embedded"]["total"] > max_items:
            raise ArchiveError("directory_too_large", 413)
        for index, item in enumerate(
            self._service.listdir(path, limit=1000, timeout=(5, 15), n_retries=0)
        ):
            if index >= max_items:
                raise ArchiveError("directory_too_large", 413)
            yield item

    def download_file(self, path, target):
        self._service.download(path, target, timeout=(5, 30), n_retries=0)
