# Build a Windows release of Franchise Rater.
# Usage (from repo root, in PowerShell):
#   .\scripts\build_windows.ps1
# Output: dist\FranchiseRater\FranchiseRater.exe (zip it for distribution).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location "$root\frontend"
if (-not (Test-Path "node_modules")) {
    npm.cmd ci
}
npm.cmd run build
Pop-Location

$pyinstaller = Join-Path $root "backend\.venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $pyinstaller)) {
    throw "PyInstaller not found. Install it: backend\.venv\Scripts\python.exe -m pip install pyinstaller"
}

Push-Location $root
& $pyinstaller --noconfirm franchise-rater.spec
Pop-Location

$exe = Join-Path $root "dist\FranchiseRater\FranchiseRater.exe"
if (Test-Path $exe) {
    Write-Host "Built: $exe"
} else {
    throw "Build failed: $exe not found"
}
