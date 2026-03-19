output "endpoint" {
  description = "RDS instance endpoint"
  value       = aws_db_instance.data_platform.endpoint
}

output "db_name" {
  description = "Database name"
  value       = aws_db_instance.data_platform.db_name
}

output "security_group_id" {
  description = "Security group ID of the RDS instance"
  value       = aws_security_group.rds.id
}
