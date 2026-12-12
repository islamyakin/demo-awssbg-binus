# aws-event-registration

Aplikasi pendaftaran event untuk demo AWS Tech Talk: AWS Core Services 201 (AWS Student Builder Group BINUS University). Ini aplikasi yang dibahas di slide use case, dan memakai resource dari demo Amazon VPC, Amazon S3, dan AWS IAM.

## Cara kerjanya

1. Web server jalan di EC2 di public subnet `pendaftaran-vpc`.
2. Poster dibaca dari bucket S3 private. App membuat presigned URL yang berlaku 10 menit, jadi bucket tidak dibuka ke publik.
3. Izin baca bucket datang dari IAM role di EC2 (instance profile). Tidak ada access key di kode atau konfigurasi.
4. Pendaftar disimpan lewat SQLAlchemy. Default SQLite, atau MySQL di RDS (private subnet) lewat `DATABASE_URL`.

## Struktur

```
app/
  __init__.py   app factory, security header, error handler
  config.py     konfigurasi dari environment
  models.py     tabel registrants dan rate_hits
  routes.py     halaman utama, form daftar, /health
  ratelimit.py  batas percobaan daftar per fingerprint dan per IP
  mail.py       email konfirmasi (HTML, poster tertanam) dan link pembatalan lewat SMTP (Amazon SES)
  playground.py S3 playground: upload, list, hapus file per pengunjung
  emailqueue.py playground email: pembungkus SQS dan worker (flask worker)
  storage.py    presigned URL poster dari S3
  cli.py        flask export-registrants (CSV untuk panitia)
  templates/    page.html, kerangka tunggal yang memuat bundle React
  static/       dist/ (hasil build frontend, ikut di-commit), img/aws/ (ikon AWS resmi), favicon.svg
frontend/       sumber UI: React + Kumo (@cloudflare/kumo) + Tailwind, build dengan Vite
terraform/      VPC, ALB HTTPS, S3, IAM role, dan EC2 dalam sekali apply (tanpa script)
tests/          pytest, tanpa AWS asli
wsgi.py         entry point gunicorn
```

## Konfigurasi

Semua lewat environment variable. Contoh ada di `.env.example`.

| Variable | Default | Keterangan |
| --- | --- | --- |
| `APP_ENV` | `development` | Di `production`, `SECRET_KEY` wajib diisi |
| `SECRET_KEY` | | Untuk session dan CSRF |
| `BUCKET` | `pendaftaran-sbg-binus` | Nama bucket poster |
| `AWS_REGION` | `ap-southeast-1` | Region bucket (Singapore) |
| `POSTER_KEY` | `poster/tech-talk-201.png` | Key poster di bucket |
| `POSTER_URL_EXPIRES` | `600` | Masa berlaku presigned URL, detik |
| `SMTP_HOST` | kosong | Host SMTP, contoh `email-smtp.ap-southeast-1.amazonaws.com`. Kosong berarti email tidak dikirim |
| `SMTP_PORT` | `587` | STARTTLS |
| `SMTP_USER`, `SMTP_PASSWORD` | | Kredensial SMTP SES (bukan access key biasa) |
| `MAIL_FROM` | `noreply@awssbgbinus.web.id` | Alamat pengirim, harus di domain yang sudah diverifikasi di SES |
| `RATE_WINDOW_SECONDS` | `600` | Jendela waktu batas percobaan daftar |
| `RATE_LIMIT_FINGERPRINT` | `5` | Maks percobaan per fingerprint browser per jendela (0 = mati) |
| `RATE_LIMIT_CANCEL_IP`, `RATE_LIMIT_CANCEL_EMAIL` | `5`, `2` | Batas permintaan link pembatalan per IP dan per email |
| `RATE_LIMIT_PLAYGROUND` | `30` | Batas upload dan hapus playground per IP per jendela |
| `PLAYGROUND_MAX_FILES`, `PLAYGROUND_MAX_BYTES` | `5`, `1000000` | Maks file per pengunjung dan ukuran per file |
| `EVENT_WHEN`, `EVENT_WHERE` | sesuai poster | Jadwal dan tempat di email konfirmasi |
| `EMAIL_QUEUE_URL` | kosong | URL antrean SQS untuk playground email. Kosong berarti playground email mati |
| `EMAIL_MAX_ATTEMPTS` | `3` | Harus sama dengan `maxReceiveCount` di redrive SQS |
| `RATE_LIMIT_EMAILPG_IP`, `_FP`, `_TO` | `10`, `3`, `1` | Batas playground email per IP, per fingerprint, dan per penerima |
| `RATE_LIMIT_IP` | `60` | Maks percobaan per IP per jendela (0 = mati). Longgar karena satu WiFi kampus dipakai banyak orang |
| `BEHIND_HTTPS_PROXY` | kosong | `1` kalau di belakang load balancer yang mengakhiri TLS: percaya `X-Forwarded-*` dan cookie hanya lewat HTTPS |
| `DATABASE_URL` | `sqlite:///pendaftaran.db` | Untuk MySQL: `mysql+pymysql://user:pass@host:3306/pendaftaran` |

