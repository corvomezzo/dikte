# Dikte

Telefonuna konuş, yazı bilgisayarında imlecin olduğu yere düşsün. Türkçe için ayarlı, konuşma tanıma tamamen senin bilgisayarında çalışır, sesin internete çıkmaz.

Telefon: iPhone ya da Android. Bilgisayar: Windows 10/11.

## Ne yapar

- **Dikte.** Telefonda konuşursun, metin bilgisayarda o an açık olan pencereye yazılır: Word, WhatsApp Web, ChatGPT, Claude Code, VS Code, e-posta, ne açıksa. Konuşurken yazı telefonda canlı akar.
- **Canlı mikrofon.** Telefon, bilgisayarın mikrofonu olur. Zoom, Meet, Discord, sesli komut alan her uygulama telefonunu mikrofon olarak duyar. Açınca ekranda sesinle titreşen altın bir küre çıkar.
- **Fotoğraf ve dosya gönder.** Telefondan çektiğin fotoğrafı, ekran görüntüsünü, videoyu ya da herhangi bir dosyayı bilgisayardaki pencereye yapıştırır (yapay zeka sohbetine ekran görüntüsü atmak için birebir).
- **Ses olarak gönder.** İstersen diktenin yazısı yerine ses kaydının kendisi gider.
- **Geri al, otomatik Enter, PC'ye yaz kapalıyken kutuda biriktirme.**
- **Temizle / Kısalt (isteğe bağlı).** Ücretsiz Gemini anahtarı eklersen "ııı, şey" gibi dolguları siler ya da metni kısaltır. Anahtarsız da her şey çalışır.
- **Hızlı.** Ekran kartı (NVIDIA, AMD, Intel) varsa 10 saniyelik konuşma yaklaşık 1 saniyede yazıya döner. Ekran kartı yoksa işlemciyle çalışır, konuşma süresi kadar bekletir.

## Kurulum, en kolay yol: yapay zekana kurdur

ChatGPT, Claude, Gemini ya da Claude Code, Codex, Cursor gibi bir yapay zeka ajanı kullanıyorsan şu mesajı olduğu gibi gönder:

> Şu depodaki Dikte uygulamasını Windows bilgisayarıma ve telefonuma kurmama adım adım yardım et: https://github.com/corvomezzo/dikte
> Önce depodaki KUR.md dosyasını oku, sonra bana tek tek, basit adımlarla göster.

Ajan bilgisayarında komut çalıştırabiliyorsa kurulumu kendisi yapar. ChatGPT gibi sohbet asistanları ise sana her adımda ne yazacağını ve nereye dokunacağını söyler. Onlar için bütün talimatlar [KUR.md](KUR.md) dosyasında.

## Kendin kurmak istersen (3 adım)

**1. Bilgisayarda kurulumu başlat.** Başlat menüsüne `PowerShell` yaz, aç. Şu satırı yapıştır, Enter'a bas:

```powershell
irm https://raw.githubusercontent.com/corvomezzo/dikte/main/kur.ps1 | iex
```

İnternet hızına göre 5-15 dakika sürer, gerekenleri kendisi indirir. Bir ara Windows izin penceresi açılır, **Evet** de (telefonun bilgisayara bağlanabilmesi için güvenlik duvarında iki port açılır, yalnız ev ağında).

Bitince tarayıcıda **"Telefonu bağla"** sayfası açılır. Telefon ve bilgisayar aynı Wi-Fi'da olmalı.

**2. Telefonda sertifikayı kur.** Sayfadaki 1. QR kodu telefon kamerasıyla okut, açılan sayfadaki adımları izle. Bu bir kerelik. Telefonun mikrofonu kullanabilmesi için bilgisayarının ürettiği yerel sertifikaya güvenmesi gerekiyor.

- iPhone: Safari'de "Sertifikayı indir" > Ayarlar > Genel > VPN ve Aygıt Yönetimi > Yükle > Ayarlar > Genel > Hakkında > Sertifika Güven Ayarları > anahtarı aç.
- Android: Chrome'da "Sertifikayı indir" > Ayarlar'da "sertifika" diye arat > CA sertifikası yükle > indirilen dosyayı seç.

**3. Uygulamayı ana ekrana ekle.** 2. QR kodu okut. Açılan sayfada iPhone'da **Paylaş > Ana Ekrana Ekle**, Android'de **⋮ > Ana ekrana ekle**. Artık telefonunda "Dikte" uygulaması var.

Bilgisayar her açıldığında Dikte arka planda kendiliğinden başlar. "Telefonu bağla" sayfasını yeniden açmak için Başlat menüsünde **Dikte**.

## Kullanım

- **Mikrofon düğmesine dokun, konuş, tekrar dokun.** Basılı tutup bırakmak da olur. Metin bilgisayarda imlecin olduğu yere yazılır.
- **PC'ye yaz** kapalıysa metin telefondaki kutuya gelir, düzeltip gönder tuşuyla yollarsın.
- **Otomatik gönder** açıksa yazdıktan sonra Enter'a da basar (sohbet uygulamalarında mesajı gönderir).
- **+** düğmesi: galeri, kamera, dosya, pano.
- **↶** dokun: son dikteyi siler. Basılı tut: o penceredeki bütün dikteleri siler.
- Sağ üstteki **altın mikrofon**: canlı mikrofon (aşağıda).

## Canlı mikrofon (isteğe bağlı)

Windows'ta hazır sanal mikrofon yok, bunun için ücretsiz **VB-CABLE** sürücüsü gerekir. PowerShell'de:

```powershell
powershell -ExecutionPolicy Bypass -File "$HOME\Dikte\scripts\vbcable.ps1"
```

