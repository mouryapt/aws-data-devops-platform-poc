variable "function_name" {
  description = "Name of the Lambda function"
  type        = string
}

variable "s3_bucket_arn" {
  description = "ARN of the S3 data lake bucket"
  type        = string
}

variable "s3_bucket_id" {
  description = "ID of the S3 data lake bucket"
  type        = string
}

variable "glue_job_name" {
  description = "Name of the Glue ETL job to trigger"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "tags" {
  description = "Resource tags"
  type        = map(string)
  default     = {}
}
