# CSMod 2.1.0 kullanım kılavuzu

Windows 10 veya 11 x64 üzerinde Steam ile CS2 oynuyorsanız [CSMod.exe dosyasını indirin](https://github.com/mhmtakfgl/csmod/releases/latest/download/CSMod.exe) ve çalıştırın. ZIP paketini indirdiyseniz önce arşivi çıkarın.

[Genel bakış](#genel-bakış) · [Ağ ve rota](#ağ-ve-rota) · [Performans](#performans) · [Ekran ve renk](#ekran-ve-renk) · [CS2 grafikleri](#cs2-grafikleri) · [Oturum](#oturum) · [Geçmiş](#geçmiş) · [Raporlar](#raporlar)

Görsellerdeki ayarlar örnektir. Donanımınıza göre seçenekler değişebilir. Tam boy görüntülemek için görsele tıklayın.

## Genel bakış

[![Profil seçimi, oyunu başlatma düğmeleri ve Ping ölç](docs/images/genel.png)](docs/images/genel.png)

1. Sol menüden bir profil seçin. Farklı ayarları denemek için **Profilleri yönet** ile profilinizin bir kopyasını oluşturun.
2. **Sistem ve profil** ile ekranları, güç planını ve seçili profilin etkilerini inceleyin. Listeden başka bir profil seçerek farkları görebilirsiniz.
3. İstediğiniz ayarları düzenleyin. **Kaydet** yerel profili günceller. **Ping ölç** ile maç öncesi bağlantıyı kontrol edin.
4. Aşağıdaki iki seçenekten biriyle oyunu başlatın.

| Düğme | Ne zaman kullanılır? |
| --- | --- |
| **Profille başlat** | Yalnızca kaydettiğiniz ayarları uygulayıp CS2’yi Steam üzerinden açmak istediğinizde. |
| **Optimize et ve başlat** | Bağlantı, güç, işlem önceliği ve renk için otomatik önerileri de kullanmak istediğinizde. İlk açılışta seçimleri onaylayın. Sonraki açılışlar için seçimleri kaydedebilir veya yanındaki ayar düğmesinden değiştirebilirsiniz. |

Otomatik mod bağlantıyı ölçer, uygunsa WARP ile karşılaştırır ve bilgisayar prize bağlıysa uygun güç planını seçer. CS2 ile bazı arka plan uygulamalarının önceliğini ayarlar. Profilde renk tercihi yoksa desteklenen NVIDIA ekranında oyun odaktayken %75 canlılık dener. Askıya alma, hizmet durdurma ve çözünürlük değişimi yalnızca profilde seçilmişse uygulanır. Otomatik mod profilinizi değiştirmez veya kendiliğinden FPS testi başlatmaz.

> **Oyun kapanınca** geçici ayarlar geri alınır. Ağ kartı, CS2 görüntü dosyası ve Autoexec için ayrıca onayladığınız değişiklikler kalıcıdır. Yarım kalan oturumlar için [Kurtarma](#kurtarma) bölümüne bakın.

### Son oyunu değerlendir

CSMod başlatma adımlarını gösterir. Oyun bitince Genel bakış sayfasında seçili profilin son tamamlanan oyununun süresini ve varsa ölçülen FPS değerini görürsünüz. Raporlar bölümünde uygulama ve geri yükleme sonuçlarını kontrol edin.

![Optimizasyon adımları](docs/images/adimlar.png)

Oyun öncesi ICMP testi, Steam aktarma noktalarına veya yedek test adreslerine erişimi ölçer. Maç pingi ayrı bir değerdir. Aynı oturumda başlangıç ve son rota farklıysa düşük yükte iki tarafta da kararlı olan en az iki bölge karşılaştırılır. En hızlı son bölge ve bölge farklarının ortancası gösterilir. Eski sürümlerde ilk üç dakikanın doğrulama kayıtları kullanılır.

FPS tahmini, son 30 günde aynı ayarlarla aynı sahnede tamamlanan üç tutarlı A/B çiftine dayanır. Seçili ayarın ortanca FPS değeri ve diğer seçeneğe göre ortanca yüzde farkı gösterilir. Sonuç yalnızca o ayar ve sahne için geçerlidir.

### Profilleri yönet

Yeni profilde çözünürlük, yenileme hızı, destekleniyorsa NVIDIA renk değeri ve bulunabiliyorsa CS2 ping sınırı cihazdan alınır. Mevcut profil tercihleri korunur.

- **Dışa aktar** profil adını ve seçili tercihleri JSON dosyasına kaydeder. Steam kimliği, özel uygulama yolları, grafik dosyası, ağ geçmişi ve raporlar paylaşılmaz.
- **İçe aktar** eksik donanım ve araçları denetler. Otomatik oyun algılama ve askıya alma kapalı gelir. Güç planını yeniden seçin ve uygulama ile hizmet listelerini gözden geçirin.

## Ağ ve rota

[Bağlantı testleri](#bağlantı-testleri) · [Rota seçimi](#rota-seçimi) · [Ağ kartı](#ağ-kartı)

### Bağlantı testleri

[![Ağ ve rota sekmesinde yük testi ve MTU ölçümü](docs/images/ag.png)](docs/images/ag.png)

**Yük altında gecikme** testi için diğer indirmeleri durdurun. Steam bölgesini ve yön başına 16, 64 veya 256 MiB seçip **Yük testini başlat** düğmesine basın. Test, aynı bölgeye boşta, indirme sırasında ve yükleme sırasında yapılan ping ölçümlerini karşılaştırır.

- Parantez içindeki pozitif fark, medyan gecikmenin kaç milisaniye arttığını gösterir. Beşten az yanıt veya %70’in altında yanıt oranı yetersizdir.
- Tek bağlantı hızlı bir hattı dolduramayabilir. Gerekirse daha yüksek veri sınırı deneyin. Sonuç tek başına ağda kuyruk birikmesini kanıtlamaz.
- Test [Cloudflare](https://github.com/cloudflare/speedtest) üzerinden veri indirir ve rastgele üretilmiş veri yükler. Protokol trafiği de kotaya sayılabilir. CS2 açılırsa test durur. İptal işlemi sürmekte olan isteğin bitmesini bekleyebilir. Son tamamlanan sonuç yerel `loadtest.txt` dosyasına yazılır.

**MTU ölç** seçilen bölgeye parçalanmadan ulaşabilen IPv4 paket boyutunu sınar. Test, yerel MTU sınırını ve 9000 baytı aşmaz. Zaman aşımından daha düşük bir MTU sonucu çıkarılmaz. Ölçüm o anki rotaya aittir ve Windows ayarını değiştirmez.

### Rota seçimi

[![WARP ile otomatik seçim, ping sınırı ve kararlılık ayarları](docs/images/rota.png)](docs/images/rota.png)

**WARP ile otomatik seçim** için Cloudflare WARP kurulu ve WARP modunda olmalıdır. CSMod oyunu başlatmadan önce rotaları karşılaştırır. İki kararlı bölge bulunamazsa seçim durabilir. Bu durumda karşılaştırmayı kapatıp mevcut bağlantıyla oynayabilirsiniz.

> WARP geçişi tüm bilgisayarın bağlantısını kısa süre kesebilir. Görüşme, indirme veya uzak bağlantı sırasında karşılaştırmayı kapatın. CS2 açıkken rota değiştirilmez.

### Ağ kartı

[![Kartları tara düğmesi ve ağ kartı özellikleri](docs/images/kart.png)](docs/images/kart.png)

1. **Kartları tara** ile fiziksel kartı seçin. Sürücünün doğrulayabildiği Interrupt Moderation, EEE, Advanced EEE ve RSS değerleri düzenlenebilir. Açıklamayı görmek için işaretçiyi ayarın üzerinde tutun.
2. **Aç** veya **Kapat** ile tek seferde bir özelliği değiştirin. Tarama ve MTU testi yönetici izni istemez. Değiştirme ve geri yükleme için yönetici izni gerekir.
3. İlk değere dönmek için **Kartları tara** ile aynı kartı bulup ilgili özelliğin **Geri yükle** düğmesine basın. Doğrulama başarısızsa yeniden tarayın.

**Bağlantı kesilebilir.** Maç, dosya aktarımı veya uzak bağlantı sırasında kart ayarını değiştirmeyin. Kart ve özellik bazında tutulan `%LOCALAPPDATA%\CSMod\nic-*.json` yedeklerini silmeyin.

### Bölge analizi

![Bölge karşılaştırması](docs/images/bolge.png)

Son yedi gündeki ölçümlerde bölge seçerek rota başına gecikme, jitter, yanıtsız istekler ve sıçramaları inceleyin. Yüksek trafik altındaki kayıtlar öneriye katılmaz.

## Performans

[İşlemci ve güç](#işlemci-ve-güç) · [Uygulamalar](#uygulamalar) · [Askıya alma](#askıya-alma) · [Hizmetler](#hizmetler)

### İşlemci ve güç

[![CPU 0, işlem önceliği ve Windows güç planı](docs/images/islemci.png)](docs/images/islemci.png)

**İşaretlediğiniz mantıksal işlemciler CS2 için devre dışı kalır.** CPU 0’ı devre dışı bırakmak için CPU 0’ı işaretleyin. En az bir işlemciyi işaretsiz bırakın. CSMod mevcut işlemci izinlerini genişletmez. 64’ten fazla mantıksal işlemcide özel işlemci seçimi uygulanmaz.

**Oyun sırasında Windows güç planı** listesinde bilgisayardaki planlar bulunur. Varsayılan seçim **Mevcut planı koru** seçeneğidir. Başka bir plan seçerseniz CSMod bunu oyun başında uygular. Oyun sırasında elle farklı bir plan seçerseniz çıkışta bu tercihiniz korunur.

### Uygulamalar

[![Çalışan uygulamalar, CPU ve bellek kullanımı ile işlem düğmeleri](docs/images/uygulamalar.png)](docs/images/uygulamalar.png)

*Görseldeki uygulama listesi ve kullanım değerleri örnektir.*

**Performans → Uygulamalar** ekranı desteklenen işlemleri, özel EXE kayıtlarını ve görünür penceresi olan diğer uygun kullanıcı uygulamalarını listeler. Çalışanları, kurallı uygulamaları, korunanları veya önerileri süzün. Bir sütun başlığına tıklayarak sıralayın. Kapalı uygulamalar için ölçüm alanında çizgi görünür.

Bir satır seçip tek bir kural belirleyin ve **Kaydet** düğmesine basın. Eski profil ilk kayıtta yerel CSMod klasörüne yedeklenir.

- **Koru** otomatik optimizasyon dahil uygulamaya müdahaleyi engeller. TeamSpeak, Steam, CS2 ve tanınan kritik bileşenler sürekli korunur.
- **Önceliği düşür** işlemci önceliğini oyun süresince azaltır. Özel uygulamalar tam dosya yoluyla eşleştirilir.
- **Askıya al** uygun uygulamaları oyun boyunca duraklatır.
- **Başlarken kapat** her başlatmada yeniden onay ister. Hayır derseniz oyun kapatma isteği gönderilmeden açılır. İptal tüm başlatmayı durdurur.
- **Sıfırla** seçili uygulamanın kuralını ve aynı adlı özel EXE kayıtlarını kaldırır. Otomatik modun önerilerini de engellemek için **Koru** seçin.

Tablo görünürken yaklaşık üç saniyede bir yenilenir. G/Ç işlem okuma ve yazma hızıdır. TCP açık bağlantı sayısıdır. İndirme ve yükleme hızları Windows ETW ile uygulama başına TCP ve UDP trafiğini toplar. Yerel trafik de sayılabilir. Paket içeriği kaydedilmez. Ölçüm yoksa — görünür. Erişim engellenirse EXE sürümünde **Yönetici olarak yeniden aç** seçeneğini kullanabilirsiniz. Yük önerileri otomatik değişiklik yapmaz.

Yeni işlem takibi varsayılan olarak kapalıdır. Açarsanız CSMod ile başlattığınız oyun sırasında altı saniyede bir yeni işlemler kontrol edilir. Yalnızca öncelik ve askıya alma kuralları uygulanır. Tepsiden devam ettirme o oturumda yeni askıya almaları da durdurur.

**Şimdi kapat** onayınızla uygulamanın açık pencerelerine normal kapatma isteği gönderir. Uygulama kaydetme onayı isteyebilir veya tepsiye küçülebilir. CSMod işlemi zorla sonlandırmaz ve oyun sonunda tekrar açmaz.

Açık uygulamaların bellek ve işlemci kullanımını inceleyin. CPU yüzdesi bir saniyelik ölçümü tüm mantıksal işlemcilere göre gösterir. **EXE ekle** ile tam dosya yolunu seçin. CSMod eşleşen uygulamaları açık tutar ve normal veya normal üstü önceliklerini geçici olarak düşürür.

### Askıya alma

[![Oyun boyunca duraklatılabilecek uygulamalar](docs/images/askiya-alma.png)](docs/images/askiya-alma.png)

Aynı uygulama için öncelik düşürme veya askıya almadan birini seçin. Askıya alma, CSMod ile başlatılan CS2 algılandığında açık olan seçili işlemleri duraklatır. Oyun bitince işlemler devam eder. Daha erken devam etmek için sistem tepsisindeki CSMod simgesine sağ tıklayıp **Askıdaki uygulamaları devam ettir** seçeneğini kullanın. Bu işlem yalnızca CSMod’un bu oturumda duraklattığı işlemleri kapsar.

**Askıya alma belleği boşaltmaz.** Görüşmeler kopabilir, indirmeler zaman aşımına uğrayabilir. Dosya yazan veya güncellenen uygulamaları duraklatmayın.

### Hizmetler

[![Geçici olarak durdurulabilecek Windows hizmetleri](docs/images/hizmetler.png)](docs/images/hizmetler.png)

Seçili hizmetleri geçici olarak durdurmak için yönetici izni gerekir. Başlangıç türleri değişmez. Bir hizmete erişilemezse **Geçmiş → Oturum günlüğü** bölümünü kontrol edin.

### Windows ve GPU

![Sistem denetimleri](docs/images/sistem.png)

**Kontrol et** ile sistem durumunu inceleyin. Windows ayarlarına kısayolları kullanabilirsiniz. Hızlı çekirdek tercihleri, prizde çekirdek park etme ve USB güç tasarrufu seçenekleri ile desteklenen NVIDIA CS2 profilinin güç tercihi isteğe bağlıdır. Güç tüketimini ve sıcaklığı izleyin.

## Ekran ve renk

[![Hedef ekran, NVIDIA canlılığı, çözünürlük ve yenileme hızı](docs/images/ekran.png)](docs/images/ekran.png)

**Hedef ekranı** her profil için ayrı seçebilirsiniz. Monitörü veya kabloyu değiştirirseniz seçimi yenileyin.

**NVIDIA Digital Vibrance** desteklenen bir NVIDIA sürücüsü gerektirir. Sabit masaüstü değeriyle örneğin oyunda %75, masaüstünde %50 kullanabilirsiniz. Sabit değer kapalıysa önceki renk değeri geri gelir. Renk takibi açıkken oyunu başka monitöre taşırsanız önceki ekran özgün rengine döner. Aynı ayarı yöneten başka bir uygulama çakışmaya yol açabilir.

**Windows ekran modu** isteğe bağlıdır. 4:3 çözünürlük istiyorsanız önce oyun içi tam ekranı deneyin. Windows modunu da değiştirirseniz açılışta görüntüyü 15 saniye içinde onaylayın. Bu işlem oyun dosyasını, NVIDIA ölçeklemesini veya ikinci monitörü değiştirmez. Alt+Tab sırasında modu geri alma seçeneği yalnızca CSMod üzerinden onaylanan değişikliklerde çalışır.

## CS2 grafikleri

[![Autoexec düğmesi, oyun ekranı ve grafik kalitesi seçenekleri](docs/images/grafikler.png)](docs/images/grafikler.png)

Steam’e giriş yapın ve CS2’yi kapatın. Hangi dosyayı değiştirdiğinize dikkat edin.

| Ayar | Kapsam | Geri alma |
| --- | --- | --- |
| Görüntü (`cs2_video.txt`) | Etkin Steam hesabındaki tüm CSMod profilleri | **Yedeğe dön** önceki görüntü dosyasının tamamını geri getirir. |
| **Autoexec** (`autoexec.cfg`) | Aynı oyun kurulumunu kullanan tüm Steam hesapları | **Son yedeğe dön** önceki dosyayı geri getirir. |

### Görüntü ayarları

Mevcut dosyada desteklenen alanları düzenleyip **CS2’ye uygula** ile onaylayın. **Yeniden oku** kaydedilmemiş düzenlemeleri bırakır. Hesap değişirse veya oyun dosyayı yeniden yazarsa güncel dosyayı tekrar okuyun.

İkinci monitöre geçerken oyunun küçülmesini önlemek için **Yan ekrana geçince küçültmeyi önle → Açık** seçimini uygulayın. Bu işlem `setting.fullscreen_min_on_focus_loss` değerini 0 yapar. Pencere odağı yine değişir. Sonuç ekran moduna ve sürücüye bağlıdır.

### Autoexec

[![FPS sınırı, eşleştirme pingi ve dosya önizlemesi](docs/images/autoexec.png)](docs/images/autoexec.png)

FPS sınırı, eşleştirme pingi ve telemetri seçeneklerini düzenleyin. Kaydetmeden önce dosyanın tamamını önizleyin. CSMod yalnızca işaretlediği bölümü yönetir. Bir komutu kaldırmak oyunun kaydettiği değeri sıfırlamaz. Önceden dosya yoksa geri alma işlemi yalnızca CSMod’un oluşturduğu ve sonradan değiştirilmemiş dosyayı kaldırır.

## Oturum

[Başlatma](#başlatma) · [Ölçümler](#ölçümler) · [Güncellemeler](#güncellemeler)

### Başlatma

[![Steam oyun algılama, kapanış gecikmesi ve kurtarma](docs/images/baslatma.png)](docs/images/baslatma.png)

- **Steam’den açılan CS2’yi takip et** açıkken CSMod yalnızca renk ve işlemci ayarlarını uygular. Windows ekran modu ve bağlantı değişmez.
- **Oyun açıldığında tepsiye küçült** seçeneğiyle pencereyi gizleyebilirsiniz. Geri dönmek için bildirim alanındaki CSMod simgesine tıklayın.
- **Başlatma zaman aşımı** içinde oyun algılanmazsa değişiklikler geri alınır. **Kapanış gecikmesi** kısa yeniden başlatmalarda profili açık tutar. Çıkışta varsayılan 10 saniyelik bekleme ve geri yükleme tamamlanana kadar CSMod’u açık bırakın.

#### Kurtarma

CSMod beklenmedik şekilde kapanırsa yardımcı işlem geçici ayarları geri yüklemeyi dener. Sonraki açılışta bekleyen işlemler kontrol edilir. Eski sürüme dönmeden önce profil yedeğinizi saklayın.

Oturum yarım kaldıysa CS2’yi kapatın, değişiklik yapılan monitörün bağlı olduğunu kontrol edin ve CSMod’u yeniden açın. Hizmetleri geri yüklemek gerekiyorsa yönetici olarak çalıştırın. Sol menüdeki **Geri yükle** düğmesine basın. `%LOCALAPPDATA%\CSMod` içindeki açık oturum kaydını silmeyin.

### Ölçümler

[![Donanım takibi, PresentMon izin testi ve oyun sırasında ağ takibi](docs/images/olcumler.png)](docs/images/olcumler.png)

Oturum özeti her zaman tutulur. İhtiyacınız olan ölçümleri ayrı ayrı açıp kaydedin. FPS ve ağ takibi varsayılan olarak kapalıdır.

| Ölçüm | Nasıl okunur? |
| --- | --- |
| Donanım takibi | Oyun ön plandayken yaklaşık iki saniyede bir örnek alınır. CPU ve 3D motoru CS2’ye, en yoğun mantıksal işlemci tüm sisteme aittir. Yüksek kullanım tek başına darboğazı göstermez. |
| Kare hızı | PresentMon, CS2 işlemine ait tek bir kayıt alır. Gecikme süresi oyun algılandığında başlar ve menüde geçen süreyi de kapsar. |
| Ağ takibi | Seçili bölgeye düzenli ICMP isteği gönderilir. Medyanın en az 15 ms üzerindeki yanıtlar sıçrama sayılır. |

**Canlı FPS kaydı için** uygulamadan [PresentMon 2.6.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1) aracını indirin. CSMod dosyanın SHA-256 özetini denetler. Windows’ta Performance Log Users üyeliği veya yönetici izni gerekir. **Kayıt iznini sına** oyunu açmadan bir saniyelik deneme yapar ve izinlerinizi değiştirmez. Canlı kayıt alamıyorsanız [Raporlar](#raporlar) üzerinden mevcut sonuçları içe aktarabilirsiniz.

### Güncellemeler

[![GitHub deposunu ayarlama ve sürümü denetleme](docs/images/guncellemeler.png)](docs/images/guncellemeler.png)

CSMod.exe açılışta varsayılan olarak `mhmtakfgl/csmod` deposundaki son kararlı sürümü denetler. **Güncellemeleri denetle** ile istediğiniz zaman yeniden kontrol edebilirsiniz.

1. Yeni sürüm bildirildiğinde onaylayın veya daha sonra **Güncelle ve yeniden başlat** düğmesine basın. Önce CS2’yi kapatın ve bekleyen değişiklikleri kaydedin.
2. CSMod, EXE’yi GitHub’dan indirir ve dosya boyutuyla SHA-256 değerini GitHub sürüm bilgileriyle karşılaştırır. Doğrulama başarısız olursa kurulum yapılmaz.
3. Uygulama aynı klasörde yeniden açılır. Eski sürüm `.bak` uzantısıyla saklanır. Gerekirse CSMod’u kapatıp yedeği farklı bir adla `.exe` olarak yeniden adlandırın. Klasöre yazma izniniz yoksa **GitHub’da aç** üzerinden yeni EXE’yi elle indirin.

**Depoyu ayarla** alanını boş kaydederek denetimi kapatabilirsiniz. Başka depolar yalnızca sürüm bildirimi sağlar. Önceden kapatılmış denetimi etkinleştirmek için `mhmtakfgl/csmod` yazın.

## Geçmiş

[![Ölçüm seçimi ve oturum günlüğünün ilk kullanımdaki görünümü](docs/images/gecmis.png)](docs/images/gecmis.png)

Üst listeden son 100 ağ ölçümünden birini seçin. **Oturum günlüğü** bu çalıştırmada yapılan işlemleri ve hataları gösterir.

**Ping ölç** sekiz Avrupa noktasına 12’şer IPv4 ICMP isteği gönderir. Önce Steam SDR adresleri, gerekirse yerleşik adresler kullanılır. Sonuçlar maç sunucusunu veya maçtaki gecikmeyi garanti etmez.

- **Medyan** yanıt sürelerinin ortanca değeridir. **Jitter** art arda alınan yanıtlar arasındaki farkların ortalamasıdır.
- **Yanıtsız** ICMP istekleri maç içi paket kaybını doğrudan göstermez.
- **Mbps** ilk bölgeye ulaşan ağ kartının ölçüm sırasındaki ortalama trafiğidir. Hattın en yüksek hızını göstermez. WARP açıkken sanal kart görünebilir.

## Raporlar

[![Oturum seçimi, sonuçları içe aktarma ve A/B deneyi düğmesi](docs/images/rapor.png)](docs/images/rapor.png)

Son 100 oturum özeti `%LOCALAPPDATA%\CSMod\reports.json` dosyasında tutulur.

### İki oturumu karşılaştırma

PresentMon zaman çizelgesinde işaretçiyi hareket ettirerek kare sürelerini inceleyin. Özet kayıtlarında zaman çizelgesi bulunmayabilir. A/B önerisini altı geçerli koşudan sonra değerlendirin.

1. Üst ve alt listeden birer kayıt seçin. FPS için aynı kaynaktan alınan sonuçları kullanın. FPS verisi yoksa aynı bölgenin ağ ölçümlerini karşılaştırabilirsiniz.
2. Harici sonuçlar için **VProf yapıştır** ile CS2 konsolundaki `FPS: Avg=…, P1=…` satırını kullanın veya **CSV / TXT aç** ile dosya seçin. Yapıştırılan metinden yalnızca sayılar alınır. Birden çok VProf sonucu varsa sonuncusu okunur.
3. **Raporu kaydet** seçili oturumu metin dosyasına aktarır. Paylaşmadan önce yerel işlem bilgilerini kontrol edin.

### A/B deneyi

1. [Canlı FPS kaydını hazırlayın](#ölçümler). **A/B deneyi** ile CPU 0 veya işlem önceliğini seçin.
2. Aynı **Test etiketi** ve haritayla altı ölçüm yapın. Sıra **AB → BA → AB** şeklindedir. Gecikme süresinde aynı sahneyi hazırlayın, aynı rotayı izleyin ve ölçüm sırasında Alt+Tab kullanmayın.
3. Her ölçüm oyun kapanınca kaydedilir. Kesintili veya uyumsuz ölçümler sayılmaz. Altı geçerli ölçümden sonra tercih ettiğiniz ayarı elle kaydedin. Yeni bir seri için etiketi değiştirin.

**CPU 0 önerisi neden görünmüyor?** Her iki ayar için de koşulları eşleşen en az üçer tamamlanmış PresentMon kaydı gerekir. İçe aktarılan sonuçlar sayılmaz. Fark, %1 düşük FPS değerindeki dalgalanmayı aşmıyorsa veya FPS, %1 düşük FPS ya da P99 ölçümlerinin aralığı kendi ortancasının %10’unu geçiyorsa CSMod öneri vermez.

## Geliştirme

Python 3.14 x64 ile Windows’ta test edildi. PowerShell üzerinden proje kökünde çalıştırın.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m csmod.app
.\package.ps1
```
