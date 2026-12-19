# Dikte installer bootstrap (ASCII on purpose: "irm | iex" in Windows PowerShell 5.1 breaks on UTF-8/BOM).
# Usage (PowerShell):  irm https://raw.githubusercontent.com/corvomezzo/dikte/main/kur.ps1 | iex
# It downloads scripts/kurulum.ps1 as a file and runs it; that file does the real work (see it for options).
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$here = $null
if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "scripts\kurulum.ps1"))) { $here = Join-Path $PSScriptRoot "scripts\kurulum.ps1" }
if ($here) {
    powershell -NoProfile -ExecutionPolicy Bypass -File $here @args
} else {
    $f = Join-Path $env:TEMP "dikte-kurulum.ps1"
    Invoke-WebRequest -UseBasicParsing -OutFile $f "https://raw.githubusercontent.com/corvomezzo/dikte/main/scripts/kurulum.ps1"
    powershell -NoProfile -ExecutionPolicy Bypass -File $f
}
