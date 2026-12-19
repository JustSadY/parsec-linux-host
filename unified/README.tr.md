# Parsec ve Moonlight aynı Sunshine yayınını kullanıyor

Bu sürüm CachyOS üzerinde tek bir `parsec-host.service` çalıştırır. Sunshine, ekranı KMS ile yakalar ve NVIDIA NVENC ile tek bir H.264 akışı üretir. İlk bağlantı kodlayıcıyı açar. Son bağlantı kapanınca kodlayıcı durur. Parsec ve Moonlight aynı kodlanmış kareleri alır. İki protokolün kimlik doğrulaması, ses, giriş ve ağ paketleri ayrı kalır. Servisin altında birden fazla işlem görmen normaldir.

## Parsec içinden Sunshine ayarları

Kurulum sırasında Parsec açıksa uygulamadan tamamen çık ve **Parsec Linux Host** uygulamasını yeniden aç. **Settings → Host → Settings section** listesinden bir Sunshine bölümü seç. Örneğin **Sunshine / General** altında Moonlight adını, **Sunshine / NVIDIA NVENC** altında P1–P7 kalite ayarını düzenleyebilirsin. Normal Parsec ayarlarına ve PIN ekranına dönmek için aynı listeden **Parsec Host** seç.

**Otomatik kayıt açık.** Son değişikliğinden yaklaşık bir saniye sonra geçerli değerler `~/.config/sunshine/sunshine.conf` dosyasına yazılır. Pencere normal şekilde kapanırken son düzenlemeler de kaydedilir. Bir alan geçersizse önceki değeri diskte korunur, üstte alanın adıyla bir uyarı görünür. Diğer geçerli değişiklikler kaydedilir.

**Search Sunshine** tüm bölümlerde başlığa, kategoriye veya dosya anahtarına göre arar. Örneğin `nvenc_preset`, `fec` veya `max_bitrate` yaz. Bu sürüm Sunshine v2026.1214.917 listesinden bu kurulumda düzenlenebilen 59 ayarı 10 bölümde gösterir. Windows ve macOS seçenekleri, kapalı web paneli, sistem tepsisi ve ortak H.264 akışıyla uyumsuz seçenekler menü ve arama sonuçlarında görünmez.

| Bölüm | İşlev |
| --- | --- |
| General | Moonlight'ta görünen ad, dil, günlük düzeyi ve başlangıç komutları |
| Input | Kontrolcü, klavye, tuş eşleme, fare, kalem ve dokunma |
| Audio and video | Ses çıkışı, ekran seçimi, bit hızı ve çözünürlük sınırları |
| Network | Adres, portlar, UPnP, şifreleme, zaman aşımı ve paket boyutu |
| Files | Uygulama listesi, günlük, sertifika ve eşleştirme dosyalarının yolları |
| Advanced | FEC, QP, işlemci iş parçacıkları, KMS ve kodlayıcı seçimi |
| NVIDIA NVENC | P1–P7, iki geçişli kodlama, uzamsal AQ, VBV ve CAVLC |
| VA-API, Vulkan, Software | Seçilen kodlayıcıya özgü kalite ve hız ayarları |

### Değişikliklerin uygulanması

