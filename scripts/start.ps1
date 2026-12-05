$ErrorActionPreference = "Stop"

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$PythonBin = Join-Path $VenvDir "Scripts\python.exe"
$EnvFile = Join-Path $BackendDir ".env"
$EnvExample = Join-Path $BackendDir ".env.example"

# 1. Check npm
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "npm not found. Install Node.js 20+ and npm."
    exit 1
}

# 2. Check .venv
if (-not (Test-Path $PythonBin)) {
    $SysPython = $null
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $SysPython = (Get-Command python).Source
    } elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
        $SysPython = (Get-Command python3).Source
    } else {
        Write-Error "Python 3 not found. Please install Python 3.10+."
        exit 1
    }

    Write-Host "Creating virtual environment at $VenvDir ..."
    & $SysPython -m venv $VenvDir
    Write-Host "Installing backend dependencies from requirements.txt ..."
    & $PythonBin -m pip install --upgrade pip
    & $PythonBin -m pip install -r (Join-Path $BackendDir "requirements.txt")
}

# 3. Check .env
if (-not (Test-Path $EnvFile)) {
    if (Test-Path $EnvExample) {
        Write-Host "Creating $EnvFile from .env.example ..."
        Copy-Item $EnvExample $EnvFile
    } else {
        Write-Host "Creating empty $EnvFile ..."
        New-Item -ItemType File -Path $EnvFile -Force | Out-Null
    }
}

# 4. Ensure frontend npm packages are installed
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "Installing frontend dependencies in $FrontendDir ..."
    Push-Location $FrontendDir
    npm install
    Pop-Location
}

Write-Host "Starting Shamba Hai backend on http://127.0.0.1:8000 ..."
$BackendProc = Start-Process -FilePath $PythonBin `
    -ArgumentList "-m", "uvicorn", "main:app", "--reload", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -NoNewWindow `
    -PassThru

try {
    Write-Host "Starting Shamba Hai frontend (Vite) ..."
    Push-Location $FrontendDir
    npm run dev
} finally {
    Pop-Location -ErrorAction SilentlyContinue
    Write-Host "`nStopping Shamba Hai backend..."
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
