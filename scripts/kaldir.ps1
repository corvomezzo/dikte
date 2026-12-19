<#
  Dikte'yi kaldırır: sunucuyu durdurur, kısayolları ve güvenlik duvarı kurallarını siler.
  -KlasoruSil verilirse kurulum klasörünü de (modeller, sertifikalar dahil) siler.
  Telefonda: ana ekrandaki Dikte simgesini sil; Ayarlar > Genel > VPN ve Aygıt Yönetimi > "Dikte Yerel CA" > Profili Sil.
#>
param([switch]$KlasoruSil)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot

Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='whisper-server.exe' OR Name='uv.exe'" |
    Where-Object { $_.ExecutablePath -like "$root\*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Write-Host "Sunucu durduruldu."

foreach ($l in @((Join-Path ([Environment]::GetFolderPath("Programs")) "Dikte.lnk"),
                 (Join-Path ([Environment]::GetFolderPath("Startup")) "Dikte sunucusu.lnk"))) {
    if (Test-Path $l) { Remove-Item $l -Force; Write-Host "Silindi: $l" }
}

if (Get-NetFirewallRule -DisplayName "Dikte TCP *" -ErrorAction SilentlyContinue) {
    Write-Host "Güvenlik duvarı kuralları siliniyor (izin penceresine Evet de)."
    Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile -Command "Remove-NetFirewallRule -DisplayName ''Dikte TCP 8443'',''Dikte TCP 8080'' -ErrorAction SilentlyContinue"'
}

if ($KlasoruSil) {
    Set-Location $env:TEMP
    Start-Sleep -Seconds 2
    Remove-Item -Recurse -Force $root
    Write-Host "Klasör silindi: $root"
} else {
    Write-Host "Klasör yerinde bırakıldı: $root (silmek için -KlasoruSil)"
}
Write-Host "Dikte kaldırıldı." -ForegroundColor Green
