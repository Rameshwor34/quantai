# QuantAI ship (roadmap F7): one command from the desktop.
#   tests -> commit + push -> static web build -> export public data -> API image -> ECR -> sam deploy
#   -> sync site + artifacts to S3 -> CloudFront invalidation
#
# Usage (PowerShell, from the repository root, after `gh auth login` and `aws login`):
#   .\ship.ps1 -msg "milestone M5"
#   .\ship.ps1 -msg "update" -SkipGit          # deploy without committing
#   .\ship.ps1 -msg "update" -AlertEmail you@example.com
#
# Guardrails: only S3 (two private buckets), CloudFront, Lambda, ECR, CloudWatch, Budgets and the OIDC
# role are used. Never uploads raw data (only apps\web\out and artifacts\public). The repo is
# public (released 17 Dec 2026 after the secret scan); gitleaks runs in pre-commit and CI.

param(
    [string]$msg = "update",
    [string]$Region = "ap-south-1",
    [string]$StackName = "quantai",
    [string]$AlertEmail = "",
    [switch]$SkipGit,
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
function ok { if ($LASTEXITCODE) { throw "step failed (exit $LASTEXITCODE)" } }
function Step([string]$text) { Write-Host "==> $text" -ForegroundColor Cyan }

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

# Load optional .env values (never committed) for ALERT_EMAIL / KAGGLE_* / NEXT_PUBLIC_API_BASE.
if (Test-Path ".env") {
    Get-Content ".env" | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') {
            $k = $Matches[1]; $v = $Matches[2].Trim('"')
            if ($v -and -not (Test-Path "env:$k")) { Set-Item -Path "env:$k" -Value $v }
        }
    }
}
if (-not $AlertEmail -and $env:ALERT_EMAIL) { $AlertEmail = $env:ALERT_EMAIL }

$python = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }

Step "1/9 Tests"
if (-not $SkipTests) {
    & $python -m pytest -q
    ok
    & $python -m ruff check src scripts apps/api tests
}

Step "2/9 Commit and push (public repository)"
if (-not $SkipGit) {
    git add -A
    git diff --cached --quiet
    if ($LASTEXITCODE -ne 0) {
        git commit -m $msg
        ok
        git push
        ok
    } else {
        Write-Host "Nothing new to commit."
    }
}

Step "3/9 Public web data"
& $python scripts/export_web_data.py
ok

Step "4/9 Static web build (Next.js export)"
npm --prefix apps/web run build
ok

Step "5/9 AWS identity"
$account = aws sts get-caller-identity --query Account --output text
ok
$ecrRegistry = "$account.dkr.ecr.$Region.amazonaws.com"
$ecrRepo = "quantai-api"
$imageUri = "${ecrRegistry}/${ecrRepo}:latest"
Write-Host "Account $account | region $Region | image $imageUri"

Step "6/9 Build API image and push to ECR"
$repoExists = aws ecr describe-repositories --repository-names $ecrRepo --region $Region --query "repositories[0].repositoryName" --output text 2>$null
if ($LASTEXITCODE -ne 0 -or -not $repoExists) {
    aws ecr create-repository --repository-name $ecrRepo --region $Region --image-scanning-configuration scanOnPush=true | Out-Host
}
aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin $ecrRegistry
ok
docker build -f apps/api/Dockerfile -t $imageUri .
ok
docker push $imageUri
ok

Step "7/9 SAM deploy (CloudFront + 2 private S3 buckets + Lambda + ECR + OIDC role)"
$overrides = "ApiImageUri=$imageUri GithubRepo=Rameshwor34/quantai"
if ($AlertEmail) { $overrides = "$overrides AlertEmail=$AlertEmail" }
sam build -t infra/template.yaml
ok
sam deploy --config-file infra/samconfig.toml --template-file infra/template.yaml --no-confirm-changeset --parameter-overrides $overrides
ok

Step "8/9 Read stack outputs"
$raw = aws cloudformation describe-stacks --stack-name $StackName --region $Region `
    --query "Stacks[0].Outputs[].{Key:OutputKey,Value:OutputValue}" --output json
ok
$outMap = @{}
foreach ($o in ($raw | ConvertFrom-Json)) { $outMap[$o.Key] = $o.Value }
$webBucket = $outMap["WebBucketName"]
$artBucket = $outMap["ArtBucketName"]
$cfId = $outMap["DistributionId"]
if (-not $webBucket -or -not $artBucket -or -not $cfId) { throw "stack outputs missing (WebBucketName / ArtBucketName / DistributionId)" }
Write-Host "Site: $($outMap['SiteUrl'])"
Write-Host "API : $($outMap['ApiUrl'])"

Step "9/9 Sync site + public artifacts and invalidate CloudFront"
aws s3 sync apps/web/out "s3://$webBucket" --delete --region $Region
ok
aws s3 sync artifacts/public/web "s3://$artBucket/web" --region $Region
ok
aws cloudfront create-invalidation --distribution-id $cfId --paths "/*" | Out-Host
ok

Write-Host "Shipped. Site: $($outMap['SiteUrl'])  |  API: $($outMap['ApiUrl'])  |  teardown: .\infra\teardown.ps1" -ForegroundColor Green