İzin penceresine ve sürücü penceresine **Evet / Yükle** de, sonra bilgisayarı yeniden başlat. Telefonda canlı mikrofonu açınca Windows'un varsayılan mikrofonu kendiliğinden telefona geçer, kapatınca eskisine döner. Toplantı uygulamasında mikrofon olarak **CABLE Output** seçili olmalı (varsayılanı izleyen uygulamalarda bir şey yapman gerekmez). İstersen "Telefonu bağla" sayfasındaki 3. QR ile ayrı bir "Mikrofon" uygulaması da ekleyebilirsin.

## Temizle / Kısalt (isteğe bağlı)

1. https://aistudio.google.com/apikey adresinden ücretsiz bir anahtar al.
2. PowerShell'de şunu çalıştır (`ANAHTARIN` yerine kendi anahtarını yaz):
   ```powershell
   Set-Content "$HOME\Dikte\.env" "GEMINI_API_KEY=ANAHTARIN"
   ```
3. Bilgisayarı yeniden başlat.

Bu modlarda yalnız **yazıya dökülmüş metin** Google'a gider, ses gitmez. Ham modda hiçbir şey dışarı çıkmaz.

## Sorun çözme

| Sorun | Çözüm |
|---|---|
| Telefonda sayfa açılmıyor | Telefon ve bilgisayar aynı Wi-Fi'da mı? Misafir ağı ya da VPN bağlantıyı keser. 2. QR'ın altındaki "Açılmazsa" kodunu dene. |
| "Bağlantı güvenli değil" uyarısı, mikrofon açılmıyor | Sertifika adımı eksik. iPhone'da güven anahtarını (Sertifika Güven Ayarları) açmayı unutma. |
| Hiç bağlanmıyor | Güvenlik duvarı izni verilmemiş olabilir. Kurulum satırını yeniden çalıştır ve izin penceresine Evet de. Ağın "Genel" görünüyorsa kurulum onu "Özel" yapar. |
| Yazı bazı programlara gitmiyor | Yönetici olarak açılmış pencerelere Windows izin vermez. O programı normal aç. |
| Harfler karışık geliyor | O programın adını `config.toml` içindeki `paste_apps` listesine ekle (yapıştırarak yazar). |
| Ekran kartım var ama yavaş | Ekran kartı sürücünü güncelle, kurulum satırını yeniden çalıştır. |
| Başka bir şey | `%USERPROFILE%\Dikte\data\dikte-sunucu.log` dosyasının son satırlarını yapay zekana göster. |

## Güncelleme ve kaldırma

- **Güncellemek için** kurulum satırını yeniden çalıştır. Ayarların, modelin ve telefon kurulumun korunur.
- **Kaldırmak için:** `powershell -ExecutionPolicy Bypass -File "$HOME\Dikte\scripts\kaldir.ps1" -KlasoruSil`. Telefonda ana ekrandaki simgeyi sil, Ayarlar > Genel > VPN ve Aygıt Yönetimi'nden "Dikte Yerel CA" profilini kaldır.

## Nasıl çalışır

```
Telefon (tarayıcı uygulaması)
  └─ HTTPS + erişim anahtarı ─▶ Bilgisayardaki sunucu (Python, :8443)
        ffmpeg → whisper.cpp (Vulkan ekran kartı / işlemci, model ekran kartı belleğinde bekler)
        → Windows SendInput ile odaktaki pencereye yazar
        canlı mikrofon: telefon sesi → VB-CABLE → "CABLE Output" mikrofonu
  HTTP :8080 yalnız kurulum sayfası ve sertifika (anahtar içermez)
```

Kurulumun yaptıkları (ayrıntı `scripts/kurulum.ps1`): kodu `%USERPROFILE%\Dikte` klasörüne indirir, [uv](https://docs.astral.sh/uv/) ile kendi Python'unu kurar (sistemine dokunmaz), ffmpeg'i, whisper.cpp'yi ve Türkçe için en iyi modeli (large-v3-turbo, 0,6-0,9 GB) indirir, güvenlik duvarında 8443 ve 8080'i yalnız Özel ağda açar, Başlangıç'a ve Başlat menüsüne kısayol koyar. Bütün ayarlar `config.toml` içinde. Dil Türkçe ayarlı, `language = "auto"` yaparsan dili kendisi bulur.

## Güvenlik

Bu uygulama, erişim anahtarını bilen bir cihazın bilgisayarında klavye girişi yapmasına izin verir. Anahtar yalnız bilgisayar ekranındaki QR kodda ve `data/token.txt` dosyasında durur. "Telefonu bağla" sayfası yalnız o bilgisayarın kendisinden açılır. Ayrıntı ve yapman gerekenler: [SECURITY.md](SECURITY.md).

## Geliştirme

```powershell
uv sync                      # bağımlılıklar
uv run pytest                # testler (konuşma tanıma, Gemini ve klavye sahte)
start.bat                    # sunucuyu görünür pencerede çalıştır
scripts\build_whispercpp.ps1 # whisper.cpp'yi kendin derlemek istersen (Vulkan SDK, CMake, VS Build Tools)
```

## Lisans

[MIT](LICENSE). Kullanılan açık kaynaklar: [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT, sürüm sayfasındaki derlemeler ondan), [FFmpeg](https://ffmpeg.org/) (kurulumda gyan.dev derlemesi indirilir). VB-CABLE, [VB-Audio](https://vb-audio.com/Cable/)'nun ayrı, ücretsiz (bağış usulü) ürünüdür; depoda yoktur, kurulum betiği üreticinin sitesinden indirir.
