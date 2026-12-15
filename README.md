# LuxEdge

LuxEdge, monitörün kenarlarındaki renkleri yerel ağ üzerinden Wemos D1 Mini’ye göndererek LED şeritleri ekranla eşzamanlı aydınlatır. Her Wemos’a ayrı bir monitör ve LED düzeni atayabilir, aynı cihazdaki şeritlerde ekran renklerini ve yerel efektleri birlikte kullanabilirsiniz.

## Güncel sürümler

| Hedef | Sürüm | Dosya |
| --- | --- | --- |
| Windows 10 ve 11 x64 | 1.8.1 | `LuxEdge Setup 1.8.1.exe` |
| Arch Linux ve CachyOS x86_64 | 1.8.1-1 | `luxedge-1.8.1-1-x86_64.pkg.tar.zst` |
| Linux x86_64, GNOME Wayland | 1.8.1 | `LuxEdge-1.8.1-x86_64.AppImage` |
| Wemos D1 Mini, ESP8266 | 1.8.2-lx1 | `LuxEdge-Wemos-D1-mini-1.8.2-lx1.bin` |

Arch paketindeki `-1` paket revizyonudur. Masaüstü uygulaması ve Wemos yazılımı ayrı sürüm numaraları kullanır.

### 1.8.1 ile gelen değişiklikler

- İlk açılışta cihazları **Cihazlar** sayfasından ekleyin. Önceki sürümdeki Ana Wemos kaydı, düzenlenebilir bir cihaz olarak taşınır.
- **Ambilight** sayfasında Wemos seçerek ekran, kenar, parlaklık ve bekleme ayarlarını cihaz başına kaydedin.
- Yeni cihazlarda parlaklık, tam beyazda yaklaşık **1 A** tahmini tüketim hedefiyle başlar. Sabit bekleme renginin başlangıç parlaklığı **%5**’tir.
- Linux tepsi menüsünden kontrol panelini açabilir, uygulamayı yeniden başlatabilir veya kapatabilirsiniz.

Wemos **1.8.2-lx1**, sıkıştırılmış renk paketlerini destekler. Renkleri değişmeyen şeritlerde tekrar yazma işlemini atlar.

## Masaüstü uygulamasını kurma

