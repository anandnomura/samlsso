param(
    [Parameter(Position = 0)]
    [ValidateSet("setup", "cert", "app-cert", "idp-up", "idp-down", "app", "test", "verify-web", "verify-cli", "verify-all", "all-up")]
    [string]$Task = "verify-all"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$bootstrapStamp = Join-Path $root ".venv\.bootstrap-complete"

function Ensure-PythonEnv {
    if (-not (Test-Path (Join-Path $root ".venv"))) {
        python -m venv (Join-Path $root ".venv")
    }

    $needsInstall = -not (Test-Path $bootstrapStamp)
    $pyproject = Join-Path $root "pyproject.toml"

    if (-not $needsInstall -and (Test-Path $pyproject)) {
        $needsInstall = (Get-Item $bootstrapStamp).LastWriteTimeUtc -lt (Get-Item $pyproject).LastWriteTimeUtc
    }

    if (-not $needsInstall) {
        & $python -c "import flask, cryptography, bs4, requests, onelogin.saml2" 2>$null
        if ($LASTEXITCODE -ne 0) {
            $needsInstall = $true
        }
    }

    if ($needsInstall) {
        & $python -m pip install --upgrade pip
        & $python -m pip install -e ".[dev]"
        Set-Content -Path $bootstrapStamp -Value (Get-Date).ToString("o")
    }
}

switch ($Task) {
    "setup" {
        Ensure-PythonEnv
    }
    "cert" {
        Ensure-PythonEnv
        & $python (Join-Path $root "scripts\generate_idp_cert.py")
        if ($LASTEXITCODE -ne 0) {
            throw "IdP certificate generation failed."
        }
    }
    "app-cert" {
        Ensure-PythonEnv
        & $python (Join-Path $root "scripts\generate_app_cert.py")
        if ($LASTEXITCODE -ne 0) {
            throw "App certificate generation failed."
        }
    }
    "idp-up" {
        docker compose up -d
    }
    "idp-down" {
        docker compose down
    }
    "app" {
        Ensure-PythonEnv
        & $python (Join-Path $root "run.py")
    }
    "test" {
        Ensure-PythonEnv
        & $python -m pytest
    }
    "verify-web" {
        Ensure-PythonEnv
        & $python (Join-Path $root "scripts\verify_sso.py")
    }
    "verify-cli" {
        Ensure-PythonEnv
        & $python (Join-Path $root "scripts\verify_cli_sso.py")
    }
    "verify-all" {
        Ensure-PythonEnv
        & $python -m pytest
        & $python (Join-Path $root "scripts\verify_sso.py")
        & $python (Join-Path $root "scripts\verify_cli_sso.py")
    }
    "all-up" {
        Ensure-PythonEnv
        & $python (Join-Path $root "scripts\generate_idp_cert.py")
        if ($LASTEXITCODE -ne 0) {
            throw "IdP certificate generation failed."
        }
        & $python (Join-Path $root "scripts\generate_app_cert.py")
        if ($LASTEXITCODE -ne 0) {
            throw "App certificate generation failed."
        }
        docker compose up -d
        Write-Host ""
        Write-Host "Start the Flask app in another terminal with:"
        Write-Host "  .\dev.ps1 app"
    }
}
