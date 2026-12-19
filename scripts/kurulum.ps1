<#
  Dikte kurulumu (Windows 10/11). Tek satırla (PowerShell):
    irm https://raw.githubusercontent.com/corvomezzo/dikte/main/kur.ps1 | iex
  ya da depoyu indirdiysen klasördeki kur.cmd dosyasına çift tıkla.
  Bu dosya asıl kurulumdur; kök dizindeki kur.ps1 yalnız bunu indirip çalıştırır.

  Ne yapar (hepsi kullanıcı klasöründe, yönetici gerekmez; yalnız güvenlik duvarı adımı bir kez izin ister):
    1. Kodu %USERPROFILE%\Dikte klasörüne indirir (zaten depodan çalışıyorsan orayı kullanır)
    2. uv'yi kurar (Python'u o yönetir, sistem Python'una dokunmaz) ve bağımlılıkları yükler
    3. ffmpeg'i bin\ altına indirir
    4. Konuşma tanıma motorunu (whisper.cpp) indirir: ekran kartı varsa Vulkan, yoksa işlemci sürümü
    5. Türkçe için en iyi modeli indirir (0,6-0,9 GB)
    6. Güvenlik duvarında 8443 ve 8080 portlarını yalnız ev ağı (Özel) için açar
    7. Bilgisayar açılınca gizli başlasın diye Başlangıç'a, ayrıca Başlat menüsüne "Dikte" kısayolu koyar
    8. Sunucuyu başlatır ve telefonu bağlamak için QR kodlu sayfayı açar

  Seçenekler: -Klasor <yol>  -Cpu (ekran kartını kullanma)  -Model <ad>  -ModelKaynak <yerel .bin>
              -AtlaGuvenlikDuvari  -AtlaOtomatikBaslat  -Baslatma (kurup başlatma)