- Kayıttan yaklaşık 1,5 saniye sonra Moonlight bileşeni boşsa yenilenir. Bu sırada bilgisayarın Moonlight'ta birkaç saniye çevrimdışı görünmesi normaldir. Parsec yayın servisi çalışmaya devam eder.
- Etkin Moonlight oturumu veya bekleyen PIN isteği varsa Parsec açık kaldığı sürece 5 saniyede bir yeniden dener. Beklerken Parsec'ten çıkarsan kayıt diskte kalır ve Moonlight bileşeni tekrar başladığında yüklenir. Paylaşılan görüntü ayarları bütün yayınlar kapandıktan sonraki ilk bağlantıda devreye girer.
- Dosya başka bir programda değiştirilirse Parsec üzerine yazmaz. Parsec'ten tamamen çıkıp tekrar açarak son sürümü yükle. Son başarılı değişiklikten önceki kopya `~/.config/sunshine/sunshine.conf.before-parsec` içinde saklanır. Bu dosya her yeni kayıtta güncellenir.
- Başlangıç komutları masaüstü kullanıcısı olarak çalışır. Yalnızca güvendiğin uygulamaları ekle.
- Parsec bit hızı Mbps, Sunshine üst sınırı Kbps cinsindendir. Sıfır değerinde Parsec sınırı kullanılır. **Display override** boşsa Parsec’te seçtiğin çıkış izlenir. Otomatik seçim bu sürümde KMS ve NVIDIA NVENC kullanır. VA-API, Vulkan ve yazılım seçenekleri için sistem desteği gerekir. Bunlar bu bilgisayarda uçtan uca sınanmadı.

## Bağlantı

1. Uygulama menüsünden **Parsec Linux Host** aç. Eski bir pencere açıksa önce tamamen kapat. Komut satırından `parsec-linux-host` da çalışır.
2. **Settings → Host** altında **Hosting Enabled** iki protokolü birlikte yönetir. Parsec için mevcut Host hesabın kullanılır. Parsec istemci hesabı ve Host oturumu ayrıdır.
3. Moonlight’ta bilgisayarı seç. Parsec’te **Settings → Host → Moonlight** satırında cihazın adı ve adresi görünür. Doğru cihazı kontrol et, Moonlight’ın gösterdiği dört haneli PIN’i gir ve **Pair device** seç. Tanımadığın istekleri **Reject** ile reddet. İstekler eskiden yeniye, tek tek gösterilir. Bekleyen istek yoksa PIN alanı gizlidir.
4. Moonlight’ta **Desktop** aç. **H.264**, HDR kapalı ve masaüstüyle aynı çözünürlüğü kullan. Bu makinede kurulum sırasında DP-3, 1920×1080, 60 FPS ve 100 Mbps seçiliydi. FPS ve bit hızı ayarları ortaktır. İstemciye özel yeniden boyutlandırma veya ayrı bir bit hızı yoktur. İki istemci aynı masaüstünü kontrol edebilir.

Sunshine yönetim paneli kapalıdır. 47990 üzerinde web arayüzü çalışmaz. Moonlight protokolü cihaz bilgisi ve eşleştirme için 47989 ve 47984, RTSP için 48010 kullanır. Yayında ek UDP trafiği olur. PIN yönetimi yalnızca masaüstü kullanıcısına açık yerel bir Unix soketinden geçer. Önceki eşleşmeler ve Parsec hesap dosyaları korunur. Moonlight için masaüstü kullanıcısının grafik oturumu açık olmalıdır.

## Otomatik kayıttan önceki arayüze dönme

Bu bilgisayarda arayüz güncellemesi sırasında önceki dört dosya `/usr/lib/parsec-sunshine/before-autosave` içinde yedeklendi. Eski düğmeli sürüme dönmek için Parsec uygulamasını kapat, aşağıdaki komutu çalıştır ve **Parsec Linux Host** uygulamasını aç.

```sh
pkexec /usr/bin/bash /usr/lib/parsec-sunshine/update-ui.sh restore
```

Bu işlem yayın servisini yeniden başlatmaz. Kayıtlı ayarlar ve eşleştirmeler korunur. Otomatik kayıt sürümünü tekrar kurmak için paketi açıp `parsec-sunshine-autosave` klasöründe şu komutu çalıştır.

```sh
pkexec /usr/bin/bash "$PWD/install/update-ui.sh" install
```

## Sunshine ayar panelini tamamen geri alma

Bu makinede panel eklenmeden önceki Sunshine motoru ve PIN arayüzü ayrıca yedeklendi. Parsec penceresini kapatıp yayınları bitirdikten sonra çalıştır.

```sh
pkexec /usr/bin/bash /usr/lib/parsec-sunshine/upgrade.sh restore
```

