# Install a released clinic-rag bundle on Windows (S63, D38).
#
# Downloads the windows-x64 archive from the GitHub release, verifies it against
# SHA256SUMS, extracts it under PREFIX\<version> and creates a launcher in
# %LOCALAPPDATA%\rag-clinica-evaluado\bin. Data in CLINIC_HOME is kept unless
# -Purge is passed.
[CmdletBinding()]
param(
    [string]$Version = $(
        if ($env:CLINIC_INSTALL_VERSION) { $env:CLINIC_INSTALL_VERSION } else { "0.1.0" }
    ),
    [string]$Prefix = $(
        if ($env:CLINIC_INSTALL_PREFIX) {
            $env:CLINIC_INSTALL_PREFIX
        } else {
            Join-Path $env:LOCALAPPDATA "rag-clinica-evaluado"
        }
    ),
    [switch]$Check,
    [switch]$Uninstall,
    [switch]$Purge,
    [switch]$Yes
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$LauncherDir = $(
    if ($env:CLINIC_INSTALL_LAUNCHER_DIR) {
        $env:CLINIC_INSTALL_LAUNCHER_DIR
    } else {
        Join-Path $env:LOCALAPPDATA "rag-clinica-evaluado\bin"
    }
)
$BaseUrl = $(
    if ($env:CLINIC_INSTALL_BASE_URL) {
        $env:CLINIC_INSTALL_BASE_URL
    } else {
        "https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v$Version"
    }
)
$Platform = "windows-x64"
$Archive = "rag-clinica-evaluado-$Version-$Platform.zip"
$MinDiskBytes = 600MB

function Write-Log {
    param([string]$Message)
    Write-Host $Message
}

function Get-Sha256 {
    param([string]$Path)
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

function Get-RemoteFile {
    param([string]$Uri, [string]$OutFile)
    # D38: `file://` is supported for installer tests and local mirrors.
    # Invoke-WebRequest does not handle the file scheme, so copy locally.
    if ($Uri.StartsWith("file://", [System.StringComparison]::OrdinalIgnoreCase)) {
        $local = ([System.Uri]$Uri).LocalPath
        if ($local -match '^/[A-Za-z]:[/\\]') {
            $local = $local.Substring(1)
        }
        Copy-Item -LiteralPath $local -Destination $OutFile -Force
        return
    }
    Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $OutFile
}

function Assert-SupportedPlatform {
    if ($env:PROCESSOR_ARCHITECTURE -ne "AMD64") {
        throw "unsupported platform: $env:PROCESSOR_ARCHITECTURE (windows-x64 is required)"
    }
}

function Test-Prerequisites {
    Assert-SupportedPlatform
    if (-not (Get-Command tar -ErrorAction SilentlyContinue) -and
        -not (Get-Command Expand-Archive -ErrorAction SilentlyContinue)) {
        throw "missing required tool: tar or Expand-Archive"
    }
    if (-not (Test-Path -LiteralPath $Prefix)) {
        New-Item -ItemType Directory -Path $Prefix -Force | Out-Null
    }
    $probe = Join-Path $Prefix ".write-probe.$PID"
    try {
        Set-Content -LiteralPath $probe -Value "ok" -Encoding ascii
    } finally {
        Remove-Item -LiteralPath $probe -Force -ErrorAction SilentlyContinue
    }
    if (-not (Test-Path -LiteralPath $LauncherDir)) {
        New-Item -ItemType Directory -Path $LauncherDir -Force | Out-Null
    }
    $root = [System.IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $Prefix).Path)
    $drive = New-Object System.IO.DriveInfo($root)
    if ($drive.AvailableFreeSpace -lt $MinDiskBytes) {
        throw "not enough free disk space under $Prefix (need 600 MB)"
    }
}

function Remove-ClinicRag {
    Write-Log "Removing clinic-rag from $Prefix"
    $launcher = Join-Path $LauncherDir "clinic-rag.cmd"
    Remove-Item -LiteralPath $launcher -Force -ErrorAction SilentlyContinue
    $current = Join-Path $Prefix "current"
    if (Test-Path -LiteralPath $current) {
        Remove-Item -LiteralPath $current -Recurse -Force
    }
    Get-ChildItem -LiteralPath $Prefix -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^\d+\.\d+' } |
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force }
    if ($Purge) {
        Remove-Item -LiteralPath $Prefix -Recurse -Force
        Write-Log "Purged $Prefix"
    }
    Write-Log "Uninstalled clinic-rag (data kept)"
}

