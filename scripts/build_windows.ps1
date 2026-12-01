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
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    $pythonExe = Get-Command python -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        & py -3 -m venv (Join-Path $root "backend\.venv")
    } elseif ($pythonExe) {
        & python -m venv (Join-Path $root "backend\.venv")
    } else {
        throw "Python 3.10+ is required but was not found on PATH. Install Python from https://www.python.org/downloads/ and tick 'Add python.exe to PATH', then re-run."
    }
    if (-not (Test-Path $venvPython)) {
        throw "Virtual environment creation failed: $venvPython was not created. Check the output above."
    }
}

# Install backend dependencies (idempotent; fast if already satisfied).
Write-Host "Installing backend dependencies (including PyInstaller)..."
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $root "backend\requirements.txt")
& $venvPython -m pip install pyinstaller

$pyinstaller = Join-Path $root "backend\.venv\Scripts\pyinstaller.exe"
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
