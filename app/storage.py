from __future__ import annotations

import io
import logging
import time

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image, ImageOps

log = logging.getLogger(__name__)


class PosterStore:
    """Membuat presigned URL untuk poster di bucket S3 private.

    Kredensial datang dari rantai default boto3. Di EC2 itu IAM role lewat instance profile,
    jadi tidak ada access key di kode atau konfigurasi.
    """

    def __init__(self, bucket: str, key: str, region: str, expires: int, client=None):
        self.bucket, self.key, self.expires = bucket, key, expires
        self._email_image = None  # (waktu, bytes)
        # addressing_style virtual membuat URL memakai host regional (bucket.s3.<region>.amazonaws.com).
        # Tanpa ini boto3 memakai host global, yang bisa dialihkan untuk bucket di luar us-east-1.
        self.client = client or boto3.client(
            "s3", region_name=region, config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"})
        )

    def url(self):
        """Return (url, error). Kalau gagal, halaman tetap jalan dan menampilkan pesan."""
        try:
            url = self.client.generate_presigned_url(
                "get_object", Params={"Bucket": self.bucket, "Key": self.key}, ExpiresIn=self.expires
            )
            return url, None
        except (BotoCoreError, ClientError):
            log.exception("Gagal membuat presigned URL untuk s3://%s/%s", self.bucket, self.key)
            return None, "Cek IAM role di EC2 dan nama bucket."

    def email_image(self):
        """Poster sebagai JPEG untuk email, atau None kalau gagal.

        WebP tidak tampil di banyak klien email, jadi diubah ke JPEG (maks 1200 px). Hasilnya disimpan 10 menit di memori.
        """
        if self._email_image and time.monotonic() - self._email_image[0] < 600:
            return self._email_image[1]
        try:
            body = self.client.get_object(Bucket=self.bucket, Key=self.key)["Body"].read()
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(body))).convert("RGB")
            img.thumbnail((1200, 1200))
            out = io.BytesIO()
            img.save(out, "JPEG", quality=85, optimize=True)
        except (BotoCoreError, ClientError, OSError):
            log.exception("Gagal menyiapkan poster untuk email dari s3://%s/%s", self.bucket, self.key)
            return None
        self._email_image = (time.monotonic(), out.getvalue())
        return self._email_image[1]
