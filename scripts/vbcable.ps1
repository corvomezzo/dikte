<#
  Canlı mikrofon için VB-CABLE sanal ses sürücüsünü kurar (vb-audio.com, ücretsiz, imzalı).
  Telefonun sesi PC'de "CABLE Output" adlı mikrofon olarak görünür.
  Windows bir izin penceresi ve bir "sürücü yazılımını yükle" penceresi açar: ikisine de Evet / Yükle de.
  Kurulum Windows'un varsayılan hoparlörünü "CABLE Input" yapar (PC sesi kaybolur); bu betik eski hoparlörü geri seçer.
  Seçenek: -SadeceIndir (kurmadan indirip klasörü gösterir)
#>
param([switch]$SadeceIndir)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:Path = "$HOME\.local\bin;$env:Path"

$tmp = Join-Path $env:TEMP "dikte-vbcable"
New-Item -ItemType Directory -Force $tmp | Out-Null
$zip = Join-Path $tmp "vbcable.zip"
& curl.exe -L --fail --retry 3 -o $zip "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack45.zip"
if ($LASTEXITCODE) { throw "VB-CABLE indirilemedi. Elle: https://vb-audio.com/Cable/ (Download), zip'i aç, VBCABLE_Setup_x64.exe'yi yönetici olarak çalıştır, Install Driver." }
Expand-Archive -Path $zip -DestinationPath $tmp -Force
$setup = Join-Path $tmp "VBCABLE_Setup_x64.exe"
if (-not (Test-Path $setup)) { throw "Zip içinde VBCABLE_Setup_x64.exe yok: $tmp" }
if ($SadeceIndir) { Write-Host "İndirildi: $setup"; return }

$once = (& uv run --no-dev python -m server.winaudio render-get).Trim()
Write-Host "Şu anki hoparlör kaydedildi. VB-CABLE kuruluyor; açılan pencerelere Evet / Yükle de."
Start-Process $setup -ArgumentList "-i", "-h" -Verb RunAs -Wait
Start-Sleep -Seconds 3
if ($once) {
    & uv run --no-dev python -m server.winaudio render-set $once
    Write-Host "Varsayılan hoparlör eski haline alındı."
}
Write-Host "VB-CABLE kuruldu. Bilgisayarı yeniden başlatman önerilir; sonra telefondaki Mikrofon uygulamasını aç." -ForegroundColor Green
