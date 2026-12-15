<div align="center">

<img src="src/csmod/assets/csmod-logo.png" width="88" alt="CSMod logosu">

# CSMod

**Counter-Strike 2 için Windows profil ve performans yöneticisi**

[**Windows x64 için CSMod.exe indir**](https://github.com/mhmtakfgl/csmod/releases/latest/download/CSMod.exe) · [Sürüm dosyaları ve SHA-256](https://github.com/mhmtakfgl/csmod/releases/latest) · [Kullanım kılavuzu](KILAVUZ.md)

</div>

CSMod ile maçtan önce bölge gecikmelerini ölçebilir, ekran ve güç tercihlerini bir profile kaydedebilir, oyundan sonra iki farklı ayarın kare sürelerini karşılaştırabilirsin.

![Genel bakış ekranında profil, başlatma seçenekleri ve bölge gecikmeleri](docs/images/genel.png)

**2.1.0** ile Genel bakış son oyunun süresini, varsa FPS ölçümünü ve oyun öncesi rota testini gösterir. ICMP değerleri maç pinginden farklı olabilir. Üç tutarlı A/B çifti tamamlandığında aynı sahne için FPS tahmini görünür. Bölge analizi, Windows ve GPU seçenekleri, oturum kurtarma ve kare süresi grafikleri için [kılavuza](KILAVUZ.md) bak.

## İlk maçtan önce

1. Windows x64 bilgisayarında yukarıdaki **CSMod.exe indir** bağlantısını aç. Dosyayı çalıştır. Python kurman gerekmez.
2. **Genel bakış → Sistem ve profil** bölümünde seçili profilin hangi ayarları değiştireceğini incele.
3. Yalnızca kendi seçimlerini uygulamak için **Profille başlat** düğmesine bas. **Optimize et ve başlat** seçeneğiyle otomatik önerileri de inceleyip onaylayabilirsin.

> Oyun kapanınca CSMod geçici değişiklikleri geri alır. Ağ kartı, Autoexec ve CS2 grafik ayarlarında ayrıca onayladığın değişiklikler kalıcıdır. WARP rota değişimi bağlantını kısa süre kesebilir. Rota testini maça girmeden önce yap.

## Maç sırasında arka plan uygulamalarını yönet

**Performans → Uygulamalar** bölümünde bir uygulama seç. CPU, bellek, G/Ç, TCP bağlantı sayısı ve uygulama başına indirme ve yükleme hızlarını karşılaştır. Trafik ölçümü yönetici izni gerektirebilir. **Koru**, **Önceliği düşür**, **Askıya al** veya **Başlarken kapat** seçeneklerinden birini kaydet. Kapatma her başlatmada ayrı onay ister. Askıya alınan uygulamalar oyun bitince devam eder. Daha erken devam ettirmek için sistem tepsisindeki CSMod simgesine sağ tıkla ve **Askıdaki uygulamaları devam ettir** seçeneğini kullan.

[![Çalışan uygulamalar ve oyun için seçilebilen işlemler](docs/images/uygulamalar.png)](KILAVUZ.md#uygulamalar)

*Uygulama listesi ve kaynak kullanımı örnektir.* **Şimdi kapat** onayınla hemen kapatma isteği gönderir. CSMod kapatılan uygulamayı oyun sonunda yeniden açmaz.

## Hangi ayar işine yarıyor?

| Ağ ve rota | Raporlar |
| --- | --- |
| [![Yük altında gecikme ve MTU testleri](docs/images/ag.png)](docs/images/ag.png) | [![Oturum raporu ve A/B deneyi](docs/images/rapor.png)](docs/images/rapor.png) |
| İndirme sırasında ping artıyorsa yük testini çalıştır. WARP kuruluysa mevcut bağlantınla WARP rotasını karşılaştır. | **Oturum → Ölçümler** bölümünden isteğe bağlı PresentMon aracını yükle. Aynı haritada iki işlemci ayarını A/B deneyiyle karşılaştır. |

Sonuçlar donanıma ve bağlantıya göre değişir. CSMod belirli bir FPS artışı veya ping düşüşü garanti etmez.

## Arkadaşlarınla profil paylaş

**Profilleri yönet → Dışa aktar** ile tercihlerini JSON dosyasına kaydet. Arkadaşın **İçe aktar** ile profili açıp kendi ekranına ve uygulamalarına göre düzenleyebilir. Steam kimliği ve oturum raporları paylaşılmaz.

## Güncellemeler ve destek

- CSMod açılışta yeni sürümü denetler. Onay verdiğinde güncellemeyi indirip doğrular ve yeniden başlar. [Güncelleme ayarları](KILAVUZ.md#güncellemeler)
- [Ayrıntılı kılavuzda](KILAVUZ.md) ekran kurtarma, yedeklere dönme ve kaynaktan derleme adımlarını bulabilirsin.
- [Sorun bildirirken](https://github.com/mhmtakfgl/csmod/issues) CSMod sürümünü ve hatayı tekrarlayan adımları yaz. Kişisel bilgileri ve Steam kimliğini gizle.
- [Üçüncü taraf bileşenler ve lisanslar](docs/licenses/NOTICE.txt)
