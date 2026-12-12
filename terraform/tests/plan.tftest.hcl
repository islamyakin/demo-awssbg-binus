# Jalan tanpa akun AWS: terraform test

mock_provider "random" {}

mock_provider "aws" {
  mock_resource "aws_lb" {
    defaults = { arn = "arn:aws:elasticloadbalancing:ap-southeast-1:123456789012:loadbalancer/app/pendaftaran-alb/50dc6c495c0c9188" }
  }
  mock_resource "aws_lb_target_group" {
    defaults = { arn = "arn:aws:elasticloadbalancing:ap-southeast-1:123456789012:targetgroup/pendaftaran-web/73e2d6bc24d8a067" }
  }
  mock_resource "aws_sqs_queue" {
    defaults = {
      arn = "arn:aws:sqs:ap-southeast-1:123456789012:pendaftaran-email"
      url = "https://sqs.ap-southeast-1.amazonaws.com/123456789012/pendaftaran-email"
    }
  }
  mock_data "aws_availability_zones" {
    defaults = { names = ["ap-southeast-1a", "ap-southeast-1b"] }
  }
  mock_data "aws_ami" {
    defaults = { id = "ami-0123456789abcdef0" }
  }
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}" }
  }
}

variables {
  certificate_arn = "arn:aws:acm:ap-southeast-1:123456789012:certificate/00000000-0000-0000-0000-000000000000"
}

run "default_tanpa_ssh_dan_poster" {
  command = plan

  assert {
    condition     = length(aws_vpc_security_group_ingress_rule.ssh) == 0
    error_message = "port 22 harus tertutup kalau ssh_cidr kosong"
  }
  assert {
    condition     = length(aws_s3_object.poster) == 0
    error_message = "poster tidak boleh dibuat kalau poster_file kosong"
  }
  assert {
    condition     = aws_vpc_security_group_ingress_rule.http.cidr_ipv4 == null && aws_vpc_security_group_ingress_rule.http.from_port == 80
    error_message = "web-sg port 80 hanya boleh dari alb-sg, bukan dari CIDR"
  }
  assert {
    condition     = aws_vpc_security_group_ingress_rule.alb_https.cidr_ipv4 == "0.0.0.0/0" && aws_vpc_security_group_ingress_rule.alb_https.from_port == 443
    error_message = "ALB harus menerima HTTPS dari internet"
  }
  assert {
    condition     = aws_lb_listener.https.certificate_arn == var.certificate_arn && aws_lb_listener.https.protocol == "HTTPS"
    error_message = "listener 443 harus pakai sertifikat ACM"
  }
  assert {
    condition     = aws_lb_listener.http_redirect.default_action[0].redirect[0].protocol == "HTTPS" && aws_lb_listener.http_redirect.default_action[0].redirect[0].status_code == "HTTP_301"
    error_message = "port 80 harus redirect ke HTTPS"
  }
  assert {
    condition     = aws_lb_target_group.web.health_check[0].path == "/health"
    error_message = "health check harus ke /health"
  }
  assert {
    condition     = aws_instance.web.metadata_options[0].http_tokens == "required"
    error_message = "instance harus pakai IMDSv2"
  }
  assert {
    condition     = aws_s3_bucket_public_access_block.this.block_public_policy && aws_s3_bucket_public_access_block.this.restrict_public_buckets
    error_message = "bucket harus private"
  }
}

run "ssh_hanya_dari_cidr_yang_diberi" {
  command = plan
  variables {
    ssh_cidr = "203.0.113.7/32"
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.ssh[0].cidr_ipv4 == "203.0.113.7/32" && aws_vpc_security_group_ingress_rule.ssh[0].from_port == 22
    error_message = "SSH harus dibatasi ke ssh_cidr"
  }
}

