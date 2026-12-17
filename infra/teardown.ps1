# QuantAI teardown (roadmap F7): remove ALL AWS resources created by infra/template.yaml.
# Keeps every local file (data, artifacts, reports, .env).
#
# Usage (from the repository root, after `aws login` / `aws sso login`):
#   .\infra\teardown.ps1
#   .\infra\teardown.ps1 -StackName quantai -Region ap-south-1
#
# Steps: empty both private S3 buckets -> delete the CloudFormation/SAM stack (CloudFront, Lambda,
# Function URL, buckets, ECR repository, IAM role, budget, alarm, log group) -> force-delete the
# ECR repository if it survived (images block stack deletion) -> confirm no stack remains.

param(
    [string]$StackName = "quantai",
    [string]$Region = "ap-south-1",
    [string]$EcrRepo = "quantai-api"
)

$ErrorActionPreference = "Stop"

function Get-Outputs([string]$stack) {
    $raw = aws cloudformation describe-stacks --stack-name $stack --region $Region `
        --query "Stacks[0].Outputs[].{Key:OutputKey,Value:OutputValue}" --output json 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $raw) { return @{} }
    $map = @{}
    foreach ($o in ($raw | ConvertFrom-Json)) { $map[$o.Key] = $o.Value }
    return $map
}

Write-Host "==> Teardown stack '$StackName' in $Region (local files are kept)"
$outputs = Get-Outputs $StackName
$webBucket = $outputs["WebBucketName"]
$artBucket = $outputs["ArtBucketName"]

foreach ($bucket in @($webBucket, $artBucket)) {
    if ($bucket) {
        Write-Host "==> Emptying s3://$bucket"
        aws s3 rm "s3://$bucket" --recursive --region $Region | Out-Host
        # versioned objects (if versioning was ever enabled)
        $versions = aws s3api list-object-versions --bucket $bucket --region $Region --output json 2>$null
        if ($LASTEXITCODE -eq 0 -and $versions) {
            $v = $versions | ConvertFrom-Json
            foreach ($item in @($v.Versions) + @($v.DeleteMarkers)) {
                if ($item -and $item.Key) {
                    aws s3api delete-object --bucket $bucket --key $item.Key --version-id $item.VersionId --region $Region | Out-Null
                }
            }
        }
    }
}

Write-Host "==> Deleting CloudFormation stack '$StackName'"
aws cloudformation delete-stack --stack-name $StackName --region $Region
if ($LASTEXITCODE -ne 0) {
    Write-Host "Stack '$StackName' not found; continuing with the ECR cleanup."
} else {
    aws cloudformation wait stack-delete-complete --stack-name $StackName --region $Region
}

Write-Host "==> Force-deleting ECR repository '$EcrRepo'"
$repo = aws ecr describe-repositories --repository-names $EcrRepo --region $Region --query "repositories[0].repositoryName" --output text 2>$null
if ($LASTEXITCODE -eq 0 -and $repo) {
    aws ecr delete-repository --repository-name $EcrRepo --force --region $Region | Out-Host
} else {
    Write-Host "ECR repository '$EcrRepo' not found (nothing to delete)."
}

Write-Host "==> Checking for leftover resources tagged project=quantai"
$leftStacks = aws cloudformation list-stacks --region $Region `
    --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE DELETE_FAILED ROLLBACK_COMPLETE `
    --query "StackSummaries[?StackName=='$StackName'].StackName" --output text
if ($leftStacks) {
    Write-Warning "Stack '$StackName' still exists in state: $leftStacks. Check the CloudFormation console."
} else {
    Write-Host "Stack '$StackName' is gone."
}

Write-Host "Teardown complete. Local data/, artifacts/, reports/ and .env were not touched."
Write-Host "If the stack created the GitHub OIDC provider, delete it once if no other repo uses it:"
Write-Host "  aws iam delete-open-id-connect-provider --open-id-connect-provider-arn arn:aws:iam::<account-id>:oidc-provider/token.actions.githubusercontent.com"
