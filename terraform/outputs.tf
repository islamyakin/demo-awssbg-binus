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