Yedek paket klasöründen paneli geri getirmek için `pkexec /usr/bin/bash "$PWD/install/upgrade.sh" install` kullanılır. Bu işlemler ayar dosyasını değiştirmez.

## Önceki lowlat sürümüne dönme

Parsec penceresini kapat ve aşağıdaki komutu çalıştır. Sistem yetkisi istenir. Servis yeniden başladığı için açık bağlantılar kesilir.

```sh
pkexec /usr/bin/bash /usr/lib/parsec-sunshine/switch.sh restore
```

Bu komut önceki **tek servisli lowlat** motorunu, önceki Parsec arayüzünü ve Sunshine yönetim panelini geri getirir. Başlatıcı bağlantılarını kaldırır ve önceki systemd ayarını geri yükler. Eşleştirmeler ile sonradan kaydettiğin kullanıcı ayarları korunur. Geçiş öncesi Host ayarlarının ayrıca saklanan kopyası `/var/lib/parsec-sunshine/settings.before.json` içindedir. Bağımsız kullanıcı servislerini elle açma.

Sunshine motoruna tekrar geçmek için aynı paketi yeniden derlemen gerekmez.

```sh
pkexec /usr/bin/bash /usr/lib/parsec-sunshine/switch.sh enable
```

## Durumu kontrol etme

```sh
systemctl status parsec-host.service
python3 -I -B /usr/lib/parsec-sunshine/check-ready.py && echo OK
python3 -I -B /usr/lib/parsec-sunshine/check-video.py
python3 -I -B /usr/lib/parsec-sunshine/check-options.py
```

İkinci komut Moonlight keşfini, yerel PIN erişimini ve yönetim panelinin kapalı olduğunu kontrol eder. Üçüncü komut iki yerel bağlantı üzerinden aynı ana kareyi alıp FFmpeg ile çözer. Dördüncü komut uygulanan görüntü profilini kayıtlı değerlerle karşılaştırır. Ekran görüntüsü kaydedilmez. NVIDIA kodlayıcıları boştayken proje dizininde `python3 -I -B unified/check-engine.py` ile tek kodlayıcı kullanımını doğrulayabilirsin.

## Kaynak ve kurulum

Bu yükseltme, Parsec Linux Host 0.4.1 ile önceki `/usr/lib/parsec-moonlight` kurulumuna özeldir. Eski tek servis ayarıyla uyuşmazsa kurulumu durdurur. Paket yöneticisinin dosyaları yerinde kalır. Yeni dosyalar `/usr/lib/parsec-sunshine` altında, iki başlatıcı bağlantısı `/usr/local/bin` altındadır. Parsec Linux Host uygulama menüsü bu başlatıcıyı kullanır. Doğrudan `/usr/bin/parsec-linux-host` çalıştırmak eski arayüzü açar.

`make unified` komutu, Parsec projesinin kendi arayüz derlemesini ve testlerini, lowlat 1d2bb76d ile Sunshine 0ed8e057 kaynaklarına yamaları, CUDA ve Vulkan destekli Sunshine derlemesini ve örnek H.264 karşılaştırmasını çalıştırır. Arch derleme araçları, Rust, CMake, Ninja, CUDA, NVIDIA sürücüsü, DRM, Wayland, X11, FFmpeg ve Sunshine derleme bağımlılıkları gerekir. Kurulum için önceki tek servisin etkin olduğu sistemde `pkexec /usr/bin/bash "$PWD/.cache/unified-sunshine/stage/switch.sh" install` kullanılır. Hazır pakette aynı komutun betik yolu `"$PWD/install/switch.sh"` olur. Aktif Sunshine kurulumunda yeniden kurulum gerekmez.

Sunshine tarafındaki değişiklikler `patches/sunshine-lowlat.patch`, Parsec taşıyıcısı ve ortak kare dağıtımı `patches/0007-moonlight-shared-video.patch` içindedir. Standart Parsec paketinin derlemesi bu yükseltmeden ayrıdır.
