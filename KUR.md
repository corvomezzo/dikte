# KUR.md: yapay zeka asistanları için kurulum talimatı

Bu dosyayı bir kullanıcı sana (ChatGPT, Claude, Gemini, Claude Code, Codex, Cursor ya da başka bir asistan) Dikte'yi kurması için verdi. Amacın: kullanıcının Windows bilgisayarına ve telefonuna Dikte'yi kurmak ve ilk dikteyi çalışır görmek.

**Dikte nedir:** Telefonda konuşulur, metin Windows bilgisayarda imlecin olduğu yere yazılır. Konuşma tanıma bilgisayarda yerel çalışır (whisper.cpp). Telefon tarafı bir web uygulamasıdır, mağazadan bir şey indirilmez. Ek özellikler: telefonu bilgisayar mikrofonu yapma (VB-CABLE ile), fotoğraf ve dosya gönderme, isteğe bağlı Gemini ile metin temizleme.

## Kullanıcıyla nasıl konuşacaksın

- Türkçe, kısa ve basit konuş. Kullanıcı yazılımcı olmayabilir. Teknik terim gerekiyorsa gündelik karşılığını ver.
- **Her seferinde tek adım** ver, kullanıcının "tamam" ya da bir ekran görüntüsü göndermesini bekle, sonra sıradakine geç. Hepsini bir kerede sıralama.
- Nereye dokunacağını, hangi düğmenin adını göreceğini tam yaz ("Evet'e bas", "Paylaş simgesine dokun, aşağı kaydır, Ana Ekrana Ekle").
- Bir şey ters giderse kullanıcıdan ekran görüntüsü ya da hata metni iste, aşağıdaki "Sorun çözme" bölümüne bak.

## Önce iki şeyi sor

1. "Bilgisayarın Windows mu?" Dikte yalnız Windows 10/11'de çalışır. Mac ya da Linux ise kurulum yapılamaz, bunu nazikçe söyle.
2. "Telefonun iPhone mu, Android mi?" Telefon adımları buna göre değişir.

Ayrıca kontrol et: telefon ve bilgisayar aynı Wi-Fi ağına bağlı olmalı (misafir ağı ya da açık VPN bağlantıyı keser). Bilgisayarda yaklaşık 2 GB boş yer ve internet gerekir.

## Kurulum

### Senaryo A: Bilgisayarda komut çalıştırabiliyorsan (Claude Code, Codex, Cursor gibi ajanlar)

1. Kullanıcıya söyle: "Kurulumu başlatıyorum. Bir ara Windows izin penceresi açılacak, **Evet**'e bas." Bu pencereyi yalnız kullanıcı onaylayabilir.
2. Çalıştır (PowerShell):
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/corvomezzo/dikte/main/kur.ps1 | iex"
   ```
   Depoyu zaten klonladıysan bunun yerine depo klasöründe: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\kurulum.ps1`. Kurulum 5-15 dakika sürer (en büyük parça 0,6-0,9 GB model). Zaman aşımını uzun tut.
3. Doğrula: `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8080/pc` 200 dönmeli. Dönmüyorsa `%USERPROFILE%\Dikte\data\dikte-sunucu.log` dosyasının son satırlarını oku.
4. Kurulum bitince tarayıcıda "Telefonu bağla" sayfası açılır. Açılmadıysa `Start-Process http://127.0.0.1:8080/pc`. Sonra telefon adımlarına geç (aşağıda), kullanıcıya tek tek anlat.

Kurulum seçenekleri (`scripts\kurulum.ps1` parametreleri): `-Klasor <yol>` başka klasöre kurar, `-Cpu` ekran kartını kullanmaz, `-Model <ad>` başka whisper modeli (ör. `small`), `-AtlaGuvenlikDuvari`, `-AtlaOtomatikBaslat`, `-Baslatma`.

### Senaryo B: Sohbet asistanıysan (ChatGPT gibi, kullanıcının bilgisayarına erişimin yok)

Kullanıcıya şu adımları sırayla, tek tek ver:

1. "Klavyende Windows tuşuna bas, `PowerShell` yaz, çıkan **Windows PowerShell**'e tıkla. Mavi ya da siyah bir pencere açılacak."
2. "Şu satırı kopyala, o pencereye sağ tıklayarak yapıştır, Enter'a bas:"
   ```powershell
   irm https://raw.githubusercontent.com/corvomezzo/dikte/main/kur.ps1 | iex
   ```
3. "Kurulum 5-15 dakika sürecek, pencereyi kapatma. Bir ara 'Bu uygulamanın cihazınızda değişiklik yapmasına izin vermek istiyor musunuz?' penceresi çıkacak, **Evet**'e bas."
4. "Bitince pencerede yeşil **Dikte hazır** yazısı çıkacak ve tarayıcıda 'Telefonu bağla' sayfası açılacak. Bana haber ver." Kırmızı yazı çıkarsa son satırlarının ekran görüntüsünü iste.

## Telefon adımları (iki senaryoda da aynı)

