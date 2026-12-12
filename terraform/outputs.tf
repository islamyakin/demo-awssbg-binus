output "alb_dns_name" {
  description = "Arahkan hostname di sertifikat ke sini (CNAME atau alias di Route 53), lalu buka https://<hostname>."
  value       = aws_lb.web.dns_name
}

output "bucket" {
  value = aws_s3_bucket.this.bucket
}

output "upload_poster" {
  description = "Perintah untuk upload poster kalau poster_file tidak diisi."
  value       = "aws s3 cp poster.png s3://${aws_s3_bucket.this.bucket}/${local.poster_key} --content-type image/png"
}

output "admin_token" {
  description = "Token untuk POST /admin/test-email. Ambil dengan: terraform output -raw admin_token"
  value       = random_password.admin_token.result
  sensitive   = true
}

output "email_queue_url" {
  description = "Antrean SQS untuk playground email."
  value       = aws_sqs_queue.email.url
}