Assert-SupportedPlatform

if ($Uninstall) {
    Remove-ClinicRag
    exit 0
}

if ($Check) {
    Test-Prerequisites
    Write-Log "check: ok (platform $Platform, prefix $Prefix)"
    exit 0
}

Test-Prerequisites

$installed = Join-Path $Prefix "$Version\clinic-rag\clinic-rag.exe"
$current = Join-Path $Prefix "current"
if ((Test-Path -LiteralPath $current) -and (Test-Path -LiteralPath $installed)) {
    $target = (Get-Item -LiteralPath $current).Target
    if ($target -and ((Split-Path -Leaf $target) -eq $Version)) {
        Write-Log "already installed: clinic-rag $Version at $Prefix\$Version"
        exit 0
    }
}

if (-not $Yes) {
    $answer = Read-Host "Install clinic-rag $Version into $Prefix? [y/N]"
    if ($answer -notmatch '^(y|yes|s|si|sí)$') {
        throw "cancelled"
    }
}

$work = Join-Path ([System.IO.Path]::GetTempPath()) ("clinic-rag-install-" + [System.Guid]::NewGuid())
New-Item -ItemType Directory -Path $work -Force | Out-Null
try {
    Write-Log "Downloading $Archive"
    $checksums = Join-Path $work "SHA256SUMS"
    Get-RemoteFile -Uri "$BaseUrl/SHA256SUMS" -OutFile $checksums
    $archivePath = Join-Path $work $Archive
    Get-RemoteFile -Uri "$BaseUrl/$Archive" -OutFile $archivePath

    $expected = $null
    foreach ($line in Get-Content -LiteralPath $checksums) {
        $parts = $line -split '\s+', 2
        if ($parts.Count -eq 2 -and $parts[1].Trim() -eq $Archive) {
            $expected = $parts[0].Trim().ToLowerInvariant()
            break
        }
    }
    if (-not $expected) {
        throw "checksum for $Archive is missing from SHA256SUMS"
    }
    $actual = Get-Sha256 -Path $archivePath
    if ($actual -ne $expected) {
        throw "checksum mismatch for $Archive (expected $expected, got $actual)"
    }

    $staging = Join-Path $Prefix ".staging.$PID"
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force
    }
    New-Item -ItemType Directory -Path $staging -Force | Out-Null
    if ($Archive.EndsWith(".zip", [System.StringComparison]::OrdinalIgnoreCase)) {
        # The windows-x64 release asset is a zip; bsdtar's -z flag is gzip-only.
        Expand-Archive -LiteralPath $archivePath -DestinationPath $staging -Force
    } elseif (Get-Command tar -ErrorAction SilentlyContinue) {
        tar -xzf $archivePath -C $staging
    } else {
        throw "missing required tool: tar or Expand-Archive"
    }
    $binary = Join-Path $staging "clinic-rag\clinic-rag.exe"
    if (-not (Test-Path -LiteralPath $binary)) {
        throw "archive does not contain clinic-rag\clinic-rag.exe"
    }

    $versionDir = Join-Path $Prefix $Version
    if (Test-Path -LiteralPath $versionDir) {
        Remove-Item -LiteralPath $versionDir -Recurse -Force
    }
    Move-Item -LiteralPath $staging -Destination $versionDir
    if (Test-Path -LiteralPath $current) {
        Remove-Item -LiteralPath $current -Recurse -Force
    }
    New-Item -ItemType Junction -Path $current -Target $versionDir | Out-Null

    $launcher = Join-Path $LauncherDir "clinic-rag.cmd"
    $launcherBody = "@echo off`r`n`"$Prefix\current\clinic-rag\clinic-rag.exe`" %*`r`n"
    Set-Content -LiteralPath $launcher -Value $launcherBody -Encoding ascii -NoNewline

    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($userPath -notlike "*$LauncherDir*") {
        [Environment]::SetEnvironmentVariable(
            "Path", "$userPath;$LauncherDir", "User"
        )
    }
    Write-Log "Installed clinic-rag $Version at $versionDir"
    Write-Log "Launcher: $launcher"
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
