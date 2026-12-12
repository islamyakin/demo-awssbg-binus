locals {
  root       = "${path.module}/.."
  poster_key = "poster/tech-talk-201.png" # sama dengan default POSTER_KEY di app/config.py

  # File yang dijalankan di server: folder app/, wsgi.py, requirements.txt.
  app_files = toset(concat(
    ["wsgi.py", "requirements.txt"],
    [for f in fileset(local.root, "app/**") : f if !can(regex("__pycache__|\\.pyc$|\\.DS_Store$", f))]
  ))
  # Berubah kalau ada file app yang berubah, supaya instance diganti.
  app_hash = md5(join(",", [for f in sort(tolist(local.app_files)) : filemd5("${local.root}/${f}")]))
}

data "aws_availability_zones" "available" {
  state = "available"
}

# AMI Ubuntu 24.04 LTS terbaru (x86_64) dari Canonical.
data "aws_ami" "ubuntu" {
  owners      = ["099720109477"] # Canonical
  most_recent = true

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# ---------- VPC ----------

resource "aws_vpc" "this" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  tags                 = { Name = "pendaftaran-vpc" }
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "pendaftaran-igw" }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = "10.0.1.0/24"
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true
  tags                    = { Name = "pendaftaran-public" }
}

# ALB butuh subnet di minimal dua AZ. Instance tetap di subnet pertama.
resource "aws_subnet" "public_b" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = "10.0.2.0/24"
  availability_zone       = data.aws_availability_zones.available.names[1]
  map_public_ip_on_launch = true
  tags                    = { Name = "pendaftaran-public-b" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "pendaftaran-public-rt" }

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this.id
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "public_b" {
  subnet_id      = aws_subnet.public_b.id
  route_table_id = aws_route_table.public.id
}

# ---------- Security group ----------

