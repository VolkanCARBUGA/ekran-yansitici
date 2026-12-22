# Ekran Yansıtıcı

[English](README.md) · **Türkçe**

[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-blue)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)](#kurulum)

Android tableti Mac ya da Windows dizüstünüz için dokunmatik bir ek ekran yapar. Ekranı kırık bir dizüstüde ise yerleşik ekranı tablete yansıtır. Tablet USB kablo ya da Wi-Fi ile bağlanır, tablete uygulama kurmak gerekmez: görüntü tarayıcıda açılır.

Ekranı kırık bir MacBook'u kullanmaya devam etmek için yazıldı, sonradan Windows desteği eklendi.

<p align="center">
  <img src="docs/assets/hero.jpg" alt="Masada ekranı kırık bir dizüstü; USB kabloyla bağlı tablet bilgisayarın masaüstünü gösteriyor ve bir parmak tablete dokunuyor" width="880">
  <br>
  <sub>Temsili görsel, Figma'da yapay zekâ ile üretildi.</sub>
</p>

## Ne yapar

- Tablet bağlanınca bilgisayara tablete özel bir ek ekran ekler. Pencereleri harici monitördeki gibi tablete sürükleyebilirsiniz. Ayrıntısı aşağıda.
- Tablet USB ile takılınca `adb reverse` tünelini kurar ve tablette sayfayı kendisi açar.
- Aynı ağdaysanız Wi-Fi üzerinden de bağlanabilirsiniz. Bu durumda 6 haneli bir PIN sorulur.
- Dokunmalar fareye çevrilir:
  - Dokunma → tık
  - Çift dokunma → çift tık
  - Uzun basma → sağ tık
  - Sürükleme → sürükle-bırak
  - İki parmak → yakınlaştırma
- Çizim araçları: çizim programlarına basınçlı kalem, bilgisayar ekranının üstüne çizim ve tablette çizim defteri.
- Servis olarak kurulur. Açılışta başlar, kapanırsa yeniden başlar.

## Ekran modları

Mod, tabletteki **Araçlar** menüsünden ya da `--mode` seçeneğiyle değiştirilir ve kaydedilir.

### Ek ekran (varsayılan)

Tablet bağlanınca bilgisayara tabletin çözünürlüğünde sanal bir monitör eklenir ve tablete bu ekran gönderilir. Dizüstünün kendi ekranı ana ekran olarak kalır. Harici monitör de takılıysa üç ekranınız olur: dizüstü, monitör ve tablet.

- Tablet ilk kez bağlandığında ek ekran ana ekranın sağına yerleştirilir. Yerini Sistem Ayarları → Ekranlar'dan (Windows'ta Ekran ayarları) değiştirebilirsiniz; sistem yeni yerini hatırlar.
- Tablet sayfası 15 saniye bağlı kalmazsa ek ekran kaldırılır ve üstündeki pencereler diğer ekranlara taşınır.
- macOS'ta ek kurulum gerekmez (macOS 11+). Bu özellik macOS'un belgelenmemiş bir arayüzünü kullanır, ileride bir macOS güncellemesi bozabilir. Öyle olursa program yansıtmaya geçer.
- Windows'ta bir sanal ekran sürücüsü gerekir. Kurulumu aşağıda.

### Yansıt (ekranı kırık dizüstü için)

Yerleşik ekran tablete yansıtılır. Kırık ekranda menü çubuğunun ya da yeni açılan pencerelerin kaybolmaması için ana ekran, tablete göre otomatik değişir:

