#!/bin/bash

echo "Building Lambda deployment package..."

# Clean previous build
rm -rf infra/lambda_package infra/lambda.zip

# Create package directory
mkdir infra/lambda_package

# Copy our modules into the package
cp -r analysis infra/lambda_package/
cp -r ingestion infra/lambda_package/
cp -r notifications infra/lambda_package/

pip install pandas numpy requests python-dotenv boto3 \
    --target infra/lambda_package/ --quiet

# Zip everything up
cd infra/lambda_package
zip -r ../lambda.zip . -q
cd ../..

echo "Lambda package built: infra/lambda.zip"
ls -lh infra/lambda.zip