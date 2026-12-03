# Equity Forensics Engine: one-click run.
# Analyses every Screener.in export in .\data and opens the finished reports.
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "  EQUITY FORENSICS ENGINE" -ForegroundColor Cyan
Write-Host "  -----------------------"

# 1. Python packages
python -c "import pandas, numpy, openpyxl, anthropic" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Installing required packages (first run only)..."
    python -m pip install --quiet -r requirements.txt
}

# 2. Input files
$files = Get-ChildItem -Path "data" -Filter *.xlsx -ErrorAction SilentlyContinue
if (-not $files) {
    Write-Host "  No files found in the data folder." -ForegroundColor Yellow
    Write-Host "  Export a company from screener.in (Export to Excel) and save it in:"
    Write-Host "  $PSScriptRoot\data"
    Read-Host "  Press Enter to close"
    exit
}
Write-Host "  Found $($files.Count) company file(s): $($files.Name -join ', ')"

# 3. Claude key for the written summary (optional)
$narr = @()
if ($env:ANTHROPIC_API_KEY -or (Test-Path "settings.local.json")) { $narr = @("--narrative"); Write-Host "  Claude summary: on" }
else { Write-Host "  Claude summary: off (no API key found)" -ForegroundColor Yellow }

# 4. Run
Write-Host ""
python -W ignore -m eqf "data/*.xlsx" @narr
if ($LASTEXITCODE -ne 0) { Read-Host "  Something went wrong above. Press Enter to close"; exit }

# 5. Open the reports
foreach ($f in $files) {
    $report = Join-Path "reports" ($f.BaseName + ".html")
    if (Test-Path $report) { Start-Process $report }
}
Write-Host ""
Write-Host "  Done. Reports are in $PSScriptRoot\reports" -ForegroundColor Green
Start-Sleep -Seconds 3