run "cloud_config_valid_dan_kode_app_ikut_diunggah" {
  command = apply

  assert {
    condition     = can(yamldecode(aws_instance.web.user_data)) && length(yamldecode(aws_instance.web.user_data).runcmd) > 0
    error_message = "User data harus cloud-config YAML yang valid"
  }
  assert {
    condition     = contains(keys(aws_s3_object.app), "wsgi.py") && contains(keys(aws_s3_object.app), "app/routes.py") && contains(keys(aws_s3_object.app), "app/static/dist/app.js") && contains(keys(aws_s3_object.app), "app/static/dist/app.css") && contains(keys(aws_s3_object.app), "app/templates/page.html")
    error_message = "wsgi.py dan isi app/ harus diunggah"
  }
  assert {
    condition     = alltrue([for k in keys(aws_s3_object.app) : !strcontains(k, "__pycache__") && !strcontains(k, ".pyc")])
    error_message = "cache Python tidak boleh ikut"
  }
  assert {
    condition     = !contains(keys(aws_s3_object.app), "tests/conftest.py") && !contains(keys(aws_s3_object.app), ".env")
    error_message = "tes dan .env tidak boleh diunggah"
  }
  assert {
    condition     = yamldecode(aws_instance.web.user_data).write_files[0].content != "" && strcontains(yamldecode(aws_instance.web.user_data).write_files[0].content, "SMTP_HOST=email-smtp.ap-southeast-1.amazonaws.com") && strcontains(yamldecode(aws_instance.web.user_data).write_files[0].content, "MAIL_FROM=noreply@awssbgbinus.web.id")
    error_message = "env app harus berisi SMTP_HOST dan MAIL_FROM"
  }
  assert {
    condition     = length(aws_lb.web.subnets) == 2 && strcontains(yamldecode(aws_instance.web.user_data).write_files[0].content, "BEHIND_HTTPS_PROXY=1")
    error_message = "ALB harus di dua subnet dan app harus tahu ia di belakang proxy HTTPS"
  }
  assert {
    condition     = strcontains(yamldecode(aws_instance.web.user_data).apt.conf, "Acquire::Retries") && strcontains(join("\n", yamldecode(aws_instance.web.user_data).runcmd), "apt-get install -y python3-pip python3-venv")
    error_message = "paket Python harus dipasang dengan retry, mirror Ubuntu kadang membalas 503 saat boot"
  }
  assert {
    condition     = contains(yamldecode(aws_instance.web.user_data).users, "default") && !strcontains(aws_instance.web.user_data, "ec2-user")
    error_message = "user default (ubuntu) harus tetap dibuat supaya SSH bisa dipakai"
  }
  assert {
    condition     = !strcontains(aws_instance.web.user_data, aws_iam_access_key.smtp.ses_smtp_password_v4)
    error_message = "password SMTP tidak boleh ada di User data"
  }
  assert {
    condition     = length([for r in one(data.aws_iam_policy_document.smtp_send.statement).resources : r if strcontains(r, ":configuration-set/")]) == 1
    error_message = "policy SMTP harus mengizinkan configuration set, kalau tidak SES menolak dengan 554 Access denied"
  }
  assert {
    condition = alltrue([
      for st in data.aws_iam_policy_document.bucket_access.statement :
      alltrue([for r in st.resources : endswith(r, "/playground/*")]) if contains(st.actions, "s3:PutObject") || contains(st.actions, "s3:DeleteObject")
    ])
    error_message = "role EC2 hanya boleh menulis dan menghapus di playground/"
  }
  assert {
    condition     = one(aws_s3_bucket_lifecycle_configuration.playground.rule).expiration[0].days == 1 && one(one(aws_s3_bucket_lifecycle_configuration.playground.rule).filter).prefix == "playground/"
    error_message = "file playground harus kedaluwarsa dalam 1 hari"
  }
  assert {
    condition = (
      one(aws_s3_bucket_cors_configuration.playground.cors_rule).allowed_methods == toset(["POST"]) &&
      contains(one(aws_s3_bucket_cors_configuration.playground.cors_rule).allowed_origins, "https://www.awssbgbinus.web.id") &&
      !contains(one(aws_s3_bucket_cors_configuration.playground.cors_rule).allowed_origins, "*")
    )
    error_message = "CORS bucket hanya untuk POST dari origin situs, bukan wildcard"
  }
  assert {
    condition     = !strcontains(aws_instance.web.user_data, random_password.admin_token.result) && aws_ssm_parameter.admin_token.type == "SecureString"
    error_message = "token admin tidak boleh ada di User data dan harus SecureString"
  }
  assert {
    condition     = strcontains(join("\n", yamldecode(aws_instance.web.user_data).runcmd), "/pendaftaran/admin-token") && length(one(data.aws_iam_policy_document.read_smtp_params.statement).resources) == 3
    error_message = "instance harus membaca token admin dari SSM, dan hanya tiga parameter itu"
  }
  assert {
    condition     = jsondecode(aws_sqs_queue.email.redrive_policy).maxReceiveCount == 3 && aws_sqs_queue.email.sqs_managed_sse_enabled && aws_sqs_queue.email_dlq.sqs_managed_sse_enabled
    error_message = "antrean harus punya DLQ setelah 3 percobaan dan terenkripsi"
  }
  assert {
    condition = (
      toset(one(data.aws_iam_policy_document.email_queue.statement).actions) == toset(["sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]) &&
      one(data.aws_iam_policy_document.email_queue.statement).resources == toset([aws_sqs_queue.email.arn])
    )
    error_message = "role EC2 hanya boleh empat aksi SQS dan hanya di antrean email"
  }
  assert {
    condition = (
      strcontains(yamldecode(aws_instance.web.user_data).write_files[0].content, "EMAIL_QUEUE_URL=https://sqs.") &&
      length([for f in yamldecode(aws_instance.web.user_data).write_files : f if f.path == "/etc/systemd/system/pendaftaran-worker.service"]) == 1 &&
      strcontains(join("\n", yamldecode(aws_instance.web.user_data).runcmd), "enable --now pendaftaran pendaftaran-worker")
    )
    error_message = "worker email harus punya service systemd dan ikut dinyalakan"
  }
  assert {
    condition     = aws_ssm_parameter.smtp_password.type == "SecureString" && aws_ssm_parameter.smtp_user.type == "SecureString"
    error_message = "kredensial SMTP harus SecureString"
  }
}

run "sertifikat_region_lain_ditolak" {
  command = plan
  variables {
    certificate_arn = "arn:aws:acm:ap-southeast-3:123456789012:certificate/00000000-0000-0000-0000-000000000000"
  }
  expect_failures = [var.certificate_arn]
}
