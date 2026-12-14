# CSMod 1.9.0

**Optimize et ve başlat** ile önerilen ayarları ilk kullanımda onaylayın. Seçimler hatırlanırsa aynı ayarlarla sonraki başlatma tek tık sürer. Yanındaki ayar düğmesiyle otomatik işlemleri değiştirebilirsiniz. **Profille başlat** yalnızca profilinizi uygular.

Otomatik mod mevcut bağlantıyı ölçer ve uygunsa WARP ile karşılaştırır. Rota geçişi interneti kısa süre kesebilir. Prizde uygun güç planını seçer, CS2 ve bazı arka plan uygulamalarının önceliğini ayarlar. NVIDIA canlılığı için profil tercihi yoksa oyun odaktayken %75 dener. Askıya alma, hizmet durdurma ve çözünürlük değişimi yalnızca profilde seçilmişse uygulanır. Ekran değişiminde güvenlik onayı korunur.

Oturum sona erdiğinde geçici değişiklikler geri alınır. Otomatik mod profil dosyasını güncellemez, FPS testi çalıştırmaz ve kalıcı ağ kartı veya oyun yapılandırması yazmaz.

PresentMon 2.6.1’in gerçek CSV çıktısındaki küçük harfle başlayan kare süresi sütunu artık desteklenir. Eski kayıtlar aynı hesaplama yöntemiyle okunur.

**Oturum → Ölçümler → Kayıt iznini sına** ile PresentMon kayıt iznini oyunu açmadan kontrol edebilirsiniz. Bir saniyelik deneme CSMod üzerinde çalışır ve hesap izinlerini değiştirmez. Ekran kurtarma zamanlayıcısı yalnızca kendisini başlatan ekran değişikliğini geri alır.

**Başlangıç** — ZIP paketini açıp CSMod.exe dosyasını çalıştırın. Ana ekranda profilinizi seçip Sistem ve profil düğmesiyle etkilerini inceleyin. Yalnızca istediğiniz değişiklikleri açın. Kaydet düğmesi yerel profili günceller. Ağ kartı, Autoexec ve CS2 grafik değişiklikleri kendi onay adımlarıyla kalıcı olarak uygulanır.

## 1.8 kullanım kılavuzu

- **Ağ ve rota** sekmelerinde bağlantı testleri, WARP karşılaştırması ve fiziksel kart seçenekleri ayrı görünür. Teknik açıklamalar için işaretçiyi ayarın üzerinde tutun.
- **Performans → İşlemci ve güç** bölümünde CPU 0 ve diğer mantıksal işlemcileri CS2 için kapatabilirsiniz. İşaretli işlemciler devre dışı kalır. En az biri açık kalmalıdır. Mevcut işlemci izinleri genişletilmez. 64 üzerinde mantıksal işlemcili sistemlerde özel maske uygulanmaz.
- **CS2 grafikleri → Autoexec** ile FPS sınırı, eşleştirme pingi ve telemetri seçeneklerini düzenleyin. Dosyanın tamamını önizleyin. Kayıt tüm Steam hesaplarının ortak oyun kurulumuna yazılır. CSMod yalnız işaretli bölümünü yönetir. Son yedeğe dön işlemi önceki dosyayı geri getirir. Önceden dosya yoksa sadece CSMod’un oluşturduğu ve sonradan değiştirilmemiş dosya kaldırılır. Bir komutu dosyadan çıkarmak oyunun kaydettiği değeri kendiliğinden sıfırlamaz.
- **Oturum → Ölçümler** bölümünden isteğe bağlı işlemci, bellek ve 3D motor takibini açabilirsiniz. En yoğun mantıksal işlemci sistem genelini gösterir. CPU ve 3D motoru verileri CS2 işlemine aittir. Yoğunluk tek başına darboğaz tanısı vermez.
- **Raporlar → A/B deneyi** ile CPU 0 veya önceliği karşılaştırın. PresentMon’u Ölçümler sekmesinden yükleyin. Canlı kayıt için Windows izni gerekir. Her koşuyu aynı haritada ve aynı etiketle başlatın. Gecikme süresinde sahneyi hazırlayın. Oyun kapanınca ölçüm kaydedilir. Üç çiftin sırası AB, BA, AB’dir. Kesintili ve uyumsuz kayıtlar sayılmaz. Geçerli altı koşudan sonra A veya B ayarını elle kaydedebilirsiniz. Yeni seri için farklı bir etiket kullanın.


