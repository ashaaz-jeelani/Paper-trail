# Paper Trail: starts the local web interface and opens it in the browser.
Set-Location -Path $PSScriptRoot
$Host.UI.RawUI.WindowTitle = "Paper Trail"

# Claude key (optional): ANTHROPIC_API_KEY, or settings.local.json, which the app reads itself (see README)

# Install packages on first run
python -c "import pandas, numpy, openpyxl, anthropic" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "Installing required packages (first run only)..."; python -m pip install --quiet -r requirements.txt }

Write-Host ""
Write-Host "  PAPER TRAIL" -ForegroundColor Yellow
Write-Host "  Forensic equity analysis. Keep this window open while you use the app."
Write-Host ""
python -W ignore -m eqf app
