param(
    [string]$StackName = "clear-air-window",
    [string]$Region = "ap-south-1",
    [string]$WaqiToken = "",
    [string]$OpenAqApiKey = ""
)

$ErrorActionPreference = "Stop"
$env:SAM_CLI_TELEMETRY = "0"

Write-Host "==> 1. Running backend unit tests..." -ForegroundColor Cyan
python -m unittest discover -s backend/tests -v
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed" }

Write-Host "==> 2. Building AWS SAM application..." -ForegroundColor Cyan
sam build
if ($LASTEXITCODE -ne 0) { throw "sam build failed" }

$overrides = @()
if ($WaqiToken) { $overrides += "WaqiToken=$WaqiToken" }
if ($OpenAqApiKey) { $overrides += "OpenAqApiKey=$OpenAqApiKey" }

Write-Host "==> 3. Deploying AWS SAM stack ($StackName in $Region)..." -ForegroundColor Cyan
if ($overrides.Count -gt 0) {
    sam deploy --stack-name $StackName --region $Region --resolve-s3 --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset --parameter-overrides ($overrides -join " ")
} else {
    sam deploy --stack-name $StackName --region $Region --resolve-s3 --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset
}
if ($LASTEXITCODE -ne 0) { throw "sam deploy failed" }

Write-Host "==> 4. Reading CloudFormation outputs..." -ForegroundColor Cyan
$samPython = "C:\Program Files\Amazon\AWSSAMCLI\runtime\python.exe"
if (-not (Test-Path $samPython)) { $samPython = "python" }

$outputsJson = sam list stack-outputs --stack-name $StackName --region $Region --output json | ConvertFrom-Json
$apiUrl = ($outputsJson | Where-Object { $_.OutputKey -eq "ApiUrl" }).OutputValue
$bucket = ($outputsJson | Where-Object { $_.OutputKey -eq "FrontendBucketName" }).OutputValue
$frontendUrl = ($outputsJson | Where-Object { $_.OutputKey -eq "FrontendUrl" }).OutputValue

if (-not $apiUrl -or -not $bucket) { throw "Missing CloudFormation stack outputs" }

Write-Host "API URL:      $apiUrl" -ForegroundColor Green
Write-Host "Frontend URL: $frontendUrl" -ForegroundColor Green

Write-Host "==> 5. Building React frontend with VITE_API_URL=$apiUrl..." -ForegroundColor Cyan
Push-Location frontend
$env:VITE_API_URL = $apiUrl
npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "npm run build failed" }
Pop-Location

Write-Host "==> 6. Uploading frontend/dist to s3://$bucket ..." -ForegroundColor Cyan
& $samPython -c @"
import boto3, mimetypes, pathlib
s3 = boto3.client('s3', region_name='$Region')
root = pathlib.Path('frontend/dist')
for p in root.rglob('*'):
    if p.is_file():
        key = p.relative_to(root).as_posix()
        ctype, _ = mimetypes.guess_type(str(p))
        if p.suffix == '.js': ctype = 'application/javascript'
        elif p.suffix == '.css': ctype = 'text/css'
        elif p.suffix == '.html': ctype = 'text/html; charset=utf-8'
        s3.upload_file(str(p), '$bucket', key, ExtraArgs={'ContentType': ctype or 'application/octet-stream'})
        print('Uploaded', key)
"@
if ($LASTEXITCODE -ne 0) { throw "S3 upload failed" }

Write-Host "`nDone! Open your live app at: $frontendUrl" -ForegroundColor Green