<table>
  <tr>
    <td width="33%"><img src="docs/assets/scenario-tablet.jpg" alt="Kırık dizüstü ve USB ile bağlı, masaüstünü, menü çubuğunu ve dock'u gösteren tablet"></td>
    <td width="33%"><img src="docs/assets/scenario-tablet-monitor.jpg" alt="Kırık dizüstü, dock'lu masaüstünü gösteren tablet ve yalnızca duvar kâğıdı ile bir pencere gösteren monitör"></td>
    <td width="33%"><img src="docs/assets/scenario-monitor.jpg" alt="Kırık dizüstü ve menü çubuğu ile dock'u gösteren monitör; boş tablet standı ve takılı olmayan kablo"></td>
  </tr>
  <tr>
    <td><b>Yalnızca tablet</b><br>Ana ekran: tablet</td>
    <td><b>Tablet ve monitör</b><br>Ana: tablet · 2. ekran: monitör</td>
    <td><b>Yalnızca monitör</b><br>Tek ekran: monitör</td>
  </tr>
</table>

<sub>Temsili görseller, Figma'da yapay zekâ ile üretildi.</sub>

Tablet ya da başka bir Android cihaz bağlı değilken macOS'ta kırık yerleşik ekran harici monitöre yansıtılır; böylece sistem yalnızca monitörü tek ekran olarak görür ve imleç ya da pencereler kırık ekrana kaçmaz. Tablet bağlandığında yansıtma otomatik çözülür: tablet ana ekran, harici monitör ise 2. ekran olur (varsayılan olarak tabletin üstünde). **Sistem Ayarları → Ekranlar** bölümünden monitörün yerini dilediğiniz gibi değiştirebilirsiniz; yaptığınız yerleşim otomatik kaydedilir ve sonraki bağlantılarda korunur. Tablet bağlantısı 4 saniyeden uzun koparsa tekrar tek monitöre geçilir. Bu davranışı `--no-auto-main` ile kapatabilirsiniz.

## Çizim araçları

Tabletteki **Araçlar** menüsünden seçilir:

- **Kalem:** Dokunmalar çizim programlarına (Krita, Photoshop, Affinity vb.) Wacom tableti gibi kalem olarak gider. Tabletin aktif kalemi varsa basınç ve eğim de iletilir. Parmakla çizerken basınç sabittir. Kalem kullanılınca parmak çizmez (avuç içi koruması), iki parmakla yakınlaştırma çalışmaya devam eder. Fare modunda da kalemle dokunursanız kalem olarak gider.
- **Ekrana çiz:** Bilgisayar ekranının üstündeki saydam bir katmana çizersiniz. Çizim hem bilgisayarda hem tablette görünür, sunum yaparken işaretlemek içindir. Üstteki çubuktan renk, kalınlık, geri alma ve temizleme seçilir. ✕ ile çıkınca çizimler silinir.
- **Çizim defteri:** Tablette boş bir sayfa açılır. **Bilgisayara gönder** deyince resim panoya kopyalanır (Cmd+V / Ctrl+V ile yapıştırılır) ve `Resimler/Ekran Yansıtıcı` klasörüne PNG olarak kaydedilir.

## Gereksinimler

