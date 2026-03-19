# Lambda Trigger Module
# S3-event-driven Lambda function that orchestrates data pipeline processing

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda_exec" {
  name               = "${var.function_name}-exec-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
  tags               = var.tags
}

data "aws_iam_policy_document" "lambda_permissions" {
  statement {
    sid    = "S3DataLakeAccess"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:ListBucket"
    ]
    resources = [
      var.s3_bucket_arn,
      "${var.s3_bucket_arn}/*"
    ]
  }

  statement {
    sid    = "GlueStartJobRun"
    effect = "Allow"
    actions = [
      "glue:StartJobRun",
      "glue:GetJobRun",
      "glue:GetJob"
    ]
    resources = ["*"]
  }

  statement {
    sid    = "CloudWatchLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents"
    ]
    resources = ["arn:aws:logs:*:*:*"]
  }
}

resource "aws_iam_role_policy" "lambda_permissions" {
  name   = "${var.function_name}-policy"
  role   = aws_iam_role.lambda_exec.id
  policy = data.aws_iam_policy_document.lambda_permissions.json
}

data "archive_file" "lambda_zip" {
  type        = "zip"
  output_path = "${path.module}/lambda_function.zip"
  source {
    content  = <<-EOF
      import json
      import boto3
      import os

      def handler(event, context):
          """S3 event-driven data pipeline trigger."""
          glue = boto3.client('glue')
          for record in event.get('Records', []):
              bucket = record['s3']['bucket']['name']
              key = record['s3']['object']['key']
              if key.startswith('raw/'):
                  response = glue.start_job_run(
                      JobName=os.environ['GLUE_JOB_NAME'],
                      Arguments={
                          '--source_bucket': bucket,
                          '--source_key': key,
                          '--target_bucket': bucket,
                          '--target_prefix': 'processed/'
                      }
                  )
                  print(f"Started Glue job run: {response['JobRunId']} for {key}")
          return {'statusCode': 200, 'body': json.dumps('Pipeline triggered')}
    EOF
    filename = "lambda_function.py"
  }
}

resource "aws_lambda_function" "data_pipeline_trigger" {
  function_name    = var.function_name
  role             = aws_iam_role.lambda_exec.arn
  handler          = "lambda_function.handler"
  runtime          = "python3.11"
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  timeout          = 300
  memory_size      = 256

  environment {
    variables = {
      GLUE_JOB_NAME = var.glue_job_name
      ENVIRONMENT   = var.environment
    }
  }

  tags = var.tags
}

resource "aws_lambda_permission" "s3_trigger" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.data_pipeline_trigger.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = var.s3_bucket_arn
}

resource "aws_s3_bucket_notification" "data_lake_trigger" {
  bucket = var.s3_bucket_id

  lambda_function {
    lambda_function_arn = aws_lambda_function.data_pipeline_trigger.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "raw/"
  }

  depends_on = [aws_lambda_permission.s3_trigger]
}
