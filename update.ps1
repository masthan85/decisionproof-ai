# Pull the latest code, update pip and npm, then install exactly the packages the code lists (Windows).
# Stop the API and the web app first: Windows locks files that are in use.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host "`n== $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit code $LASTEXITCODE). Fix the error above, then run this script again." }
}

# A newer pip or npm is nice to have, so a failed update warns and carries on with the current one.
function Update-Tool([string]$Name, [scriptblock]$Command) {
    Write-Host "`n== Updating $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { Write-Warning "Could not update $Name. Carrying on with the version you have." }
}

Invoke-Step "Getting the latest code" { git pull --ff-only }

if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    Invoke-Step "Creating the Python environment" { python -m venv .venv }
}

Update-Tool "pip" { .\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip }

# requirements-local.txt is the one list. The evaluation package is left out because it needs Rust on Windows.
$list = ".requirements-app.tmp"
try {
    Get-Content requirements-local.txt | Where-Object { $_ -notmatch "evaluations/" } | Set-Content $list
    Invoke-Step "Installing Python packages" { .\.venv\Scripts\python.exe -m pip install --quiet -r $list }
}
finally {
    Remove-Item $list -Force -ErrorAction SilentlyContinue
}

Update-Tool "npm" { npm install --global npm@latest }

Invoke-Step "Installing web packages" { npm ci }

Write-Host "`nUp to date. Start the API and the web app as described in SETUP.md."
