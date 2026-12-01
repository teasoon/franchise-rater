# Build a Windows release of Franchise Rater.
# Usage (from repo root, in PowerShell):
#   .\scripts\build_windows.ps1
# Output: dist\FranchiseRater\FranchiseRater.exe (zip it for distribution).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

# Ensure a Python virtual environment exists.
$venvPython = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment..."
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) { $pythonCmd = Get-Command py -ErrorAction SilentlyContinue }
    if (-not $pythonCmd) { throw "Python 3.13+ is required but was not found on PATH." }
    if ($pythonCmd.Name -eq "py") {
        & py -3.13 -m venv (Join-Path $root "backend\.venv")
    } else {
        & python -m venv (Join-Path $root "backend\.venv")
    }
}

# Install backend dependencies if PyInstaller or the app deps are missing.
$pyinstaller = Join-Path $root "backend\.venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $pyinstaller)) {
    Write-Host "Installing backend dependencies (including PyInstaller)..."
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r (Join-Path $root "backend\requirements.txt")
    & $venvPython -m pip install pyinstaller
}
if (-not (Test-Path $pyinstaller)) {
    throw "PyInstaller still not found after install. Check the output above."
}

Push-Location "$root\frontend"
if (-not (Test-Path "node_modules")) {
    npm.cmd ci
}
npm.cmd run build
Pop-Location

Push-Location $root
& $pyinstaller --noconfirm franchise-rater.spec
Pop-Location

$exe = Join-Path $root "dist\FranchiseRater\FranchiseRater.exe"
if (Test-Path $exe) {
    Write-Host "Built: $exe"
} else {
    throw "Build failed: $exe not found"
}
