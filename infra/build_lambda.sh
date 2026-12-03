#!/bin/bash
# Build the Lambda deployment package at infra/lambda.zip.
# Run from the repository root: bash infra/build_lambda.sh
set -euo pipefail

echo "Building Lambda deployment package..."

# Clean previous build
rm -rf infra/lambda_package infra/lambda.zip
mkdir infra/lambda_package

# Handler (main.tf: handler = "lambda_handler.handler") + our modules
cp infra/lambda_handler.py infra/lambda_package/
cp -r analysis ingestion notifications infra/lambda_package/

# Dependencies — pinned to the Lambda runtime (Linux x86_64, Python 3.11)
# so the package works no matter which OS builds it.
pip install pandas numpy requests python-dotenv boto3     --target infra/lambda_package/     --platform manylinux2014_x86_64     --implementation cp     --python-version 3.11     --only-binary=:all:     --quiet

# Zip everything up
cd infra/lambda_package
zip -r ../lambda.zip . -q -x "*/__pycache__/*"
cd ../..

echo "Lambda package built: infra/lambda.zip"
ls -lh infra/lambda.zip
