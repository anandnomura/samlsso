param(
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$bootstrapStamp = Join-Path $root ".venv\.bootstrap-complete"
$stdoutLog = Join-Path $root "app.stdout.log"
$stderrLog = Join-Path $root "app.stderr.log"
$pidFile = Join-Path $root ".demo-app.pid"
$demoUrl = "https://127.0.0.1:5000/"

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

function Assert-Docker {
    $null = docker info 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Docker daemon is not running. Start Docker Desktop, wait for it to finish starting, then run .\run-demo.ps1 again."
    }
}

function Ensure-Certs {
    $idpCert = Join-Path $root "idp\cert\server.crt"
    $idpKey = Join-Path $root "idp\cert\server.pem"
    $appCert = Join-Path $root "certs\app.crt"
    $appKey = Join-Path $root "certs\app.key"

    if (-not ((Test-Path $idpCert) -and (Test-Path $idpKey))) {
        & $python (Join-Path $root "scripts\generate_idp_cert.py")
        if ($LASTEXITCODE -ne 0 -or -not ((Test-Path $idpCert) -and (Test-Path $idpKey))) {
            throw "Failed to generate IdP certificate and private key."
        }
    }

    if (-not ((Test-Path $appCert) -and (Test-Path $appKey))) {
        & $python (Join-Path $root "scripts\generate_app_cert.py")
        if ($LASTEXITCODE -ne 0 -or -not ((Test-Path $appCert) -and (Test-Path $appKey))) {
            throw "Failed to generate app certificate and private key."
        }
    }
}

function Get-ExistingAppProcess {
    if (-not (Test-Path $pidFile)) {
        return $null
    }

    $rawPid = Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $rawPid) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        return $null
    }

    $process = Get-Process -Id ([int]$rawPid) -ErrorAction SilentlyContinue
    if (-not $process) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
        return $null
    }

    return $process
}

function Get-AppProcessesOnPort {
    $connections = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue
    if (-not $connections) {
        return @()
    }

    $ids = $connections | Select-Object -ExpandProperty OwningProcess -Unique
    return @(
        foreach ($id in $ids) {
            $process = Get-Process -Id $id -ErrorAction SilentlyContinue
            if ($process) {
                $process
            }
        }
    )
}

function Stop-StaleAppProcesses {
    $processes = @()

    $existing = Get-ExistingAppProcess
    if ($existing) {
        $processes += $existing
    }

    $processes += Get-AppProcessesOnPort
    $processes = $processes | Sort-Object Id -Unique

    foreach ($process in $processes) {
        try {
            Stop-Process -Id $process.Id -Force -ErrorAction Stop
        } catch {
            throw "Could not stop existing app process $($process.Id). Close the old Flask app and try again."
        }
    }

    if (Test-Path $pidFile) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
    }
}

function Start-AppProcess {
    $process = Start-Process `
        -FilePath $python `
        -ArgumentList "run.py" `
        -WorkingDirectory $root `
        -RedirectStandardOutput $stdoutLog `
        -RedirectStandardError $stderrLog `
        -WindowStyle Hidden `
        -PassThru

    Set-Content -Path $pidFile -Value $process.Id
    return $process
}

function Test-DemoUrl {
    param(
        [string]$Url
    )

    add-type @"
using System.Net;
using System.Security.Cryptography.X509Certificates;
public class TrustAllCertsPolicy : ICertificatePolicy {
    public bool CheckValidationResult(
        ServicePoint srvPoint,
        X509Certificate certificate,
        WebRequest request,
        int certificateProblem
    ) {
        return true;
    }
}
"@ 2>$null

    [System.Net.ServicePointManager]::CertificatePolicy = New-Object TrustAllCertsPolicy
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.SecurityProtocolType]::Tls12

    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        return $response.StatusCode -ge 200 -and $response.StatusCode -lt 500
    } catch {
        return $false
    }
}

Ensure-PythonEnv
Assert-Docker
Ensure-Certs

docker compose up -d | Out-Host
Stop-StaleAppProcesses
$appProcess = Start-AppProcess

$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) {
    if ($appProcess.HasExited) {
        throw "The Flask app exited early. Check app.stderr.log and app.stdout.log."
    }

    if (Test-DemoUrl -Url $demoUrl) {
        Write-Host ""
        Write-Host "Demo is running."
        Write-Host "App URL: $demoUrl"
        Write-Host "IdP URL: https://localhost:8080/simplesaml/"
        Write-Host "App PID: $($appProcess.Id)"
        Write-Host "Logs: $stdoutLog and $stderrLog"
        Write-Host "Demo users: alice / password, alicemanager / password"

        if ($OpenBrowser) {
            Start-Process $demoUrl
        }

        exit 0
    }

    Start-Sleep -Seconds 2
}

throw "The demo did not become ready within 45 seconds. Check app.stderr.log, app.stdout.log, and 'docker compose ps'."
