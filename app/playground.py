from __future__ import annotations

import logging

from botocore.exceptions import BotoCoreError, ClientError
from werkzeug.utils import secure_filename

log = logging.getLogger(__name__)

# Jenis file yang boleh diunggah. ContentType diisi dari sini, bukan dari browser,
# dan unduhan selalu dipaksa attachment supaya S3 tidak dipakai menyajikan halaman.
ALLOWED = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".pdf": "application/pdf",
}


class PlaygroundError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


class Playground:
    """Tempat mencoba S3: tiap pengunjung punya prefix sendiri (playground/<id>/) di bucket.

    Semua panggilan memakai IAM role instance. Upload tidak lewat app: browser mengirim file langsung ke S3
    dengan izin (presigned POST) dari app. Tiap metode mengembalikan juga daftar panggilan S3 yang dilakukan,
    supaya halaman bisa menampilkan apa yang terjadi di belakang layar.
    """

    def __init__(self, client, bucket: str, max_files: int, max_bytes: int, url_expires: int):
        self.client, self.bucket = client, bucket
        self.max_files, self.max_bytes, self.url_expires = max_files, max_bytes, url_expires

    def prefix(self, visitor: str) -> str:
        return f"playground/{visitor}/"

    def _op(self, api: str, detail: str, ok: bool = True) -> dict:
        return {"api": api, "detail": detail, "ok": ok}

    def _presign(self, key: str, disposition: str, ext: str) -> str:
        # Content-Type dipaksa sama dengan yang disimpan. Hanya jenis di ALLOWED yang bisa ada di sini (tanpa html atau svg).
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key, "ResponseContentDisposition": disposition, "ResponseContentType": ALLOWED.get(ext, "application/octet-stream")},
            ExpiresIn=self.url_expires,
        )

    def list(self, visitor: str):
        prefix = self.prefix(visitor)
        try:
            resp = self.client.list_objects_v2(Bucket=self.bucket, Prefix=prefix, MaxKeys=self.max_files + 5)
        except (BotoCoreError, ClientError):
            log.exception("ListObjectsV2 gagal untuk %s", prefix)
            raise PlaygroundError("S3 tidak bisa dibuka. Cek IAM role di EC2.", 502)
        ops = [self._op("ListObjectsV2", f"Prefix={prefix}")]
        files = []
        for o in resp.get("Contents", []):
            name = o["Key"][len(prefix):]
            ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
            files.append({
                "name": name,
                "key": o["Key"],
                "size": o["Size"],
                "modified": o["LastModified"].isoformat(),
                "image": ALLOWED.get(ext, "").startswith("image/"),
                "url": self._presign(o["Key"], "attachment", ext),  # unduh
                "view": self._presign(o["Key"], "inline", ext),  # lihat di tab baru atau sebagai pratinjau
            })
        if files:
            ops.append(self._op("GeneratePresignedUrl", f"get_object x{len(files) * 2} (lihat dan unduh), berlaku {self.url_expires} detik"))
        return files, ops

    def upload_ticket(self, visitor: str, filename: str, size: int):
        """Izin upload satu file langsung dari browser ke S3 (presigned POST). File tidak lewat app.

        App hanya memeriksa nama, jenis, ukuran, dan jumlah file, lalu menandatangani policy yang dipaksa S3:
        key harus persis ini, Content-Type harus persis ini, ukuran 1 byte sampai batas, dan berlaku 60 detik.
        """
        name = secure_filename(filename or "")[:60]
        ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
        if not name or ext not in ALLOWED:
            raise PlaygroundError("Jenis file tidak diizinkan. Pakai png, jpg, gif, webp, txt, atau pdf.")
        if size <= 0:
            raise PlaygroundError("File kosong.")
        if size > self.max_bytes:
            raise PlaygroundError(f"File terlalu besar. Maksimal {self.max_bytes // 1000} KB.", 413)
        files, ops = self.list(visitor)
        # ponytail: batas jumlah dicek saat izin dibuat. Dua tab bersamaan bisa melewatinya sedikit, file tetap kedaluwarsa 1 hari.
        if name not in {f["name"] for f in files} and len(files) >= self.max_files:
            raise PlaygroundError(f"Maksimal {self.max_files} file. Hapus satu dulu.", 409)
        key = self.prefix(visitor) + name
        content_type = ALLOWED[ext]
        try:
            post = self.client.generate_presigned_post(
                Bucket=self.bucket,
                Key=key,
                Fields={"Content-Type": content_type},
                Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, self.max_bytes]],
                ExpiresIn=60,
            )
        except (BotoCoreError, ClientError):
            log.exception("generate_presigned_post gagal untuk %s", key)
            raise PlaygroundError("Tidak bisa membuat izin upload. Cek IAM role di EC2.", 502)
        return name, post, ops + [self._op("GeneratePresignedPost", f"Key={key}, maks {size} byte, berlaku 60 detik. Upload dikirim browser langsung ke S3.")]

    def delete(self, visitor: str, name: str):
        name = secure_filename(name or "")
        if not name:
            raise PlaygroundError("Nama file tidak valid.")
        key = self.prefix(visitor) + name
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except (BotoCoreError, ClientError):
            log.exception("DeleteObject gagal untuk %s", key)
            raise PlaygroundError("Hapus di S3 gagal. Cek izin s3:DeleteObject di IAM role.", 502)
        return [self._op("DeleteObject", f"Key={key}")]
