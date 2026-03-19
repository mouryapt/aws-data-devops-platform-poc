output "function_arn" {
  description = "ARN of the Lambda trigger function"
  value       = aws_lambda_function.data_pipeline_trigger.arn
}

output "function_name" {
  description = "Name of the Lambda trigger function"
  value       = aws_lambda_function.data_pipeline_trigger.function_name
}

output "role_arn" {
  description = "ARN of the Lambda execution role"
  value       = aws_iam_role.lambda_exec.arn
}