resource "aws_security_group" "web" {
  name        = "web-sg"
  description = "HTTP hanya dari ALB, SSH hanya dari ssh_cidr"
  vpc_id      = aws_vpc.this.id
  tags        = { Name = "web-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  security_group_id            = aws_security_group.web.id
  description                  = "HTTP dari ALB"
  ip_protocol                  = "tcp"
  from_port                    = 80
  to_port                      = 80
  referenced_security_group_id = aws_security_group.alb.id
}

resource "aws_vpc_security_group_ingress_rule" "ssh" {
  count = var.ssh_cidr == null ? 0 : 1

  security_group_id = aws_security_group.web.id
  description       = "SSH"
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
  cidr_ipv4         = var.ssh_cidr
}

# Instance butuh keluar untuk apt, snap, pip, dan S3.
resource "aws_vpc_security_group_egress_rule" "all" {
  security_group_id = aws_security_group.web.id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_security_group" "alb" {
  name        = "alb-sg"
  description = "HTTP dan HTTPS dari internet"
  vpc_id      = aws_vpc.this.id
  tags        = { Name = "alb-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "alb_https" {
  security_group_id = aws_security_group.alb.id
  description       = "HTTPS"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_ingress_rule" "alb_http" {
  security_group_id = aws_security_group.alb.id
  description       = "HTTP, hanya untuk redirect ke HTTPS"
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_egress_rule" "alb_to_web" {
  security_group_id            = aws_security_group.alb.id
  description                  = "Ke web-sg"
  ip_protocol                  = "tcp"
  from_port                    = 80
  to_port                      = 80
  referenced_security_group_id = aws_security_group.web.id
}

# ---------- S3 (private) ----------

resource "aws_s3_bucket" "this" {
  bucket_prefix = "pendaftaran-sbg-binus-"
  force_destroy = true # demo: terraform destroy tetap jalan walau bucket berisi objek
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Browser mengunggah langsung ke bucket (presigned POST dari app), jadi bucket perlu CORS untuk origin situs.
resource "aws_s3_bucket_cors_configuration" "playground" {
  bucket = aws_s3_bucket.this.id

  cors_rule {
    allowed_methods = ["POST"]
    allowed_origins = concat(var.site_origins, ["https://${aws_lb.web.dns_name}"])
    allowed_headers = ["*"]
    max_age_seconds = 3000
  }
}

# File dari S3 playground dihapus otomatis setelah 1 hari.
resource "aws_s3_bucket_lifecycle_configuration" "playground" {
  bucket = aws_s3_bucket.this.id

  rule {
    id     = "playground-expire-1d"
    status = "Enabled"
    filter {
      prefix = "playground/"
    }
    expiration {
      days = 1
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# Kode app diunggah file per file, lalu di-sync ke instance saat boot.
resource "aws_s3_object" "app" {
  for_each = local.app_files

  bucket      = aws_s3_bucket.this.id
  key         = "deploy/${each.value}"
  source      = "${local.root}/${each.value}"
  source_hash = filemd5("${local.root}/${each.value}")
}

resource "aws_s3_object" "poster" {
  count = var.poster_file == null ? 0 : 1

  bucket       = aws_s3_bucket.this.id
  key          = local.poster_key
  source       = var.poster_file
  source_hash  = filemd5(var.poster_file)
  content_type = "image/png"
}

# ---------- IAM role untuk EC2 ----------

data "aws_iam_policy_document" "ec2_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "bucket_access" {
  statement {
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.this.arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["poster/*", "deploy/*", "playground/*"]
    }
  }
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.this.arn}/poster/*", "${aws_s3_bucket.this.arn}/deploy/*"]
  }
  # S3 playground di app: pengunjung boleh menulis, membaca, dan menghapus file di playground/ saja.
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.this.arn}/playground/*"]
  }
}

resource "aws_iam_role" "web" {
  name               = "pendaftaran-web-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}

resource "aws_iam_role_policy" "bucket_access" {
  name   = "bucket-access"
  role   = aws_iam_role.web.id
  policy = data.aws_iam_policy_document.bucket_access.json
}

resource "aws_iam_instance_profile" "web" {
  name = "pendaftaran-web-profile"
  role = aws_iam_role.web.name
}

# ---------- EC2 ----------

locals {
  user_data = templatefile("${path.module}/cloud-config.yaml.tftpl", {
    bucket    = aws_s3_bucket.this.bucket
    region    = var.region
    app_hash  = local.app_hash
    mail_from = local.mail_from
    queue_url = aws_sqs_queue.email.url
    max_tries = local.email_max_attempts
  })
}

resource "aws_instance" "web" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.web.id]
  iam_instance_profile   = aws_iam_instance_profile.web.name
  key_name               = var.key_name

  user_data                   = local.user_data
  user_data_replace_on_change = true

  metadata_options {
    http_tokens = "required" # IMDSv2
  }

  root_block_device {
    encrypted = true
  }

  tags = { Name = "pendaftaran-web" }

  # Instance baru dibuat dan didaftarkan ke ALB dulu, baru yang lama dihapus. Tanpa ini ALB kosong beberapa menit.
  lifecycle {
    create_before_destroy = true
  }

  # Arsip dan izin baca harus sudah ada sebelum User data jalan.
  depends_on = [
    aws_s3_object.app,
    aws_iam_role_policy.bucket_access,
    aws_iam_role_policy.read_smtp_params,
    aws_ssm_parameter.smtp_user,
    aws_ssm_parameter.smtp_password,
    aws_ssm_parameter.admin_token,
    aws_iam_role_policy.email_queue,
    aws_route_table_association.public,
  ]
}

# ---------- Email lewat SMTP Amazon SES ----------

data "aws_caller_identity" "current" {}

locals {
  mail_from    = "${var.mail_from_name}@${var.mail_domain}"
  ses_identity = "arn:aws:ses:${var.region}:${data.aws_caller_identity.current.account_id}:identity/${var.mail_domain}"
  # SES memasang configuration set default akun (mis. my-first-configuration-set) di tiap pengiriman,
  # dan SendRawEmail dicek juga terhadap ARN-nya.
  ses_config_sets = "arn:aws:ses:${var.region}:${data.aws_caller_identity.current.account_id}:configuration-set/*"
}

# User khusus SMTP: hanya boleh mengirim dari alamat pengirim di domain itu.
resource "aws_iam_user" "smtp" {
  name = "pendaftaran-ses-smtp"
}

data "aws_iam_policy_document" "smtp_send" {
  statement {
    actions   = ["ses:SendRawEmail"]
    resources = [local.ses_identity, local.ses_config_sets]
    condition {
      test     = "StringEquals"
      variable = "ses:FromAddress"
      values   = [local.mail_from]
    }
  }
}

resource "aws_iam_user_policy" "smtp_send" {
  name   = "send-from-domain"
  user   = aws_iam_user.smtp.name
  policy = data.aws_iam_policy_document.smtp_send.json
}

resource "aws_iam_access_key" "smtp" {
  user = aws_iam_user.smtp.name
}

# Kredensial SMTP disimpan di SSM Parameter Store (SecureString) dan dibaca instance lewat IAM role,
# jadi tidak ikut di User data.
resource "aws_ssm_parameter" "smtp_user" {
  name  = "/pendaftaran/smtp-user"
  type  = "SecureString"
  value = aws_iam_access_key.smtp.id
}

resource "aws_ssm_parameter" "smtp_password" {
  name  = "/pendaftaran/smtp-password"
  type  = "SecureString"
  value = aws_iam_access_key.smtp.ses_smtp_password_v4 # hanya valid di region provider
}

# Token untuk endpoint uji email (POST /admin/test-email). Dibuat acak, disimpan di SSM, dibaca instance saat boot.
# Ambil dengan: terraform output -raw admin_token
resource "random_password" "admin_token" {
  length  = 32
  special = false
}

resource "aws_ssm_parameter" "admin_token" {
  name  = "/pendaftaran/admin-token"
  type  = "SecureString"
  value = random_password.admin_token.result
}

# Nama resource tetap read_smtp_params walau kini juga memuat token admin. Mengganti namanya menghapus resource
# yang masih dirujuk instance lama dan membuat dependency cycle bersama create_before_destroy.
data "aws_iam_policy_document" "read_smtp_params" {
  statement {
    actions = ["ssm:GetParameter"]
    resources = [
      aws_ssm_parameter.smtp_user.arn,
      aws_ssm_parameter.smtp_password.arn,
      aws_ssm_parameter.admin_token.arn,
    ]
  }
}

resource "aws_iam_role_policy" "read_smtp_params" {
  name   = "read-smtp-params"
  role   = aws_iam_role.web.id
  policy = data.aws_iam_policy_document.read_smtp_params.json
}

# ---------- Antrean email (SQS) untuk playground email ----------

locals {
  email_max_attempts = 3 # harus sama dengan EMAIL_MAX_ATTEMPTS di app
}

# Pesan yang gagal diproses sebanyak maxReceiveCount dipindah SQS ke sini, supaya tidak berputar selamanya.
resource "aws_sqs_queue" "email_dlq" {
  name                      = "pendaftaran-email-dlq"
  message_retention_seconds = 345600 # 4 hari
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "email" {
  name                       = "pendaftaran-email"
  visibility_timeout_seconds = 30 # lebih panjang dari timeout SMTP 10 detik
  message_retention_seconds  = 86400
  receive_wait_time_seconds  = 20 # long polling
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.email_dlq.arn
    maxReceiveCount     = local.email_max_attempts
  })
}

data "aws_iam_policy_document" "email_queue" {
  statement {
    actions   = ["sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
    resources = [aws_sqs_queue.email.arn]
  }
}

resource "aws_iam_role_policy" "email_queue" {
  name   = "email-queue"
  role   = aws_iam_role.web.id
  policy = data.aws_iam_policy_document.email_queue.json
}

# ---------- Application Load Balancer (HTTPS) ----------

resource "aws_lb" "web" {
  name                       = "pendaftaran-alb"
  load_balancer_type         = "application"
  security_groups            = [aws_security_group.alb.id]
  subnets                    = [aws_subnet.public.id, aws_subnet.public_b.id]
  drop_invalid_header_fields = true

  depends_on = [aws_internet_gateway.this]
}

resource "aws_lb_target_group" "web" {
  name     = "pendaftaran-web"
  vpc_id   = aws_vpc.this.id
  port     = 80
  protocol = "HTTP"

  deregistration_delay = 30 # instance lama berhenti menerima trafik 30 detik setelah diganti

  health_check {
    path    = "/health"
    matcher = "200"
  }
}

resource "aws_lb_target_group_attachment" "web" {
  target_group_arn = aws_lb_target_group.web.arn
  target_id        = aws_instance.web.id

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.web.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.certificate_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.web.arn
  }
}

resource "aws_lb_listener" "http_redirect" {
  load_balancer_arn = aws_lb.web.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}