Sürüm yükseltmeden önce tepsi menüsünden **Çıkış**’ı seçin. Dosyaları kendiniz üretmek için [paketleme adımlarını](#kaynak-koddan-çalıştırma-ve-paketleme) izleyin.

### Windows

`LuxEdge Setup 1.8.1.exe` dosyasını çalıştırın. Kurulumdan sonra Başlat menüsünden **LuxEdge**’i açın. Paket Electron ve Python içerir.

### Arch Linux ve CachyOS

GNOME Wayland oturumunda paketin bulunduğu dizinden kurun.

```bash
sudo pacman -U ./luxedge-1.8.1-1-x86_64.pkg.tar.zst
```

LuxEdge’i uygulama menüsünden veya terminalde `luxedge` komutuyla açın. Paket sistemdeki Electron, Python ve PipeWire ile çalışır.

### Debian 12 ve GNOME Wayland için AppImage

x86_64 AppImage, Electron 43 ve Python 3.11 içerir. Ekran paylaşımı için GNOME Wayland, PipeWire ve GNOME masaüstü portalı gerekir. Debian 12’de eksik bağımlılıkları kurup dosyanın bulunduğu dizinde çalıştırın.

```bash
sudo apt install libgtk-3-0 libnss3 libasound2 libgbm1 libxss1 libdrm2 libxkbcommon0 \
  gstreamer1.0-plugins-base gstreamer1.0-pipewire iproute2 pipewire xdg-desktop-portal-gnome
chmod +x LuxEdge-1.8.1-x86_64.AppImage
./LuxEdge-1.8.1-x86_64.AppImage
```

FUSE kullanılamıyorsa dosyayı `./LuxEdge-1.8.1-x86_64.AppImage --appimage-extract-and-run` ile açabilirsiniz. Otomatik başlatmayı etkinleştirmeden önce dosyayı kalıcı konumuna taşıyın. AppImage, isteğe bağlı GNOME tam ekran algılama uzantısını kurmaz.

## Wemos ve LED kurulumu

Bir Wemos D1 Mini (ESP8266), WS2812B veya uyumlu NeoPixel şerit ve şeritler için LED sayısına uygun bir 5 V güç kaynağı gerekir. Wemos, 2,4 GHz Wi-Fi üzerinden yerel ağa bağlanır.

1. **İlk yükleme** için Arduino IDE’de ESP8266 kart paketini ve **Adafruit NeoPixel** kütüphanesini kurun. [Wemos kaynak kodunu](wemos_code/wemos_code.ino) açın, D1 Mini kartını ve USB portunu seçip kodu yükleyin.
2. İlk kurulumda Wemos’un açtığı **Wemos_Setup** ağına bağlanın. Kurulum sayfası kendiliğinden açılmazsa tarayıcıda `http://192.168.4.1` adresini açın.
3. Wemos’un kullanacağı Wi-Fi ağını seçin. Bağladığınız her şeridin LED sayısını ve veri pinini girin. **Kaydet ve Bağlan** düğmesine basın.
4. Bilgisayarı Wemos’un bağlı olduğu yerel ağa alın. İlk açılışta cihaz listesi boştur. **Cihazlar → Ağda ara** ile bir cihaz seçin veya **Yeni cihaz** ile IP adresini girin. Cihazı adlandırın, **Ambilight** görevini seçip kaydedin. Varsayılan akış portu UDP `7777`’dir.
5. **Ambilight** sayfasındaki **Wemos** listesinden cihazı ve hedef monitörü seçin. Dört kenardaki LED sayılarını girin. Toplam, Wemos’ta ekran akışına ayrılan LED sayısıyla eşleşmelidir. Akım tahmini tam beyazda LED başına 60 mA kabul eder. Parlaklığı kaydırıcıyla değiştirebilirsiniz.

**Kablosuz güncelleme** için **Wemos** sayfasında hedef cihazı seçin. **Firmware güncelleme** bölümünde `LuxEdge-Wemos-D1-mini-1.8.2-lx1.bin` dosyasını seçip **Yükle**’ye basın. Cihaz yeniden bağlandığında sürümü **Cihaz bilgisi** bölümünden kontrol edin.

Windows ve Linux’ta renkler değiştiğinde LuxEdge yeni kareyi hemen gönderir. Aynı renkler sürdüğünde yaklaşık 200 ms’de bir yenileme paketi gönderir. Bu yüzden sabit görüntüde günlükteki paket hızı ekran FPS’inden düşük olabilir.

**Kayıpsız sıkıştırma** için Wemos’a bu depodaki 1.8.2-lx1 firmware’ini yükleyin. LuxEdge, UDP 7777’de cihazın `/status` yanıtında `stream_codec` değeri `lx1` olduğunda sıkıştırmayı otomatik açar. Her paket bağımsızdır. Eski firmware’de veya sıkıştırma kazanç sağlamadığında standart RGB kullanılır.

**Ambilight** görevinde Wemos, şeritleri tek bir zincir gibi işler. Monitöre bakarken veri sırası sağ kenarda alttan yukarı, üst kenarda sağdan sola, sol kenarda yukarıdan aşağı ve alt kenarda soldan sağadır.

## Günlük kullanım

### Ekran paylaşımı ve bekleme rengi

Windows’ta LuxEdge ekranı MSS ile yakalar. GNOME Wayland’da ilk açılışta sistemin paylaşım penceresinden kullanacağınız monitörleri seçin. GNOME önceki izni geri yükleyebildiğinde sonraki açılışlarda seçim penceresi atlanır. Paylaşımı iptal ederseniz veya durdurursanız panel açık kalır. Tekrar başlatmak için **Ekran paylaşımını yeniden başlat** düğmesini kullanın. GNOME’un üst çubuğundaki gösterge, ekran paylaşımı etkin olduğu sürece görünür.

**Ambilight → Bekleme modu** bölümündeki **Tam ekran uygulama yokken sabit renk göster** seçeneğiyle ekran akışı ve bekleme rengi arasında geçiş yapabilirsiniz. GNOME’da bu özellik için LuxEdge tam ekran algılama uzantısını etkinleştirin. CachyOS kurulum paketi uzantıyı içerir.

GNOME uzantıyı henüz görmüyorsa oturumu kapatıp açın. Ardından LuxEdge’de **Tam ekran algılamasını etkinleştir** düğmesine basın. Desteklenen GNOME Shell sürümleri [uzantı tanımında](scripts/linux/gnome-extension/metadata.json) listelenir.

### Birden fazla cihaz

**Cihazlar → Ağda ara** ile ek Wemos’ları bulun veya IP adreslerini elle girin. Her cihaza **Ambilight** ya da **Şerit bazlı** görevini atayın. Şerit bazlı görevde **Wemos’tan şeritleri al** ile pin ve LED sayılarını aktarın. Ardından her şeride ekran akışı, kapalı, sabit renk veya bir efekt atayın. Cihaz üzerinde çalışan efektler bilgisayar kapalıyken de devam eder.

**Doğrula** ile LED sayılarını kontrol edin. Etkin ve doğrulanmış cihazlar birlikte çalışır. Monitör, kenar düzeni, parlaklık ve bekleme rengi seçili Wemos’a kaydedilir. Hedef kare hızı tüm cihazlar için ortaktır.

### Arka planda çalışma ve günlükler

Pencereyi kapattığınızda Ambilight arka planda çalışır. Windows ve Linux’ta tepsi menüsünden paneli açabilir, yeniden başlatabilir veya çıkabilirsiniz. GNOME’da simgeyi görmek için AppIndicator desteği gerekir. Uygulamalar menüsünden paneli yeniden açabilir ve **Sistem → LuxEdge’den çık** ile kapatabilirsiniz. Oturum açılışında çalışmasını **Sistem → Başlangıç** bölümünden ayarlayın.

**Günlük** ekranında kayıtları kaynağa, cihaza, seviyeye veya tarihe göre filtreleyebilirsiniz. **Arşive göz at** eski kayıtları açar. **İndir** ekrandaki kayıtları TXT olarak kaydeder. **Canlı TXT kaydını başlat** seçilen dosyaya yeni olayları yazar. Bağlantı sorunlarında bu ekrandaki Windows veya Linux ağ tanılamasını kullanın.

Ayarların ve günlüklerin bulunduğu klasör **Sistem** sayfasında gösterilir. Windows’ta varsayılan klasör `%APPDATA%\LuxEdge`, Linux’ta `~/.local/share/LuxEdge`’dir. Linux’ta `XDG_DATA_HOME` tanımlıysa onun altındaki `LuxEdge` klasörü kullanılır.

## Electron ve Python

LuxEdge, Python modüllerini Electron’un **LuxEdge Backend** yardımcı sürecinde çalıştırır. Windows paketi ve AppImage CPython kütüphanesini içerir. CachyOS paketi sistemdeki `libpython3.so` kütüphanesini kullanır. Ayrı bir Python uygulaması başlatılmaz. Görev Yöneticisi’nin ayrıntılarında Electron’un arayüz, GPU ve hizmet süreçleri ayrı PID’lerle görünebilir.

## Kaynak koddan çalıştırma ve paketleme

Masaüstü paketleri `dist/` dizinine yazılır. Wemos yazılımını [Arduino projesinden](wemos_code/wemos_code.ino) ayrı derleyin. Arduino IDE’de D1 Mini kartını seçip **Derlenmiş ikiliyi dışa aktar** komutuyla `.bin` dosyasını oluşturabilirsiniz.

```bash
git clone https://github.com/enboz21/luxedge.git
cd luxedge
```

### Windows’ta çalıştırma ve paketleme

64 bit CPython ve Node.js kurulu bir Windows bilgisayarda, proje klasöründen geliştirme sürümünü açabilirsiniz.

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm start
```

Windows kurulum dosyasını üretmek için `derleyici.bat` dosyasına çift tıklayın veya proje klasöründe `npm run dist` çalıştırın. Betik gerekli bağımlılıkları hazırlar, Python hizmetini güncel kaynaklardan derler ve NSIS kurulum dosyasını `dist/` klasörüne yazar.

### Arch Linux ve CachyOS paketini derleme

CachyOS’ta sistem bağımlılıklarını kurun.

```bash
sudo pacman -S --needed electron43 python python-numpy python-pillow python-gobject \
  iproute2 pipewire wireplumber xdg-desktop-portal xdg-desktop-portal-gnome \
  gstreamer gst-plugins-base gst-plugin-pipewire libadwaita nodejs npm
npm ci --ignore-scripts
```

Proje klasöründe `bash scripts/build-linux.sh` çalıştırın. Betik `makepkg` ve `fakeroot` kullanarak kurulabilir `.pkg.tar.zst` paketini `dist/` klasörüne yazar.

### AppImage derleme

Linux x86_64 üzerinde Docker, Node.js, npm, Python 3, curl ve unzip gerekir. Proje dizininde çalıştırın. Derlemede Debian 12 tabanlı bir konteyner kullanılır. Çıktı `dist/` dizinine yazılır.

```bash
npm ci --ignore-scripts
mkdir -p build
curl -fL https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage -o build/appimagetool
curl -fL https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64 -o build/runtime-x86_64
chmod +x build/appimagetool
bash scripts/build-linux.sh --appimage
```

## Sorun giderme

| Belirti | Kontrol |
| --- | --- |
| Işıklar iki renk arasında gidip geliyor | Eski LuxEdge oturumunu tepsi menüsünden kapatın. Aynı Wemos’a tek uygulama örneğinin veri gönderdiğini kontrol edin. |
| Wemos bulunamıyor | Bilgisayar ile Wemos’un aynı yerel ağda olduğunu doğrulayın. Wemos’un IP adresini biliyorsanız **Cihazlar → Yeni cihaz** bölümüne elle girin. |
| Wemos bağlı ama Ambilight çalışmıyor | Ekran akışına atanmış monitörü, kenar LED sayılarını ve Wemos’taki şerit düzenini kontrol edin. GNOME’da hedef monitörün paylaşımda seçildiğini doğrulayın. |
| Ekran listesi güncel görünmüyor | **Ambilight** sayfasında monitör seçicisinin yanındaki **Güncelle** düğmesine basın. |
| Bağlantı arada kesiliyor | **Günlük** ekranında Wemos olaylarını ve UDP ile HTTP yanıtlarını kontrol edin. Sorunun olduğu saatteki kayıtları dışa aktarabilirsiniz. |

## Proje yapısı

| Konum | Görevi |
| --- | --- |
| [`main.js`](main.js), [`preload.js`](preload.js) ve [`web_ui/`](web_ui/) | Electron uygulaması ve kontrol paneli |
| [`ambilight_pc.py`](ambilight_pc.py), [`frame_processing.py`](frame_processing.py) ve [`wayland_capture.py`](wayland_capture.py) | Ekran yakalama, renk hesabı ve Wemos’a gönderim |
| [`backend_host.js`](backend_host.js) ve [`led_stream.py`](led_stream.py) | Python çalışma ortamı ve UDP renk paketleri |
| [`wemos_code/`](wemos_code/) | ESP8266 cihaz yazılımı |
| [`scripts/`](scripts/) ve [`tests/`](tests/) | Derleme, paket doğrulama ve otomatik testler |

Teknik ayrıntılar için [bağlantı durumu](docs/startup-connectivity.md) ve [Windows optimizasyonu](docs/WINDOWS_OPTIMIZATION.md) belgelerine bakın.

## Lisans

LuxEdge, Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0) lisansı altında dağıtılır. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
