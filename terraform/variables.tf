variable "region" {
  description = "Region untuk semua resource. Harus sama dengan region sertifikat ACM dan identity SES."
  type        = string
  default     = "ap-southeast-1"
}

variable "certificate_arn" {
  description = "ARN sertifikat ACM untuk listener HTTPS. Harus di region yang sama dengan var.region."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:acm:", var.certificate_arn)) && split(":", var.certificate_arn)[3] == var.region
    error_message = "certificate_arn harus ARN ACM di region yang sama dengan var.region (ALB tidak bisa pakai sertifikat region lain)."
  }
}

variable "instance_type" {
  description = "Tipe instance x86_64. AMI Ubuntu 24.04 yang dipakai versi x86_64 (amd64)."
  type        = string
  default     = "t3.micro"
}

variable "ssh_cidr" {
  description = "CIDR yang boleh SSH ke port 22, contoh 203.0.113.7/32. Kosong (null) berarti port 22 tertutup."
  type        = string
  default     = null
}

variable "key_name" {
  description = "Nama key pair yang sudah ada, untuk SSH. Kosong berarti instance tanpa key pair."
  type        = string
  default     = null
}

variable "poster_file" {
  description = "Path file poster PNG di laptop. Kosong berarti upload sendiri ke poster/tech-talk-201.png."
  type        = string
  default     = null
}

variable "mail_domain" {
  description = "Domain yang sudah diverifikasi di Amazon SES, di region yang sama dengan var.region."
  type        = string
  default     = "awssbgbinus.web.id"
}

variable "mail_from_name" {
  description = "Bagian sebelum @ untuk alamat pengirim email konfirmasi."
  type        = string
  default     = "noreply"
}

variable "site_origins" {
  description = "Origin situs yang boleh mengunggah langsung ke bucket (CORS untuk presigned POST). DNS name ALB ditambahkan otomatis."
  type        = list(string)
  default     = ["https://www.awssbgbinus.web.id", "https://awssbgbinus.web.id"]
}