"Telefonu bağla" sayfasında üç QR kod var. Kullanıcıya:

**1. QR: sertifika (bir kerelik).** "Telefonunun kamerasıyla 1. QR kodu okut, çıkan bağlantıya dokun."

iPhone (sayfa **Safari**'de açılmalı; başka tarayıcıda açıldıysa bağlantıyı Safari'ye yapıştır):
1. "**Sertifikayı indir**'e dokun. 'Bu web sitesi bir yapılandırma profili indirmeye çalışıyor' çıkarsa **İzin Ver**, sonra **Kapat**."
2. "**Ayarlar > Genel > VPN ve Aygıt Yönetimi**'ne gir, 'Dikte Yerel CA'ya dokun, sağ üstten **Yükle**, şifreni gir, tekrar **Yükle**."
3. "**Ayarlar > Genel > Hakkında**, en alta kaydır, **Sertifika Güven Ayarları**, 'Dikte Yerel CA'nın anahtarını aç, **Devam**." Bu adım en sık unutulan adımdır, mutlaka yaptır.

Android (sayfa **Chrome**'da):
1. "**Sertifikayı indir**'e dokun."
2. "**Ayarlar**'ı aç, üstteki aramaya `sertifika` yaz, **CA sertifikası** (ya da 'Sertifika yükle > CA sertifikası') seçeneğine gir, uyarıda **Yine de yükle**, indirilen `dikte-ca.crt` dosyasını seç." Menü adları markaya göre değişir (Samsung'da: Ayarlar > Güvenlik ve gizlilik > Diğer güvenlik ayarları > Sertifika yükle).

**2. QR: Dikte uygulaması.** "Şimdi 2. QR kodu okut."
- iPhone: "Sayfa açılınca alttaki **Paylaş** simgesine (kare ve yukarı ok) dokun, aşağı kaydır, **Ana Ekrana Ekle**, **Ekle**. Bundan sonra Dikte'yi ana ekrandaki simgeden aç."
- Android: "Sağ üstteki **⋮** menüsü, **Ana ekrana ekle**." Sayfa açılmazsa 2. QR'ın altındaki **"Açılmazsa"** kodunu okut (bazı Android'ler bilgisayar adını çözemez, IP'li adres çalışır).
- Uygulama mikrofon izni isterse **İzin Ver**.

**3. QR: Mikrofon (isteğe bağlı).** Telefonu bilgisayar mikrofonu yapmak isteyen için. Önce VB-CABLE kurulmalı (aşağıda "İsteğe bağlı özellikler").

## İlk deneme (bitti ölçütü)

1. "Bilgisayarda Not Defteri'ni aç, içine bir kez tıkla."
2. "Telefonda Dikte'yi aç, sağ alttaki turuncu mikrofon düğmesine dokun, 'Merhaba, bu bir deneme' de, tekrar dokun."
3. "Yazı Not Defteri'ne geldi mi?" Geldiyse kurulum bitti. Kullanıcıya kısaca kullanımı anlat:
   - **PC'ye yaz** kapalıyken metin telefondaki kutuya gelir, düzeltip gönderilir.
   - **Otomatik gönder** açıkken yazdıktan sonra Enter'a basar (sohbet uygulamalarında mesajı yollar).
   - **+** ile fotoğraf, ekran görüntüsü, dosya gönderilir. **↶** son dikteyi siler.
   - Bilgisayar her açıldığında Dikte arka planda kendiliğinden başlar. QR sayfası için Başlat menüsünde **Dikte**.

## İsteğe bağlı özellikler

**Canlı mikrofon (telefon = bilgisayar mikrofonu).** PowerShell'de:
```powershell
powershell -ExecutionPolicy Bypass -File "$HOME\Dikte\scripts\vbcable.ps1"
```
İki pencere açılır (izin ve sürücü yükleme), ikisine de **Evet / Yükle**. Sonra bilgisayar yeniden başlatılır. Telefonda Dikte'nin sağ üstündeki altın mikrofon düğmesi ya da 3. QR'daki "Mikrofon" uygulaması. Açıkken Windows'un varsayılan mikrofonu "CABLE Output" olur, kapatınca eskisine döner. Toplantı uygulamasında mikrofon seçimi varsa **CABLE Output** seçilir.

**Temizle / Kısalt (Gemini).** https://aistudio.google.com/apikey adresinden ücretsiz anahtar alınır, sonra:
```powershell
Set-Content "$HOME\Dikte\.env" "GEMINI_API_KEY=ANAHTAR"
```
ve bilgisayar yeniden başlatılır. Bu modlarda yalnız yazıya dökülmüş metin Google'a gider, ses gitmez. Anahtarı kullanıcı kendisi yapıştırsın; anahtarı sohbete yazmasını isteme.

## Sorun çözme

| Belirti | Ne yapılır |
|---|---|
| PowerShell'de "running scripts is disabled" | Komutu şöyle çalıştır: `powershell -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/corvomezzo/dikte/main/kur.ps1 \| iex"` |
| Kurulum "İndirilemedi" diye durdu | İnternet bağlantısını kontrol ettir, komutu yeniden çalıştırt; kaldığı yerden devam eder. |
| Kurulum "whisper-server çalışmadı" | Microsoft Visual C++ Redistributable kurdur: https://aka.ms/vs/17/release/vc_redist.x64.exe , sonra kurulumu yeniden çalıştırt. |
| "Sunucu başlamadı" | Pencerede gösterilen günlük satırlarını oku. "address already in use" ise 8443 ya da 8080 portunu başka program kullanıyor: `%USERPROFILE%\Dikte\config.toml` içinde `https_port` ve `http_port` değiştirilir, güvenlik duvarı için `scripts\firewall.ps1` aynı portlarla düzenlenir. |
| Telefonda QR'dan açılan sayfa yüklenmiyor | Aynı Wi-Fi mı? Misafir ağı, VPN, "özel Wi-Fi adresi" gibi ayarlar engelleyebilir. Güvenlik duvarı izni verilmemiş olabilir: kurulumu yeniden çalıştırıp Evet dedir. Android'de "Açılmazsa" kodunu dene. |
| "Bağlantınız gizli değil" ya da mikrofon açılmıyor | Sertifika eksik. iPhone'da Sertifika Güven Ayarları anahtarı açık mı? Android'de CA sertifikası olarak mı yüklendi (VPN/uygulama sertifikası değil)? |
| iPhone'da her açılışta mikrofon izni soruyor | iOS'un ana ekran web uygulamalarına koyduğu bir sınır, normal. |
| Yazı geliyor ama bazı programlara gitmiyor | O program yönetici olarak çalışıyordur; Windows izin vermez. Programı normal aç. |
| Harfler karışık sırayla geliyor | Programın exe adını `config.toml` içindeki `paste_apps` listesine ekle, bilgisayarı yeniden başlat. |
| Yavaş | Ekran kartı yoksa normal (konuşma süresi kadar). Ekran kartı varsa sürücüyü güncelle; `bin\whisper-tur.txt` içinde `cpu` yazıyorsa `bin\whisper-server.exe` silinip kurulum yeniden çalıştırılır. |
| Wi-Fi değişince ya da bilgisayar yeniden başlayınca telefon bağlanamıyor | Uygulama bilgisayar adını (`<ad>.local`) kullanır, genelde kendiliğinden düzelir. Düzelmezse "Telefonu bağla" sayfasından 2. QR'ı yeniden okut. |

Günlük dosyası: `%USERPROFILE%\Dikte\data\dikte-sunucu.log`. Görünür pencerede çalıştırıp hatayı görmek için `%USERPROFILE%\Dikte\start.bat` (önce arka plandaki `python` işlemi Görev Yöneticisi'nden kapatılır).

## Güvenlik kuralları (sen de uy)

- `data\token.txt` ve QR kodlardaki `#t=` ile başlayan erişim anahtarı, bilgisayara klavye girişi yetkisidir. Kullanıcıdan bunu sohbete yazmasını ya da QR sayfasının ekran görüntüsünü paylaşmasını **isteme**. Ajan olarak bu değeri ekrana yazdırma.
- `data\certs\` içindeki anahtarları kopyalama, paylaşma.
- Portları internete açmayı (modemde port yönlendirme) önerme. Dikte yalnız ev ağı içindir.

## Kaldırma

```powershell
powershell -ExecutionPolicy Bypass -File "$HOME\Dikte\scripts\kaldir.ps1" -KlasoruSil
```
Telefonda: ana ekrandaki Dikte simgesini sil. iPhone'da Ayarlar > Genel > VPN ve Aygıt Yönetimi > "Dikte Yerel CA" > Profili Sil. Android'de Ayarlar'da "kullanıcı sertifikaları" diye arat, "Dikte Yerel CA"yı kaldır. VB-CABLE kurulduysa Windows Ayarlar > Uygulamalar'dan kaldırılır.

## Dosya haritası (değişiklik isteyen kullanıcı için)

| Yol | Ne |
|---|---|
| `config.toml` | Bütün ayarlar: portlar, dil, model, yazma biçimi |
| `server/main.py` | Sunucu ve bütün uçlar |
| `server/stt.py` | ffmpeg ve whisper.cpp; Türkçe halüsinasyon süzgeci |
| `server/inject.py` | Windows'ta odaktaki pencereye yazma, yapıştırma, geri alma |
| `server/mic.py`, `server/winaudio.py` | Canlı mikrofon ve varsayılan mikrofon değişimi |
| `server/refine.py` | Gemini ile Temizle / Kısalt |
| `web/index.html` | Telefondaki Dikte uygulaması |
| `web/mic.html`, `web/livemic.js` | Ayrı Mikrofon uygulaması |
| `web/pc.html`, `web/setup.html` | "Telefonu bağla" ve sertifika kurulum sayfaları |
| `scripts/kurulum.ps1` | Kurulum; `kur.ps1` yalnız bunu indirip çalıştırır |
