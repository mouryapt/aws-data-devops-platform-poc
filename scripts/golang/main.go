// aws-utils: Golang CLI utility for AWS data platform operations
// Provides S3 bucket checks, Glue job status, and data pipeline validation
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/service/glue"
	"github.com/aws/aws-sdk-go-v2/service/s3"
)

// CheckResult represents the outcome of a platform check
type CheckResult struct {
	Component string            `json:"component"`
	Status    string            `json:"status"`
	Message   string            `json:"message"`
	Details   map[string]string `json:"details,omitempty"`
	Timestamp string            `json:"timestamp"`
}

// S3BucketInfo holds basic S3 bucket metadata
type S3BucketInfo struct {
	BucketName  string `json:"bucket_name"`
	Region      string `json:"region"`
	ObjectCount int64  `json:"object_count"`
	Accessible  bool   `json:"accessible"`
}

// GlueJobStatus holds Glue ETL job information
type GlueJobStatus struct {
	JobName      string `json:"job_name"`
	Exists       bool   `json:"exists"`
	LastRunState string `json:"last_run_state,omitempty"`
	LastRunID    string `json:"last_run_id,omitempty"`
}

func loadAWSConfig(region string) (aws.Config, error) {
	return config.LoadDefaultConfig(context.TODO(),
		config.WithRegion(region),
	)
}

// CheckS3Bucket verifies S3 bucket accessibility and reports object counts
func CheckS3Bucket(bucketName, region string) CheckResult {
	result := CheckResult{
		Component: "s3_bucket",
		Timestamp: time.Now().UTC().Format(time.RFC3339),
		Details:   make(map[string]string),
	}

	cfg, err := loadAWSConfig(region)
	if err != nil {
		result.Status = "error"
		result.Message = fmt.Sprintf("AWS config load failed: %v", err)
		return result
	}

	client := s3.NewFromConfig(cfg)
	ctx := context.TODO()

	// Head bucket check
	_, err = client.HeadBucket(ctx, &s3.HeadBucketInput{
		Bucket: aws.String(bucketName),
	})
	if err != nil {
		result.Status = "unhealthy"
		result.Message = fmt.Sprintf("Bucket '%s' not accessible: %v", bucketName, err)
		return result
	}

	// List objects in raw/
	listResp, err := client.ListObjectsV2(ctx, &s3.ListObjectsV2Input{
		Bucket:  aws.String(bucketName),
		Prefix:  aws.String("raw/"),
		MaxKeys: aws.Int32(1000),
	})
	objectCount := int64(0)
	if err == nil {
		objectCount = int64(*listResp.KeyCount)
	}

	result.Status = "healthy"
	result.Message = fmt.Sprintf("Bucket '%s' accessible — %d objects in raw/", bucketName, objectCount)
	result.Details["bucket"] = bucketName
	result.Details["region"] = region
	result.Details["raw_object_count"] = fmt.Sprintf("%d", objectCount)
	return result
}

// ValidateGlueDatabase checks if a Glue database exists and is queryable
func ValidateGlueDatabase(databaseName, region string) CheckResult {
	result := CheckResult{
		Component: "glue_database",
		Timestamp: time.Now().UTC().Format(time.RFC3339),
		Details:   make(map[string]string),
	}

	cfg, err := loadAWSConfig(region)
	if err != nil {
		result.Status = "error"
		result.Message = fmt.Sprintf("AWS config load failed: %v", err)
		return result
	}

	client := glue.NewFromConfig(cfg)
	ctx := context.TODO()

	dbResp, err := client.GetDatabase(ctx, &glue.GetDatabaseInput{
		Name: aws.String(databaseName),
	})
	if err != nil {
		result.Status = "unhealthy"
		result.Message = fmt.Sprintf("Glue database '%s' not found: %v", databaseName, err)
		return result
	}

	db := dbResp.Database
	result.Status = "healthy"
	result.Message = fmt.Sprintf("Glue database '%s' exists and accessible", databaseName)
	result.Details["database_name"] = aws.ToString(db.Name)
	result.Details["description"] = aws.ToString(db.Description)
	result.Details["location_uri"] = aws.ToString(db.LocationUri)
	return result
}

func printUsage() {
	fmt.Println("aws-utils — AWS Data Platform Utility")
	fmt.Println()
	fmt.Println("Commands:")
	fmt.Println("  check-s3 --bucket <name> [--region <region>]")
	fmt.Println("    Check S3 data lake bucket accessibility")
	fmt.Println()
	fmt.Println("  validate-glue --database <name> [--region <region>]")
	fmt.Println("    Validate Glue data catalog database")
	fmt.Println()
	fmt.Println("  [--json]  Output results as JSON")
	fmt.Println()
	fmt.Println("Examples:")
	fmt.Println("  ./aws-utils check-s3 --bucket data-platform-dev-lake --region eu-west-2")
	fmt.Println("  ./aws-utils validate-glue --database data_catalog --json")
}

func main() {
	if len(os.Args) < 2 {
		printUsage()
		os.Exit(1)
	}

	command := os.Args[1]
	region := "eu-west-2"
	outputJSON := false

	// Parse flags
	for i := 2; i < len(os.Args); i++ {
		switch os.Args[i] {
		case "--region":
			if i+1 < len(os.Args) {
				region = os.Args[i+1]
				i++
			}
		case "--json":
			outputJSON = true
		}
	}

	var result CheckResult

	switch command {
	case "check-s3":
		bucket := ""
		for i := 2; i < len(os.Args); i++ {
			if os.Args[i] == "--bucket" && i+1 < len(os.Args) {
				bucket = os.Args[i+1]
				break
			}
		}
		if bucket == "" {
			fmt.Fprintln(os.Stderr, "Error: --bucket is required for check-s3")
			os.Exit(1)
		}
		result = CheckS3Bucket(bucket, region)

	case "validate-glue":
		database := ""
		for i := 2; i < len(os.Args); i++ {
			if os.Args[i] == "--database" && i+1 < len(os.Args) {
				database = os.Args[i+1]
				break
			}
		}
		if database == "" {
			fmt.Fprintln(os.Stderr, "Error: --database is required for validate-glue")
			os.Exit(1)
		}
		result = ValidateGlueDatabase(database, region)

	case "help", "--help", "-h":
		printUsage()
		os.Exit(0)

	default:
		fmt.Fprintf(os.Stderr, "Unknown command: %s\n", command)
		printUsage()
		os.Exit(1)
	}

	if outputJSON {
		enc := json.NewEncoder(os.Stdout)
		enc.SetIndent("", "  ")
		_ = enc.Encode(result)
	} else {
		icon := map[string]string{
			"healthy":   "✓",
			"unhealthy": "✗",
			"error":     "!",
		}[result.Status]
		fmt.Printf("%s [%s] %s: %s\n", icon, result.Status, result.Component, result.Message)
		for k, v := range result.Details {
			fmt.Printf("    %s: %s\n", k, v)
		}
	}

	if result.Status != "healthy" {
		os.Exit(1)
	}
}