## Ekran, uygulama ve profil yönetimi

**Genel bakış → Sistem ve profil** bilgisayarın ekranlarını, güç planını, Windows tercihlerini ve profil etkilerini gösterir. Açılır listeden kayıtlı bir profil seçerek farkları inceleyebilirsiniz. Windows kayıt defterindeki tercihler sürücünün etkin çalışma durumunu garanti etmez.

**Ekran ve renk** bölümünde hedef monitörü seçin. Her profil için ayrı hedef ve renk belirlenebilir. Renk takibi açıksa CS2 başka ekrana taşındığında önceki ekran ilk değerine döner. Oyun ön planda değilken diğer pencereler hedef alınmaz. Alt+Tab sırasında Windows modunu geri alma isteğe bağlıdır. Bu özellik yalnız CSMod üzerinden onaylanan mod için çalışır. Kablo veya ekran değişiminde hedefi yeniden seçin.

**Performans → EXE ekle** ile kendi uygulamalarınızı tam dosya yoluna göre seçebilirsiniz. Oyun başlatılırken normal ve normal üstü önceliğe sahip eşleşmelerin önceliği düşürülür. Özel uygulamaların yolları dışa aktarılan profilde yer almaz. CPU kullanımı bir saniyelik ölçümle tüm mantıksal işlemcilere göre gösterilir.

**Raporlar** bölümünde CPU 0 önerisi üçer koşunun değişkenliğini de kontrol eder. Fark %1 düşük FPS dalgalanmasını aşmıyorsa veya FPS, %1 düşük ya da P99 aralığı ortancanın %10’unu aşıyorsa öneri verilmez.


## Ağ kartı ve MTU

**Ağ ve rota → Kartları tara** ile fiziksel kartları okuyun. Interrupt Moderation, EEE, Advanced EEE ve RSS için sürücüden doğrulanabilen açık veya kapalı değerler gösterilir. Okunamayan özellikler değiştirilemez. Tarama ve MTU testi yönetici izni istemez.

**Aç / Kapat** kalıcı bir Windows ayarı değiştirir. Yönetici izni gerekir. Ağ bağlantısı kesilebilir. Uzak bağlantı, maç veya dosya aktarımı sırasında kullanmayın. İlk değeri CSMod kart ve özellik başına ayrı bir dosyaya kaydeder. Oyun kapanınca bu ayarlar değişmez. **Kartları tara → Geri yükle** ile ilgili özelliği geri alın. Doğrulama başarısızsa tekrar tarayın. Kayıtlar %LOCALAPPDATA%/CSMod/nic-*.json dosyalarındadır. Yedekleri silmeyin. Bir seferde tek ayar deneyin.

**MTU ölç** seçili Steam bölgesine parçalanması yasaklanmış IPv4 paketleri gönderir. Zaman aşımında daha düşük bir MTU varsaymaz. Sonuç o rotaya ve test anına özeldir. Test en fazla 9000 baytı ve yerel bağlantının MTU sınırını dener. Windows ayarını değiştirmez.

Tarayıcılar, toplantı, eşitleme ve oyun istemcileri için öncelik azaltma listesi genişletildi. Yeni seçimler varsayılan olarak kapalıdır.


## Yük altında gecikme ve güç planı