- **Bilgisayar:** macOS 12+ veya Windows 10/11
- **Python 3.10+:** Windows'ta kurulum sırasında "Add python.exe to PATH" işaretli olmalı.
- **ADB (yalnızca USB için):**
  - macOS: `brew install android-platform-tools`
  - Windows: [Platform Tools](https://developer.android.com/tools/releases/platform-tools) indirilip PATH'e eklenmeli.
- **Tablet:** Android, Chrome önerilir.

Tableti USB ile kullanacaksanız bir kez USB hata ayıklamayı açmanız gerekir:

1. **Ayarlar → Tablet hakkında** bölümünde **Yapı numarası**na yedi kez dokunun.
2. **Geliştirici seçenekleri** altında **USB hata ayıklama**yı açın.
3. Tableti ilk taktığınızda çıkan izin sorusuna **Her zaman izin ver** deyin.

## Kurulum

```bash
git clone https://github.com/VolkanCARBUGA/ekran-yansitici.git
cd ekran-yansitici
```

Ekran hiç görünmüyorsa bu adımları harici bir monitörle, ekran paylaşımıyla (VNC / Uzak Masaüstü) ya da SSH ile yapabilirsiniz. Bir kez kurduktan sonra servis kendiliğinden başlar.

### macOS

```bash
./OTOMATIK_BASLATMA_KUR.command   # servis olarak kur
./BASLAT.command                  # ya da yalnızca şimdilik çalıştır
```

Kurulum:

- dosyaları `~/Library/Application Support/EkranYansitici` altına kopyalar,
- bir sanal ortam (venv) oluşturur,
- bir LaunchAgent ekler.

İlk çalıştırmada **Sistem Ayarları → Gizlilik ve Güvenlik** altında iki izin vermeniz gerekir:

- **Ekran Kaydı:** Bu izin olmadan görüntü siyah gelir.
- **Erişilebilirlik:** Bu izin olmadan dokunma çalışmaz.

İzin verilecek uygulama, kurulumun sonunda "Çalıştırıcı" olarak yazdırılan `Python.app`'tir. İzinleri verdikten sonra kurulumu bir kez daha çalıştırın.

Kaldırmak için: `./OTOMATIK_BASLATMA_KUR.command --kaldir`

### Windows

`OTOMATIK_BASLATMA_KUR.bat` dosyasını çalıştırın. Yalnızca bu oturum için `BASLAT.bat` yeterlidir.

Kurulum:

- dosyaları `%LOCALAPPDATA%\EkranYansitici` altına kopyalar,
- bir sanal ortam oluşturur,
- Başlangıç klasörüne gizli çalışan bir başlatıcı koyar.

Loglar `%LOCALAPPDATA%\EkranYansitici\logs\server.log` dosyasındadır.

Tableti ek ekran yapmak için Amyuni'nin ücretsiz `usbmmidd_v2` sanal ekran sürücüsü gerekir. Üçüncü taraf bir sürücü olduğu için depoya eklenmedi:

1. `usbmmidd_v2.zip` dosyasını indirip açın.
2. İçindekileri `app\usbmmidd\` klasörüne koyun (`app\usbmmidd\deviceinstaller64.exe` olacak şekilde).
3. `OTOMATIK_BASLATMA_KUR.bat` dosyasını çalıştırın. Sürücü kurulurken yönetici izni istenir.

Sürücü yoksa program yansıtma moduna geçer.

Bilinmesi gereken iki şey:

- **Güvenlik duvarı:** İlk açılışta izin isteyebilir. Wi-Fi için **Özel ağlar**a izin verin; USB bu izin olmadan da çalışır.
- **Yönetici pencereleri:** Windows, normal bir uygulamanın yönetici olarak çalışan pencerelere tıklama göndermesine izin vermez. Bu pencereleri dokunmatikle kullanmanız gerekiyorsa sunucuyu yönetici olarak başlatın.

Kaldırmak için: `OTOMATIK_BASLATMA_KUR.bat --kaldir`

## Kullanım

**USB:** Servis kuruluyken tableti takın. Sayfa birkaç saniye içinde tablette açılır.

**Wi-Fi:** Tablette, sunucunun başlarken yazdırdığı `http://<ip>:8080` adresini açın ve PIN'i girin. Tablet PIN'i hatırlar, bir dahaki sefere sormaz.

Sağ alttaki çubuk (soldaki tutamaçtan istediğiniz yere sürükleyebilirsiniz; menüler ve çizim çubukları da sürüklenir, yerleri hatırlanır):

- **Bağlantı noktası:** USB ya da Wi-Fi ile bağlı olduğunu gösterir. Yeşil bağlı, kırmızı kesik demektir.
- **Kilit (yalnızca USB'de görünür):** Wi-Fi PIN'ini on saniye gösterir.
- **Araçlar:** dokunma modu (fare, kalem, ekrana çiz), ekran modu, çizim defteri ve kablosuz bağlantı.
- **Tam ekran:** tam ekrana geçer ya da çıkar.
- **Yüzde göstergesi:** yakınlaştırmayı sıfırlar.

**USB'den kablosuza geçmek:** Tablet ve bilgisayar aynı Wi-Fi ağındaysa Araçlar → Kablosuz bağlantı → **Kablosuza geç**'e dokunun. Sayfa Wi-Fi adresinden yeniden açılır, PIN kendiliğinden girilir ve kabloyu çıkarabilirsiniz.

## PIN ve güvenlik

Sunucu bütün ağ arayüzlerinde dinler. Bu yüzden Wi-Fi'dan gelen bağlantılar PIN girilene kadar ne görüntü alır ne de dokunma gönderebilir. USB bağlantıları `127.0.0.1` üzerinden geldiği için PIN sorulmaz: tabletin kabloyla takılı olması ve bilgisayara USB hata ayıklama izni vermiş olması gerekir.

- **PIN'in üretilmesi:** İlk çalıştırmada rastgele üretilir ve ayar dosyasına kaydedilir. Servisi yeniden kurmak PIN'i değiştirmez.
  - macOS: `~/.config/ekran-yansitici/ayarlar.json`
  - Windows: `%APPDATA%\EkranYansitici\ayarlar.json`
- **PIN'i görmek:** Ekran kırıkken PIN'i USB'ye bağlı tabletteki kilit düğmesinden ya da log dosyasından görebilirsiniz.
- **Hatırlanması:** Doğru PIN'den sonra tablet bir jeton saklar. `--reset-pin` ile PIN değişince eski jetonlar geçersiz olur.
- **Deneme kilidi:** Aynı IP'den beş yanlış denemede 30 saniye kilit uygulanır. Yanlışlar sürerse süre her seferinde ikiye katlanır, en fazla 15 dakika olur.

PIN yabancıların bağlanmasını engeller, ama bağlantı şifrelenmez (düz HTTP). Halka açık ağlarda USB kullanın.

Bir güvenlik açığı bulursanız lütfen herkese açık bir issue yerine [özel olarak bildirin](https://github.com/VolkanCARBUGA/ekran-yansitici/security/advisories/new).

## Seçenekler

```
python app/server.py [--port 8080] [--monitor 1] [--fps 60] [--quality 78]
                     [--mode extend|mirror] [--no-auto-main]
                     [--pin PIN] [--reset-pin] [--no-pin]
```

| Seçenek | Açıklama |
|---|---|
| `--port` | Port (varsayılan 8080) |
| `--mode` | `extend`: tablet ek ekran olur (varsayılan). `mirror`: yerleşik ekran yansıtılır. Kaydedilir. |
| `--monitor` | Yansıt modunda yansıtılacak ekranın sırası. Yerleşik ekran her zaman 1'dir. |
| `--fps` | Hedef kare hızı (varsayılan 60) |
| `--quality` | JPEG kalitesi, 1–95 (varsayılan 78) |
| `--no-auto-main` | Yansıt modunda ana ekranı otomatik değiştirmez |
| `--pin` | Bu çalıştırma için PIN'i belirler (kaydedilmez). `EKRAN_PIN` ortam değişkeni de olur. |
| `--reset-pin` | Yeni bir PIN üretip kaydeder |
| `--no-pin` | PIN korumasını kapatır. Aynı ağdaki herkes bağlanabilir hale gelir. |

macOS'ta belirli bir Python kullanmak için kurulumu `EKRAN_PYTHON=/yol/python3 ./OTOMATIK_BASLATMA_KUR.command` şeklinde çalıştırın.

## Sorun giderme

| Sorun | Çözüm |
|---|---|
| Görüntü siyah (macOS) | `Python.app`'e Ekran Kaydı izni verip kurulumu yeniden çalıştırın. |
| Görüntü var, dokunma çalışmıyor (macOS) | `Python.app`'e Erişilebilirlik izni verin. |
| Tablet takılınca sayfa açılmıyor | `adb devices` çıktısında cihaz `device` olarak görünmeli. Tablette USB hata ayıklama iznini onaylayın. |
| Logda `ADB: Yok` yazıyor | ADB kurulu değil ya da PATH'te değil. |
| PIN'i bilmiyorum | Tableti USB ile bağlayıp kilit düğmesine dokunun ya da loga bakın. Yeni PIN için bir kez `--reset-pin` ile çalıştırın. |
| Windows'ta tıklamalar kayıyor | Büyük ihtimalle ekran ölçeklemesinden (%125/%150) kaynaklanıyor. Ölçekleme oranınızı yazarak bir issue açın. |
| Ana ekran değişmiyor | Kapak kapalıyken yerleşik ekran görünmez. Logda `Ana ekran →` satırlarına bakın. |
| Ek ekran açılmıyor | Logda `Tablet ek ekranı açıldı` ya da bir uyarı satırı arayın. Windows'ta usbmmidd sürücüsü kurulu olmalı. |
| Ek ekranın yeri yanlış | Sistem Ayarları → Ekranlar'dan (Windows: Ekran ayarları) sürükleyerek düzeltin; yeri hatırlanır. |

**Log dosyaları:**

- macOS: `~/Library/Logs/EkranYansitici/server.log`
- Windows: `%LOCALAPPDATA%\EkranYansitici\logs\server.log`

## Nasıl çalışır

Sunucu (`app/server.py`) tablete gönderilecek ekranı (ek ekran modunda sanal ekranı, yansıt modunda yerleşik ekranı) [mss](https://github.com/BoboTiG/python-mss) ile yakalar, JPEG'e çevirip imleci üstüne çizer ve WebSocket üzerinden tablete gönderir. Tablet görüntüyü bir canvas'a çizer, dokunmaları geri yollar. Sunucu da bunları işletim sisteminin fare olaylarına çevirir.

İşletim sistemine özel kısımlar iki dosyadadır. İkisi de `ctypes` ile yazıldı, derlenmesi gereken bir bağımlılık yok:

- `app/platform_mac.py`: CoreGraphics ile fare ve kalem olayları, ekran listesi, ana ekran değiştirme; `CGVirtualDisplay` ile sanal ek ekran
- `app/platform_win.py`: Aynı işler Win32 ile: `SendInput`, `InjectSyntheticPointerInput` (kalem), `QueryDisplayConfig`, `ChangeDisplaySettingsEx`; usbmmidd ile sanal ek ekran

Diğer dosyalar:

- `app/usb_bridge.py`: ADB'yi izler, tablet takılınca tüneli kurup tarayıcıyı açar.
- `app/pin_auth.py`: PIN, jeton, deneme kilidi ve ayar dosyası.
- `app/ink_overlay.py`: Ekrana çizim katmanı. Pencere ayrı bir süreçte açılır: `ink_overlay_mac.py` (AppKit) ve `ink_overlay_win.py` (tkinter).
- `app/web/`: Tablette açılan arayüz.

## Durum

macOS'ta günlük kullanımda test edildi. Windows desteği yeni ve henüz gerçek donanımda pek denenmedi; Windows'ta ek ekran, kalem ve ekrana çizim hiç denenmedi. Sorun yaşarsanız Windows sürümünüzü, ekran ölçeklemenizi ve `server.log` içeriğini ekleyerek [issue açın](https://github.com/VolkanCARBUGA/ekran-yansitici/issues/new).

Planlananlar:

- Wi-Fi bağlantısını HTTPS ile şifrelemek
- Tablette ekran klavyesi
- Linux desteği

## Katkı

Issue ve pull request'ler açıktır. Platforma özel bir değişiklik yaparsanız iki platform dosyasının aynı fonksiyonları sağlamaya devam etmesi gerekir. Bu fonksiyonların listesi `app/platform_layer.py` dosyasının başında yazılıdır.

Geliştirirken sunucuyu servis yerine `./BASLAT.command` (veya `BASLAT.bat`) ile terminalde çalıştırmak hataları görmeyi kolaylaştırır.

## Lisans

[MIT](LICENSE)
