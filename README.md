# LuxEdge

LuxEdge, monitörün arkasındaki adreslenebilir LED şeritleri ekrandaki renklerle eşleştiren bir Ambilight uygulamasıdır. Bilgisayardaki Python hizmeti seçilen ekranın kenar renklerini hesaplar ve RGB verisini yerel ağ üzerinden Wemos D1 Mini’ye gönderir. Wemos, gelen UDP paketlerine göre LED’leri günceller. Electron arayüzünden ekranı, cihazları ve aydınlatmayı yönetebilirsiniz.

- Her ekran kenarının LED sayısını, parlaklığı ve hedef kare hızını ayarlayın.
- Birden fazla monitöre ve Wemos’a ayrı görev verin. Şerit bazlı görevlerde ekran akışı, sabit renk ve cihaz üzerinde çalışan efektleri bir arada kullanın.
- Tam ekran dışında bir bekleme rengi veya sistemin vurgu rengini gösterin.
- Cihaz bağlantısını, kare hızını, paketleri ve hataları izleyin. Günlük arşivinde arama yapın veya kayıtları TXT olarak alın.

## Masaüstü uygulamasını kurma

Kurulum dosyasını üretmek için [kaynaktan paketleme adımlarını](#kaynak-koddan-çalıştırma-ve-paketleme) izleyin.

### Windows

Windows 10 veya 11 x64 üzerinde `LuxEdge Setup <sürüm>.exe` dosyasını çalıştırın. Kurulumdan sonra Başlat menüsünden **LuxEdge**’i açın. Hazır paket Electron ve Python hizmetini içerir.

### CachyOS ve GNOME Wayland

CachyOS x86_64 üzerinde `.pkg.tar.zst` dosyasını `pacman` ile kurun. Komuttaki yolu indirdiğiniz paketin yoluyla değiştirin.

```bash
sudo pacman -U "/paketin/yolu/luxedge.pkg.tar.zst"
```

LuxEdge’i GNOME uygulama menüsünden ya da terminalde `luxedge` komutuyla açın. Linux sürümü sistemdeki Electron, Python ve PipeWire ile çalışır.

Taşınabilir `.tar.gz` arşivini kullanmak için aşağıdaki [Linux bağımlılıklarını](#cachyos-paketlerini-derleme) kurun, arşivi çıkarın ve çıkan klasörde `./luxedge` çalıştırın.

## Wemos ve LED kurulumu

Bir Wemos D1 Mini (ESP8266), WS2812B veya uyumlu NeoPixel şerit ve şeritler için LED sayısına uygun bir 5 V güç kaynağı gerekir. Wemos, 2,4 GHz Wi-Fi üzerinden yerel ağa bağlanır.

1. Arduino IDE’de ESP8266 kart paketini ve **Adafruit NeoPixel** kütüphanesini kurun. [Wemos kaynak kodunu](wemos_code/wemos_code.ino) açın, D1 Mini kartını ve USB portunu seçip kodu yükleyin.
2. İlk kurulumda Wemos’un açtığı **Wemos_Setup** ağına bağlanın. Kurulum sayfası kendiliğinden açılmazsa tarayıcıda `http://192.168.4.1` adresini açın.
3. Wemos’un kullanacağı Wi-Fi ağını seçin. Bağladığınız her şeridin LED sayısını ve veri pinini girin. **Kaydet ve Bağlan** düğmesine basın.
4. Bilgisayarı Wemos’un bağlı olduğu yerel ağa alın. LuxEdge’de **Wemos → Ana Wemos’u tara** ile cihazı bulun. Cihaz görünmezse aynı sayfadan IP adresini elle girin. Varsayılan LED akış portu UDP `7777`’dir.
5. **Ambilight** sayfasında hedef monitörü seçin ve fiziksel düzene göre üst, alt, sol ve sağ kenarlardaki LED sayılarını girin. Arayüzdeki toplam, Wemos’ta ekran akışı için ayrılan LED sayısıyla eşleşmelidir.

**Ambilight** görevinde Wemos, şeritleri tek bir zincir gibi işler. Monitöre bakarken veri sırası sağ kenarda alttan yukarı, üst kenarda sağdan sola, sol kenarda yukarıdan aşağı ve alt kenarda soldan sağadır.

## Günlük kullanım

### Ekran paylaşımı ve bekleme rengi

Windows’ta LuxEdge ekranı MSS ile yakalar. GNOME Wayland’da ilk açılışta sistemin paylaşım penceresinden kullanacağınız monitörleri seçin. GNOME önceki izni geri yükleyebildiğinde sonraki açılışlarda seçim penceresi atlanır. Paylaşımı iptal ederseniz veya durdurursanız panel açık kalır. Tekrar başlatmak için **Ekran paylaşımını yeniden başlat** düğmesini kullanın. GNOME’un üst çubuğundaki gösterge, ekran paylaşımı etkin olduğu sürece görünür.

**Ambilight → Bekleme modu** bölümündeki **Tam ekran uygulama yokken sabit renk göster** seçeneğiyle ekran akışı ve bekleme rengi arasında geçiş yapabilirsiniz. GNOME’da bu özellik için LuxEdge tam ekran algılama uzantısını etkinleştirin. CachyOS kurulum paketi uzantıyı içerir. Taşınabilir arşivde, çıkan klasörden şu komutu bir kez çalıştırın.

```bash
./luxedge --install-fullscreen-extension
```

GNOME uzantıyı henüz görmüyorsa oturumu kapatıp açın. Ardından LuxEdge’de **Tam ekran algılamasını etkinleştir** düğmesine basın. Desteklenen GNOME Shell sürümleri [uzantı tanımında](scripts/linux/gnome-extension/metadata.json) listelenir.

### Birden fazla cihaz

**Cihazlar → Ağda ara** ile ek Wemos’ları bulun veya IP adreslerini elle girin. Her cihaza **Ambilight** ya da **Şerit bazlı** görevini atayın. Şerit bazlı görevde **Wemos’tan şeritleri al** ile pin ve LED sayılarını aktarın. Ardından her şeride ekran akışı, kapalı, sabit renk veya bir efekt atayın. Cihaz üzerinde çalışan efektler bilgisayar kapalıyken de devam eder.

Cihazları kaydedip **Doğrula** ile ayarlarını kontrol edin, ardından **Çoklu cihaz modu**nu açın. Bu mod kapalıyken LuxEdge yalnızca Ana Wemos’a ekran verisi gönderir.

### Arka planda çalışma ve günlükler

Pencereyi kapattığınızda Ambilight arka planda çalışmaya devam eder. Paneli Windows’ta bildirim alanından, CachyOS’ta uygulamalar menüsünden yeniden açabilirsiniz. LuxEdge’i tamamen kapatmak için Windows’ta tepsi menüsünden çıkın, CachyOS’ta **Sistem → LuxEdge’den çık** seçeneğini kullanın. Oturum açılışında çalışmasını **Sistem → Başlangıç** bölümünden ayarlayın.

**Günlük** ekranında kayıtları kaynağa, cihaza, seviyeye veya tarihe göre filtreleyebilirsiniz. **Arşive göz at** eski kayıtları açar. **İndir** ekrandaki kayıtları TXT olarak kaydeder. **Canlı TXT kaydını başlat** seçilen dosyaya yeni olayları yazar. Bağlantı sorunlarında bu ekrandaki Windows veya Linux ağ tanılamasını kullanın.

Ayarların ve günlüklerin bulunduğu klasör **Sistem** sayfasında gösterilir. Windows’ta varsayılan klasör `%APPDATA%\LuxEdge`, Linux’ta `~/.local/share/LuxEdge`’dir. Linux’ta `XDG_DATA_HOME` tanımlıysa onun altındaki `LuxEdge` klasörü kullanılır.

## Kaynak koddan çalıştırma ve paketleme

```bash
git clone https://github.com/enboz21/luxedge.git
cd luxedge
```

### Windows’ta çalıştırma ve paketleme

Python ve Node.js kurulu bir Windows bilgisayarda, proje klasöründen geliştirme sürümünü açabilirsiniz.

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm start
```

Windows kurulum dosyasını üretmek için `derleyici.bat` dosyasına çift tıklayın veya proje klasöründe `npm run dist` çalıştırın. Betik gerekli bağımlılıkları hazırlar, Python hizmetini güncel kaynaklardan derler ve NSIS kurulum dosyasını `dist/` klasörüne yazar.

### CachyOS paketlerini derleme

CachyOS’ta sistem bağımlılıklarını kurun.

```bash
sudo pacman -S --needed electron43 python python-numpy python-pillow python-gobject \
  iproute2 pipewire wireplumber xdg-desktop-portal xdg-desktop-portal-gnome \
  gstreamer gst-plugins-base gst-plugin-pipewire libadwaita
```

Proje klasöründe istediğiniz paketin komutunu çalıştırın. Her iki çıktı da `dist/` klasörüne yazılır ve dosya adı derlenen sürüme göre belirlenir.

| Komut | Çıktı |
| --- | --- |
| `bash scripts/build-linux.sh --package` | `pacman` ile kurulan CachyOS paketi. Derleme için `makepkg` ve `fakeroot` gerekir. |
| `bash scripts/build-linux.sh` | Açıldığı klasörde `./luxedge` ile çalışan taşınabilir arşiv. |

Taşınabilir arşiv, derlendiği sistem Python’una uygun bytecode içerir. Python uyumsuzluğu bildirirse arşivi hedef sistemde yeniden derleyin.

## Sorun giderme

| Belirti | Kontrol |
| --- | --- |
| Wemos bulunamıyor | Bilgisayar ile Wemos’un aynı yerel ağda olduğunu doğrulayın. Wemos’un IP adresini biliyorsanız **Wemos** sayfasına elle girin. |
| Wemos bağlı ama Ambilight çalışmıyor | Ekran akışına atanmış monitörü, kenar LED sayılarını ve Wemos’taki şerit düzenini kontrol edin. GNOME’da hedef monitörün paylaşımda seçildiğini doğrulayın. |
| Ekran listesi güncel görünmüyor | **Ambilight** sayfasında monitör seçicisinin yanındaki **Güncelle** düğmesine basın. |
| Bağlantı arada kesiliyor | **Günlük** ekranında Wemos olaylarını ve UDP ile HTTP yanıtlarını kontrol edin. Sorunun olduğu saatteki kayıtları dışa aktarabilirsiniz. |

## Proje yapısı

| Konum | Görevi |
| --- | --- |
| [`main.js`](main.js), [`preload.js`](preload.js) ve [`web_ui/`](web_ui/) | Electron uygulaması ve kontrol paneli |
| [`ambilight_pc.py`](ambilight_pc.py), [`frame_processing.py`](frame_processing.py) ve [`wayland_capture.py`](wayland_capture.py) | Ekran yakalama, renk hesabı ve Wemos’a gönderim |
| [`wemos_code/`](wemos_code/) | ESP8266 cihaz yazılımı |
| [`scripts/`](scripts/) ve [`tests/`](tests/) | Derleme, paket doğrulama ve otomatik testler |

Teknik ayrıntılar için [bağlantı durumu](docs/startup-connectivity.md) ve [Windows optimizasyonu](docs/WINDOWS_OPTIMIZATION.md) belgelerine bakın.

## Lisans

LuxEdge, Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0) lisansı altında dağıtılır. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
