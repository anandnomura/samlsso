param(
    [Parameter(Position = 0)]
    [ValidateSet("start", "stop", "status", "destroy")]
    [string]$Action = "start",

    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $root ".demo-app.pid"

function Get-TrackedAppProcess {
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

function Stop-AppProcesses {
    $processes = @()

    $tracked = Get-TrackedAppProcess
    if ($tracked) {
        $processes += $tracked
    }

    $processes += Get-AppProcessesOnPort
    $processes = $processes | Sort-Object Id -Unique

    foreach ($process in $processes) {
        try {
            Stop-Process -Id $process.Id -Force -ErrorAction Stop
        } catch {
            throw "Could not stop Flask demo process $($process.Id)."
        }
    }

    if (Test-Path $pidFile) {
        Remove-Item $pidFile -ErrorAction SilentlyContinue
    }
}

function Invoke-DockerComposeDown {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        return
    }

    try {
        docker compose down --remove-orphans | Out-Host
    } catch {
        Write-Host "Docker compose down skipped: $($_.Exception.Message)"
    }
}

function Invoke-DockerComposeDestroy {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        return
    }

    try {
        docker compose down -v --remove-orphans | Out-Host
    } catch {
        Write-Host "Docker compose destroy skipped: $($_.Exception.Message)"
    }
}

function Remove-GeneratedArtifacts {
    $paths = @(
        (Join-Path $root ".venv"),
        (Join-Path $root ".pytest_cache"),
        (Join-Path $root "app.stdout.log"),
        (Join-Path $root "app.stderr.log"),
        (Join-Path $root ".demo-app.pid"),
        (Join-Path $root "cert-backup"),
        (Join-Path $root "certs\app.crt"),
        (Join-Path $root "certs\app.key"),
        (Join-Path $root "idp\cert\server.crt"),
        (Join-Path $root "idp\cert\server.pem"),
        (Join-Path $root "src\sso_demo.egg-info")
    )

    foreach ($path in $paths) {
        if (Test-Path $path) {
            Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    Get-ChildItem -Path $root -Recurse -Directory -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -eq "__pycache__" } |
        ForEach-Object {
            Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
}

function Show-Status {
    $app = Get-TrackedAppProcess
    $portOwners = Get-AppProcessesOnPort
    $appCert = Test-Path (Join-Path $root "certs\app.crt")
    $appKey = Test-Path (Join-Path $root "certs\app.key")
    $idpCert = Test-Path (Join-Path $root "idp\cert\server.crt")
    $idpKey = Test-Path (Join-Path $root "idp\cert\server.pem")
    $venvPresent = Test-Path (Join-Path $root ".venv")

    Write-Host "Demo root: $root"
    Write-Host "Virtual environment: " -NoNewline
    Write-Host ($(if ($venvPresent) { "present" } else { "missing" }))
    Write-Host "App cert/key: " -NoNewline
    Write-Host ($(if ($appCert -and $appKey) { "present" } else { "missing" }))
    Write-Host "IdP cert/key: " -NoNewline
    Write-Host ($(if ($idpCert -and $idpKey) { "present" } else { "missing" }))

    if ($app) {
        Write-Host "Tracked Flask app PID: $($app.Id)"
    } else {
        Write-Host "Tracked Flask app PID: none"
    }

    if ($portOwners.Count -gt 0) {
        $ids = ($portOwners | Select-Object -ExpandProperty Id -Unique) -join ", "
        Write-Host "Port 5000 listeners: $ids"
    } else {
        Write-Host "Port 5000 listeners: none"
    }

    if (Get-Command docker -ErrorAction SilentlyContinue) {
        docker compose ps | Out-Host
    } else {
        Write-Host "Docker status: docker command not found"
    }
}

switch ($Action) {
    "start" {
        & (Join-Path $root "run-demo.ps1") -OpenBrowser:$OpenBrowser
    }
    "stop" {
        Stop-AppProcesses
        Invoke-DockerComposeDown
        Write-Host "Demo stopped."
    }
    "status" {
        Show-Status
    }
    "destroy" {
        Stop-AppProcesses
        Invoke-DockerComposeDestroy
        Remove-GeneratedArtifacts
        Write-Host "Demo destroyed. Generated certs, virtual environment, caches, logs, and local runtime artifacts were removed."
    }
}