#>
param(
    [string]$Klasor = "",
    [switch]$Cpu,
    [string]$Model = "",
    [string]$ModelKaynak = "",
    [switch]$AtlaGuvenlikDuvari,
    [switch]$AtlaOtomatikBaslat,
    [switch]$Baslatma
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Repo = "corvomezzo/dikte"
$Toplam = 8

function Adim([int]$n, [string]$t) { Write-Host ""; Write-Host "[$n/$Toplam] $t" -ForegroundColor Cyan }
function Tamam([string]$t) { Write-Host "  tamam: $t" -ForegroundColor Green }
function Uyari([string]$t) { Write-Host "  dikkat: $t" -ForegroundColor Yellow }
function Indir([string]$url, [string]$out) {
    # curl.exe Windows 10'dan beri yerleşik; büyük dosyada Invoke-WebRequest'ten çok hızlı, kaldığı yerden sürer
    for ($i = 0; $i -lt 5; $i++) {
        & curl.exe -L --fail --retry 3 -C - -o $out $url
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 2
    }
    throw "İndirilemedi: $url (curl çıkış kodu $LASTEXITCODE). İnternet bağlantını kontrol edip yeniden çalıştır."
}

if ($env:OS -ne "Windows_NT") { throw "Dikte yalnız Windows 10/11'de çalışır." }
Write-Host "Dikte kuruluyor. Bu pencereyi kapatma; ilk kurulum internet hızına göre 5-15 dakika sürer." -ForegroundColor White

# --- 1. Kod ---
Adim 1 "Kod"
$burasi = $null
if ($PSScriptRoot) {
    $ust = Split-Path -Parent $PSScriptRoot
    if (Test-Path (Join-Path $ust "server\main.py")) { $burasi = $ust }
}
if (-not $Klasor) { $Klasor = if ($burasi) { $burasi } else { Join-Path $HOME "Dikte" } }
New-Item -ItemType Directory -Force $Klasor | Out-Null
$Klasor = (Resolve-Path $Klasor).Path
if ($burasi -and ((Resolve-Path $burasi).Path -eq $Klasor)) {
    Tamam "depodaki kod kullanılıyor: $Klasor"
} else {
    $tmp = Join-Path $env:TEMP ("dikte-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force $tmp | Out-Null
    $zip = Join-Path $tmp "dikte.zip"
    Indir "https://github.com/$Repo/archive/refs/heads/main.zip" $zip
    Expand-Archive -Path $zip -DestinationPath $tmp -Force
    $src = Get-ChildItem $tmp -Directory | Select-Object -First 1
    $rc = @($src.FullName, $Klasor, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
    if (Test-Path (Join-Path $Klasor "config.toml")) { $rc += @("/XF", "config.toml") }   # güncellemede ayarların korunur
    robocopy @rc | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Dosyalar kopyalanamadı (robocopy $LASTEXITCODE)" }
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    Tamam "kod indirildi: $Klasor"
}
Set-Location $Klasor
New-Item -ItemType Directory -Force (Join-Path $Klasor "bin"), (Join-Path $Klasor "models"), (Join-Path $Klasor "data") | Out-Null

# --- 2. uv + Python bağımlılıkları ---
Adim 2 "Python ortamı (uv)"
$env:Path = "$HOME\.local\bin;$env:Path"
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$HOME\.local\bin;$env:Path"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw "uv kurulamadı. https://docs.astral.sh/uv/ adresinden elle kurup yeniden dene." }
}
& uv sync --no-dev
if ($LASTEXITCODE) { throw "Bağımlılıklar yüklenemedi (uv sync)." }
Tamam "Python ve bağımlılıklar hazır"

# --- 3. ffmpeg ---
Adim 3 "ffmpeg"
$ffmpeg = Join-Path $Klasor "bin\ffmpeg.exe"
if (Test-Path $ffmpeg) { Tamam "zaten var" }
elseif (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Tamam "sistemde var: $((Get-Command ffmpeg).Source)" }
else {
    $tmp = Join-Path $env:TEMP ("dikte-ff-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force $tmp | Out-Null
    Indir "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" (Join-Path $tmp "ff.zip")
    Expand-Archive -Path (Join-Path $tmp "ff.zip") -DestinationPath $tmp -Force
    Copy-Item (Get-ChildItem $tmp -Recurse -Filter ffmpeg.exe | Select-Object -First 1).FullName $ffmpeg
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    Tamam "ffmpeg indirildi"
}

# --- 4. whisper.cpp ---
Adim 4 "Konuşma tanıma motoru (whisper.cpp)"
$gpuAd = ((Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name) -join ", ")
$gucluGpu = $gpuAd -match "NVIDIA|GeForce|Quadro|RTX|GTX|Radeon RX|Radeon Pro|Radeon VII|Arc"
Write-Host "  ekran kartı: $gpuAd"
$exe = Join-Path $Klasor "bin\whisper-server.exe"
$turFile = Join-Path $Klasor "bin\whisper-tur.txt"
function Whisper-Kur([string]$tur) {
    $tmp = Join-Path $env:TEMP ("dikte-w-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force $tmp | Out-Null
    Indir "https://github.com/$Repo/releases/latest/download/whisper-$tur-win-x64.zip" (Join-Path $tmp "w.zip")
    Expand-Archive -Path (Join-Path $tmp "w.zip") -DestinationPath (Join-Path $Klasor "bin") -Force
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    Set-Content -Path $turFile -Value $tur -Encoding ASCII
}
function Whisper-Calisiyor {
    if (-not (Test-Path $exe)) { return $false }
    cmd /c "`"$exe`" --help >nul 2>&1"   # PowerShell 5.1'de stderr yönlendirmesi hata sayılmasın diye cmd üzerinden
    return ($LASTEXITCODE -eq 0)
}
if (-not (Test-Path $exe)) {
    if ($Cpu) { Whisper-Kur "cpu" }
    else {
        Whisper-Kur "vulkan"
        if (-not (Whisper-Calisiyor)) {
            Uyari "Vulkan sürümü bu bilgisayarda açılmadı (ekran kartı sürücüsü eski olabilir); işlemci sürümüne geçiliyor."
            Remove-Item $exe -Force
            Whisper-Kur "cpu"
        }
    }
}
if (-not (Whisper-Calisiyor)) { throw "whisper-server çalışmadı. Microsoft Visual C++ Redistributable (x64) kurulu mu? https://aka.ms/vs/17/release/vc_redist.x64.exe" }
$tur = if (Test-Path $turFile) { (Get-Content $turFile -Raw).Trim() } else { "vulkan" }
Tamam "motor hazır ($tur)"

# --- 5. Model ---
Adim 5 "Model"
if (-not $Model) { $Model = if ($tur -eq "vulkan" -and $gucluGpu) { "large-v3-turbo-q8_0" } else { "large-v3-turbo-q5_0" } }
$modelDosya = Join-Path $Klasor "models\ggml-$Model.bin"
if (-not (Test-Path $modelDosya) -or (Get-Item $modelDosya).Length -lt 50MB) {
    if ($ModelKaynak) { Copy-Item $ModelKaynak $modelDosya -Force }
    else {
        Write-Host "  ggml-$Model.bin indiriliyor (büyük dosya, birkaç dakika sürebilir)"
        Indir "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-$Model.bin" $modelDosya
    }
}
$cfgYol = Join-Path $Klasor "config.toml"
$cfg = [IO.File]::ReadAllText($cfgYol)
$cfg = [regex]::Replace($cfg, 'model = "models/ggml-[^"]+\.bin"', "model = `"models/ggml-$Model.bin`"")
[IO.File]::WriteAllText($cfgYol, $cfg, (New-Object Text.UTF8Encoding($false)))
Tamam "model: $Model ($([math]::Round((Get-Item $modelDosya).Length / 1MB)) MB)"

# --- 6. Güvenlik duvarı ---
Adim 6 "Güvenlik duvarı (telefonun bağlanabilmesi için)"
if ($AtlaGuvenlikDuvari) { Uyari "atlandı (-AtlaGuvenlikDuvari)" }
else {
    Write-Host "  Windows bir izin penceresi açacak: Evet de. Yalnız ev ağında (Özel) 8443 ve 8080 portları açılır."
    try {
        $fw = Join-Path $Klasor "scripts\firewall.ps1"
        Start-Process powershell -Verb RunAs -Wait -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$fw`" -SetPrivate"
        if (Get-NetFirewallRule -DisplayName "Dikte TCP 8443" -ErrorAction SilentlyContinue) { Tamam "portlar açık (Özel ağ)" }
        else { Uyari "kural görünmüyor; telefon bağlanamazsa scripts\firewall.ps1 dosyasını yönetici olarak çalıştır" }
    } catch { Uyari "izin verilmedi; telefon bağlanamazsa kur.cmd'yi yeniden çalıştırıp Evet de" }
}

# --- 7. Kısayollar ---
Adim 7 "Kısayollar"
$sh = New-Object -ComObject WScript.Shell
function Kisayol([string]$yol, [string]$hedefVbs, [string]$aciklama) {
    $l = $sh.CreateShortcut($yol)
    $l.TargetPath = "$env:WINDIR\System32\wscript.exe"
    $l.Arguments = "`"$hedefVbs`""
    $l.WorkingDirectory = $Klasor
    $l.Description = $aciklama
    $l.IconLocation = "$env:WINDIR\System32\shell32.dll,138"
    $l.Save()
}
Kisayol (Join-Path ([Environment]::GetFolderPath("Programs")) "Dikte.lnk") (Join-Path $Klasor "dikte.vbs") "Dikte: sunucuyu başlat ve telefonu bağlama sayfasını aç"
Tamam "Başlat menüsünde 'Dikte'"
if ($AtlaOtomatikBaslat) { Uyari "otomatik başlatma atlandı (-AtlaOtomatikBaslat)" }
else {
    Kisayol (Join-Path ([Environment]::GetFolderPath("Startup")) "Dikte sunucusu.lnk") (Join-Path $Klasor "start-gizli.vbs") "Dikte sunucusu (gizli)"
    Tamam "bilgisayar açılınca gizli başlar"
}

# --- 8. Başlat ---
Adim 8 "Başlat"
if ($Baslatma) { Uyari "başlatılmadı (-Baslatma). Başlatmak için Başlat menüsünden 'Dikte'." ; return }
$pcUrl = "http://127.0.0.1:8080/pc"
$acik = $false
try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 $pcUrl | Out-Null; $acik = $true } catch {}
if (-not $acik) {
    Start-Process "$env:WINDIR\System32\wscript.exe" -ArgumentList "`"$(Join-Path $Klasor 'start-gizli.vbs')`""
    Write-Host "  sunucu açılıyor (model ekran kartına yükleniyor, ilk seferde 1 dakikayı bulabilir)"
    for ($i = 0; $i -lt 90 -and -not $acik; $i++) {
        Start-Sleep -Seconds 2
        try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 $pcUrl | Out-Null; $acik = $true } catch {}
    }
}
if (-not $acik) {
    $log = Join-Path $Klasor "data\dikte-sunucu.log"
    Uyari "sunucu 3 dakikada açılmadı. Günlüğün son satırları:"
    if (Test-Path $log) { Get-Content $log -Tail 25 }
    throw "Sunucu başlamadı. Ayrıntı: $log"
}
Start-Process $pcUrl
Write-Host ""
Write-Host "Dikte hazır." -ForegroundColor Green
Write-Host "Tarayıcıda açılan sayfadaki 3 QR kodu sırayla telefonla okut (telefon aynı Wi-Fi'da olmalı)."
Write-Host "Sayfayı sonra yeniden açmak için Başlat menüsünde 'Dikte'."
Write-Host "Kurulum klasörü: $Klasor"