## Jalan di laptop

```bash
make install
cp .env.example .env   # lalu isi BUCKET
set -a; . ./.env; set +a
make run
```

Butuh kredensial AWS di laptop yang punya izin `s3:GetObject` ke bucket, misalnya lewat `aws configure sso`. Kalau tidak ada, halaman tetap jalan dan menampilkan "Poster belum bisa dibuka". Buka `http://127.0.0.1:5000`.

## Frontend

UI dibuat dengan React dan [Kumo](https://github.com/cloudflare/kumo) (komponen Cloudflare), di-bundle Vite ke `app/static/dist/`. Hasil build di-commit supaya deploy Terraform tidak butuh Node. Ubah UI di `frontend/src/`, lalu:

```bash
cd frontend
npm install
npm run build
```

Poster dipakai juga di email konfirmasi: app mengambilnya dari S3, mengubahnya ke JPEG (WebP tidak tampil di banyak klien email), lalu menyematkannya di email.

Server hanya mengirim data halaman (poster, jumlah pendaftar, token CSRF) sebagai JSON di `<script id="boot">`. Form mengirim lewat `fetch` ke `/daftar` dan membaca jawaban JSON.

## Batalkan pendaftaran

Di bawah form ada tombol "Batalkan pendaftaran". Pengunjung mengisi email, lalu app mengirim link bertanda tangan (berlaku 1 jam) ke email itu. Data terhapus hanya setelah link dibuka dan dikonfirmasi, jadi orang lain tidak bisa membatalkan pendaftaran orang. Jawaban permintaan selalu sama, terdaftar atau tidak, dan dibatasi per IP dan per email supaya tidak dipakai membanjiri inbox orang. Link yang sama ada di footer email konfirmasi.

## S3 playground

Bagian "Coba S3 langsung" di halaman: upload file kecil ke bucket, lihat daftar, lihat hasilnya (pratinjau gambar dan tombol lihat di tab baru), unduh lewat presigned URL, dan hapus, sambil menampilkan panggilan S3 yang terjadi.

**Upload langsung ke S3, tidak lewat app.** Alurnya dua langkah:

1. Browser meminta izin ke `POST /playground/upload-url` (nama dan ukuran file). App memeriksa jenis, ukuran, dan jumlah file, lalu memberi presigned POST yang ditandatangani dengan IAM role.
2. Browser mengirim file langsung ke `https://<bucket>.s3.<region>.amazonaws.com/`. Policy yang dipaksa S3: key harus persis `playground/<id>/<nama>`, Content-Type harus persis yang ditentukan server, ukuran 1 byte sampai batas, dan izin berlaku 60 detik.

Karena itu bucket punya CORS untuk POST dari origin situs (`site_origins` di Terraform, ditambah DNS name ALB), dan CSP `connect-src` hanya mengizinkan bucket ini. Isi file tidak pernah masuk ke instance.

1. Tiap browser punya prefix sendiri (`playground/<id acak dari cookie sesi>/`) dan hanya melihat filenya.
2. Maks 5 file, 1 MB per file, hanya png, jpg, gif, webp, txt, pdf. Content-Type ditentukan server dari ekstensi, dan unduhan dipaksa `attachment`.
3. Role hanya boleh menulis dan menghapus di `playground/*`, dan Terraform memasang lifecycle rule yang menghapus file di prefix itu setelah 1 hari.
4. Permintaan izin upload dan hapus dibatasi per IP (`RATE_LIMIT_PLAYGROUND`).

## Uji email tanpa mendaftar

`POST /admin/test-email` mengirim email uji ke satu alamat tanpa mendaftarkannya dan tanpa menyentuh database. Subjeknya diawali `[Tes]`. Butuh token admin yang dibuat acak oleh Terraform (disimpan di SSM, tidak ada di User data). Tanpa `ADMIN_TOKEN`, endpoint ini tidak ada (404). Percobaan dibatasi per IP, termasuk tebakan token yang salah.

```bash
TOKEN=$(terraform -chdir=terraform output -raw admin_token)
curl -X POST https://<hostname>/admin/test-email -H "Authorization: Bearer $TOKEN" -d email=kamu@example.com
curl -X POST https://<hostname>/admin/test-email -H "Authorization: Bearer $TOKEN" -d email=kamu@example.com -d jenis=batal
```

`jenis` bisa `konfirmasi` (default, dengan poster) atau `batal` (email link pembatalan). Kalau akun SES masih sandbox, alamat penerimanya harus sudah diverifikasi.

## Rate limit

Tiap percobaan daftar (termasuk yang gagal validasi) dihitung per fingerprint browser ([FingerprintJS](https://github.com/fingerprintjs/fingerprintjs), di-bundle di frontend) dan per IP. Kalau lewat batas, server menjawab 429 dengan `Retry-After`. Percobaan yang ditolak tidak dihitung, jadi menunggu pasti selesai.

Fingerprint dihitung di browser, jadi bisa dipalsukan. Ini batas lunak untuk menahan pengiriman berulang, bukan perlindungan penuh. Kalau fingerprint tidak ada atau tidak valid (misalnya diblokir ekstensi), hanya batas per IP yang berlaku. Di belakang ALB, IP asli dibaca dari `X-Forwarded-For` (`BEHIND_HTTPS_PROXY=1`).

## Tes

```bash
make test
```

Tes tidak menyentuh AWS. Database memakai SQLite di memory.

## Deploy dengan Terraform

Satu `terraform apply` membuat semuanya: `pendaftaran-vpc` dengan public subnet, internet gateway, `alb-sg`, `web-sg`, bucket S3 private, IAM role dengan instance profile, satu EC2 Ubuntu 24.04 LTS, dan Application Load Balancer dengan HTTPS. Kode app diunggah ke bucket oleh Terraform sendiri (satu object per file), lalu instance mengunduhnya lewat IAM role saat boot lewat cloud-config. Database tetap SQLite, RDS tidak dibuat.

Email konfirmasi dikirim lewat SMTP Amazon SES dari `noreply@awssbgbinus.web.id`. Terraform membuat IAM user khusus SMTP yang hanya boleh `ses:SendRawEmail` dari alamat itu, menyimpan kredensialnya di SSM Parameter Store (SecureString), dan instance membacanya lewat IAM role saat boot, jadi password tidak ada di User data. Domain `awssbgbinus.web.id` harus sudah terverifikasi di SES pada region yang sama dengan `region`, karena password SMTP dihitung per region. Kalau akun SES masih sandbox, email hanya bisa dikirim ke alamat yang sudah diverifikasi. Password SMTP ikut tersimpan di state Terraform.

Yang dibutuhkan: Terraform 1.9 atau lebih baru, kredensial AWS di laptop (misalnya `aws configure sso`), dan sertifikat ACM yang sudah `Issued`.

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # isi certificate_arn, lalu ssh_cidr dan poster_file kalau perlu
terraform init
terraform apply
```

Setelah apply, tunggu sekitar 2 menit sampai target di ALB `healthy`. Lalu arahkan hostname yang tertulis di sertifikat ke output `alb_dns_name` (CNAME, atau alias kalau pakai Route 53) dan buka `https://<hostname>`. Membuka DNS name ALB langsung akan memunculkan peringatan sertifikat, karena nama itu tidak ada di sertifikat.

1. Region. ALB hanya bisa memakai sertifikat ACM di region yang sama, jadi `region` harus sama dengan region sertifikat (default `ap-southeast-1`). Identity SES juga harus di region itu. Terraform menolak `certificate_arn` dari region lain.
2. Jaringan. ALB ada di dua public subnet (dua AZ). `web-sg` hanya menerima port 80 dari `alb-sg`. Port 80 di ALB hanya me-redirect ke HTTPS (301). Health check ke `/health`.
3. TLS memakai policy `ELBSecurityPolicy-TLS13-1-2-2021-06`. HSTS belum dipasang.


1. Poster. Isi `poster_file` dengan path PNG supaya ikut di-upload ke `poster/tech-talk-201.png`. Kalau dikosongkan, upload sendiri dengan perintah di output `upload_poster`. Tanpa poster, halaman tetap jalan dan menampilkan pesan.
2. SSH. Port 22 tertutup kecuali `ssh_cidr` diisi (contoh `203.0.113.7/32`), dan `key_name` perlu key pair yang sudah ada. Login sebagai user `ubuntu`.
3. Update app. Ubah kodenya lalu `terraform apply` lagi. Instance diganti (public IP berubah) karena User data hanya jalan sekali saat boot.
4. Cleanup. `terraform destroy` menghapus semuanya, termasuk isi bucket.

IAM role hanya boleh `s3:ListBucket` di bucket, dan `s3:GetObject` di `poster/*` dan `deploy/*`. Instance memakai IMDSv2 dan root volume terenkripsi. `SECRET_KEY` dibuat di instance dan disimpan di `/etc/pendaftaran.env` (hanya bisa dibaca root dan service). State Terraform disimpan lokal di `terraform/terraform.tfstate`, jangan di-commit.

Di instance:

```bash
sudo systemctl status pendaftaran
sudo journalctl -u pendaftaran -n 50
sudo tail -n 50 /var/log/cloud-init-output.log
curl localhost/health
```

Tes tanpa akun AWS (mock provider):

```bash
terraform -chdir=terraform test
```

## Yang belum ada

1. DNS. Record ke ALB belum dibuat Terraform, karena aku tidak tahu hostname dan zone-nya.
2. Migrasi database. `db.create_all()` cukup untuk satu tabel. Pakai Alembic kalau skema berubah.
3. Halaman admin dan upload poster. Policy di demo IAM cuma mengizinkan baca, dan `aws s3 rm` yang ditolak adalah bagian dari demo.
4. Mode MySQL belum dites terhadap RDS asli. Terraform dan cloud-config belum dijalankan terhadap akun AWS asli, termasuk `aws s3 sync` dari instance.

Hapus instance EC2 dan resource demo lain setelah selesai supaya tidak kena biaya (`terraform destroy`).