**Ağ ve rota → Yük testi** ile bir Steam bölgesi ve yön başına 16, 64 veya 256 MiB seçin. Başlamadan önce diğer indirmeleri durdurun. Test başlangıç, indirme ve yükleme sırasında aynı adrese ICMP yanıtlarını karşılaştırır. [Cloudflare test uçlarına](https://github.com/cloudflare/speedtest) HTTPS üzerinden bağlanır. Yüklemede yalnızca rastgele üretilmiş veri gönderilir. Protokol trafiği ayrıca kotaya sayılabilir. İptal, sürmekte olan ağ çağrısının bitmesini bekleyebilir. CS2 algılanırsa test kesilir.

Pozitif fark, yük altında artan medyan gecikmedir. Beşten az yanıt veya %70 altında yanıt oranı yetersiz kabul edilir. Hızlı bağlantıda daha yüksek veri sınırı gerekebilir. Tek bağlantı hattı dolduramayabilir. Bu ölçüm kesin bufferbloat tanısı vermez. Son tamamlanan sonuç yerel loadtest.txt dosyasında saklanır.

**Performans → Oyun sırasında Windows güç planı** yalnızca bilgisayarda bulunan planları listeler. Mevcut planı koru varsayılan seçenektir. CSMod ile başlatırken seçtiğiniz plan uygulanır. Oyun sırasında dışarıdan seçilen başka bir plan korunur. İçe aktarılan profillerde güç planını yeniden seçin.


## Ağ ve arka plan

**Performans** sayfasında desteklenen açık uygulamaları ve toplam çalışma kümelerini görebilirsiniz. Öncelik azaltma ve askıya alma aynı uygulama için birbirini dışlar. Askıya alma yalnız CSMod üzerinden başlatırken o anda açık olan seçili süreçleri duraklatır. Görüşmeler kopabilir ve indirmeler zaman aşımına uğrayabilir. Bellek serbest kalmaz. Güncelleme veya dosya yazma sırasında kullanmayın. Oyun sonunda ya da başlatma iptal edilince süreçler devam eder. CSMod beklenmedik şekilde kapanırsa oyunu kapatıp CSMod’u açın ve **Geri yükle** seçeneğini kullanın. İçe aktarılan profillerde askıya alma kapalıdır.

**Geçmiş** sayfasında yanıtsız ICMP denemeleri ve ilk bölgeye giden bağdaştırıcının ölçüm sırasındaki ortalama trafiği gösterilir. Bu değerler maç içi paket kaybını veya bağlantının maksimum hızını göstermez. WARP kullanırken sanal bağdaştırıcı görünebilir. Jitter yalnızca art arda alınan yanıtlarla hesaplanır. Eski ölçümlerin kaydedilmiş jitter değerleri değişmez.


Windows 10/11 x64 üzerinde Steam ile CS2 oturumlarını yönetir. Profil düzenleyicisi, ağ ölçümü, işlemci ve ekran ayarları aynı uygulamada bulunur.

## Kullanım

1. ZIP içindeki `CSMod.exe` veya yerel `dist/1.9.0/CSMod.exe` dosyasını açın. Eski sürümleri aynı anda çalıştırmayın. İlk kurulumda donanıma bağlı değişiklikler kapalıdır.
2. Sol taraftan profil seçin veya **Profilleri yönet** ile bir kopya oluşturun. Ayarları düzenleyip kaydedin.
3. **Ping ölç** mevcut bağlantıyı sınar. **Önizle** yapılacak değişiklikleri gösterir. **CS2’yi başlat** etkin profili uygular ve Steam’e açılış isteği yollar.
4. Oyun açıldığında CSMod bildirim alanında çalışabilir. Çıkıştan sonra varsayılan 10 saniyelik beklemeyi ve geri yüklemeyi tamamlamasına izin verin. Geçmiş sayfasında son ölçümleri ve bu çalıştırmaya ait olayları inceleyin.

### Ağ ve rota

Cloudflare WARP isteğe bağlıdır. Karşılaştırma için uygulamanın kurulu ve WARP modunda olması gerekir. Tünel değişimi tüm bilgisayarı etkiler. Devam eden indirme, görüşme veya uzak bağlantı varsa karşılaştırmayı kapatın. CS2 açıkken rota değiştirilmez. Steam üzerinden doğrudan açılan oyunda yalnız işlemci ve renk ayarları devreye girer.

Sekiz Avrupa noktasına 12’şer IPv4 ICMP isteği gönderilir. Önce Steam SDR adresleri alınır, gerekirse yerleşik adresler kullanılır. Gecikme medyanı, ardışık yanıt farklarının ortalaması ve yanıt sayısı gösterilir. Bu değerler gerçek sunucuyu veya maç pingini garanti etmez. Kararlı iki bölge bulunamazsa otomatik seçim durabilir. Karşılaştırmayı kapatarak mevcut bağlantıda oynayabilirsiniz.

### Performans

CPU 0 seçeneği yalnız CS2 işlemine uygulanır. Etkiyi kendi bilgisayarınızda karşılaştırın. Arka plan listesinde seçilen uygulamaların önceliği geçici olarak düşürülür. Uygulamalar zorla kapatılmaz. Yalnız hizmet seçimi için yönetici yetkisi gerekir. Başlangıç türleri değişmez. Seçili bir öğeye erişilemezse oturum günlüğünü kontrol edin.

### CS2 grafikleri

Steam’e giriş yapın ve oyunu kapatın. **CS2 grafikleri** etkin hesabın `cs2_video.txt` dosyasını okur. Yalnız mevcut ve desteklenen alanlar gösterilir. Yeni profillerde Windows çözünürlüğü, yenileme hızı, desteklenen NVIDIA renk değeri ve bulunabilirse CS2 ping sınırı cihazdan alınır. Önceden kaydedilmiş tercihler korunur.

**Yan ekrana geçince küçültmeyi önle** seçeneğini **Açık** yapıp **CS2’ye uygula** düğmesini kullanın. Bu seçenek `setting.fullscreen_min_on_focus_loss` değerini 0 yapar. Oyun odağı yine değişir. Ekran modu ve sürücü davranışı etkileyebilir. [Steam topluluk rehberi](https://steamcommunity.com/sharedfiles/filedetails/?id=3735276810) ve [grafik ayarları başvurusu](https://steamcommunity.com/sharedfiles/filedetails/?id=3046217806) teknik ayrıntıları içerir.

Uygulama değişiklikleri onaydan sonra Steam hesabına kalıcı kaydeder. Tüm CSMod profilleri aynı oyun ayarlarını kullanır. **Yeniden oku** kaydedilmemiş değişiklikleri bırakır. **Yedeğe dön** bu hesaba ait son uygulama öncesindeki görüntü dosyasını geri getirir. Kayıt sırasında hesap değişirse veya oyun dosyayı yeniden yazarsa işlemi güncel dosyayla tekrarlayın.

### Ekran ve renk

Digital Vibrance seçilen ekranda desteklenen NVIDIA sürücüsü gerektirir. Sabit masaüstü değeri açıksa örneğin oyun %75 ve masaüstü %50 olur. Kapalıysa oturum öncesi değer kullanılır. Alt+Tab geçişi isteğe bağlıdır. Aynı ayarı yöneten başka bir uygulamayla çakışma yaşanabilir.

Windows ekran modu isteğe bağlıdır. 4:3 için önce oyun içi tam ekranı deneyin. Windows değişikliği ayrıca seçilirse başlatma sırasında 15 saniyelik onay istenir. Windows ekran modu seçimi oyun dosyasını, NVIDIA ölçeklemeyi veya ikinci monitörü değiştirmez.

### Kurtarma

`%LOCALAPPDATA%\CSMod` altında profiller, son 100 ağ ölçümü ve yalnız gerektiğinde açık oturum kaydı bulunur. Yarım kalmış bir işlemde CS2’yi kapatıp **Geri yükle** düğmesine basın. Kayıt dosyasını silmeyin. Hizmet geri yüklemesi gerekiyorsa yönetici olarak yeniden açın. Windows modunu değiştirdiğiniz monitörün bağlı olduğundan emin olun.

## 1.3 ölçüm ve raporlar

**Oturum** bölümünde FPS kaydını ve ağ takibini ayrı ayrı açıp kaydedin. Mevcut profillerin tercihlerinin değişmemesi için ikisi de başlangıçta kapalıdır. Oturum özeti her durumda tutulur. Son 100 kayıt bu bilgisayardaki `%LOCALAPPDATA%\CSMod\reports.json` dosyasındadır. Raporlar uygulama yeniden açıldığında da görünür.

- **FPS** için uygulamadan [PresentMon 2.6.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1) konsol aracını indirin. CSMod SHA-256 özetini denetler. Windows’ta Performance Log Users üyeliği veya yönetici yetkisi gerekir. Araç oyunun işlem kimliğine göre tek bir ölçüm yapar. Gecikme oyun işlemi görüldüğünde başlar. Menüde beklenen süre de dahildir. Aynı haritada aynı rotayı izleyin ve ölçüm sırasında Alt+Tab yapmayın.
- Yetki olmadan **Raporlar → VProf yapıştır** ile CS2 konsolundaki FPS: Avg=…, P1=… satırını veya **CSV / TXT aç** ile daha önce kaydedilmiş sonuçları kullanabilirsiniz. Kopyalanan metinden yalnız sayılar alınır. Dosyada birden çok VProf sonucu varsa sonuncusu okunur.
- **Ağ takibi** seçilen bölgeye belirli aralıklarla bir ICMP isteği gönderir. Oyun açıkken rota değiştirmez. En az 15 ms medyan üstündeki yanıtlar sıçrama sayılır. Yanıtsız ICMP istekleri oyun içi paket kaybı olarak yorumlanmamalıdır.
- **Raporlar** bölümündeki üst ve alt listelerden iki kayıt seçin. Aynı kaynaktan alınmış FPS değerleri karşılaştırılır. FPS verisi yoksa aynı bölgenin ağ ölçümleri karşılaştırılabilir. **Raporu kaydet** seçilen oturumun metin dökümünü oluşturur. Bu döküm yerel işlem bilgileri içerebilir.
- **Test etiketi** ile aynı sahnedeki ölçümleri gruplayın. CPU 0 önerisi, her iki durumda da koşulları eşleşen en az üçer tamamlanmış PresentMon ölçümü ister. Program işlemci ayarını kendiliğinden değiştirmez. İçe aktarılan sonuçlar otomatik öneriye dahil edilmez.

## Arkadaşlarla paylaşım

ZIP paketini açıp CSMod.exe dosyasını çalıştırın. **Profilleri yönet → Dışa aktar** yalnızca profil adını ve seçili tercihleri JSON olarak kaydeder. Steam kimliği, grafik dosyası, ağ geçmişi ve raporlar aktarılmaz. **İçe aktar** sırasında eksik donanım ve araçlar denetlenir. Otomatik oyun algılama kapalı gelir. Paylaşılan profilin hizmet ve uygulama listesini inceleyin.

**Oturum → Güncellemeler → Depoyu ayarla** alanı isteğe bağlıdır. GitHub depo adını kullanıcı/depo şeklinde kaydetmek açılışta sürüm denetimini etkinleştirir. Boş bırakarak kapatabilirsiniz. Son yayımlanmış sürümün v1.3.0 gibi bir etiketi olmalıdır. Gizli depoları GitHub’da oturum açarak kontrol edin. Yeni sürüm bildirilir, kendiliğinden indirilip çalıştırılmaz.

## Geliştirme

Python 3.14 x64 ile Windows’ta test edildi. PowerShell üzerinden proje kökünde çalıştırın.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m csmod.app
.\package.ps1
```
