# TenderAI fizibilite araştırması — 8 Aralık 2026

## Karar: KOŞULLU GO

Ders projesi olarak iyi bir aday; 27 Aralık için **sınırlı kapsamlı bir prototip** önerilir. Karar üç koşula bağlı: (1) geliştirme bilgisayarında TED araması çalışmalı; (2) en az 30–40 sayfa anlamlı, yeniden kullanılabilir ihale dokümanı bulunmalı; (3) küçük generative model üzerinde gerçek fine-tuning ön deneyi yapılmalı. Bu üçünün hiçbiri bu araştırmada tamamlanmadı. 100 ilan, 10 ayrıntılı ihale belgesi ve beş belgelik gerçek simülasyon hedefleri karşılanmadı. Bu sebeple tarihsel fırsat hesabının pratikte çalıştığı henüz doğrulanmış değil.

## Araştırma ve doğrulama sınırları

Hocanın 12 sayfalık Generative AI – Final Project PDF'i incelendi. Web üzerinden ürün ve resmî kaynaklar incelendi; örnek bir TED ilanı ve Türkiye'de bir teknik şartname okundu. Çalışma ortamında TED API isteği DNS hatasıyla başarısız oldu; HTTP yanıtı veya API sonuçları alınamadı. Mevcut PDF'ler yerel olarak indirilemedi. Rakip yazılımlarına giriş yapılmadı; beyan edilen özelliklerin çalıştığı bağımsız test edilmedi. Bazı web kaynakları hızla değişebilir. Bu, kapsamlı pazar taraması veya patentlerin hukuki incelemesi değildir.

## Fikir ve özgünlük

İhale bulma, firmaya eşleştirme, tek ihalede eksik tespiti ve risk/karar desteği özgün değil. GetBidRadar ürün sayfasında şirketin sertifika, deneyim ve finansmanıyla şartnameyi karşılaştırdığını, ISO 27001 eksikliği örneğini ve kanıta dayalı karar önerisini anlatıyor [1]. İhaleZeka ilan şartlarını firmayla karşılaştırmayı, eksik/bilinmiyor ayrımını ve eksiklik için ortak önerisini anlatıyor [2]. TenderWolf uygunluk, teslim kapasitesi ve istek boyutlarını; tarihsel kazananları ve rakipleri analiz ettiğini anlatıyor [3]. İhaleOn geçmiş sonuçlar ve iş ortaklığı adayları sunuyor [4]. BidPilot GitHub açıklaması TED, RAG, uygunluk motoru ve kapasite eksikliği analizi kombinasyonunu tanımlıyor [5]. İşlevler ürün beyanıdır.

Aranan daha dar fark: **belgelerle kanıtlanmış geçmiş ihale kümesi üzerinde bir veya birden çok şirket yatırımı için karşıolgusal analiz**: hangi *ilave* ihaleler, hangi eksikliklerle ve hangi kanıtlara dayanarak potansiyel erişilebilir olurdu? Bu tam kombinasyonu taranan kaynaklarda doğrulamadık; bu başka yerde bulunmadığının veya patentlenebilir olduğunun kanıtı değildir. Google Patents'teki CN121786192A doküman analizi ve sertifika eşlemesini anlatan patent başvurusudur; TenderGrowth yatırım simülasyonunun aynısı olduğu söylenemez ve koruma kapsamı hukuken değerlendirilmemiştir [6]. Karşılaştırma CSV'sinde bilinmeyenler ayrıca gösterilir.

Farklılaştırma önerisi: tek ülke/dil/ihale türüyle başla; şart ve eşdeğer kanıtı parça, sayfa ve lot düzeyinde sakla; bilinmeyenleri ayır; kullanıcıya varsayımları düzenlet; birleşik yatırımların çifte sayımını engelle; mevcut gereksinimleri tarihsel fırsat potansiyeli olarak göster. Varsayımsal senaryo, geçmişte gerçekten teklif verilip verilmediğini veya gelecekte kazanılacağını göstermez. Sertifika yerine eşdeğer kanıt, konsorsiyum, tarihsel geçerlilik ve ilan düzeltmeleri gerçek sonuçları değiştirebilir.

## TED verisi: ilan ve şartname farklıdır

Resmî TED Search API dokümantasyonu sayfa başına 250 ilan, sayfalama modunda sorgu başına 15.000 ilan ve sayfa başına 10.000 alan sınırını belirtir; iteration/scroll modu sonuçları belirteçle sayfalar [7]. Search API kimlik anahtarları olmadan kullanılabilir [8]. Dakikalık istek sınırını ve uygulanabilir lisans koşullarını doğrulayamadık; resmi kaynakları yeniden kontrol edin [9]. Her ilanın tüm değer, kazanan, seçim kriteri veya dil alanını içerdiği varsayılmamalı; ilan türüne ve yayınlanan veriye bağlıdır. PDF/HTML/XML bağlantıları genellikle ilanı sunar; bağımsız şartnameye ulaşmak ayrı bir portala bağlı olabilir. API üzerinden 100 ilan çekilmedi.

Somut örnek: TED 839629-2025, İrlanda, siber güvenlik çözümü. İlan ISO 27001 standartlarına **çözümün uyumunu** istiyor; bu, tek başına firmanın ISO 27001 sertifikasını zorunlu kılmaz. Yaklaşık değer 7 milyon avro, süre 7 yıl; seçim kriterinde yıllık ortalama ciro adı var ama ilanda eşik gösterilmiyor. Şartname adresi İrlanda eTenders üzerindedir [10]. Bu ilandan 'ISO sertifikası alırsak ihaleye gireriz' sonucu çıkarmak hatalıdır. İlanın ayrıntılı dokümanının erişimi burada doğrulanmadı.

Türkiye'deki İTO RPA teknik şartnamesi [11], örneğin sayfa 7'de sınırsız kullanıcı/lisans kurulum taahhüdü, bulut mimarisi ve AI entegrasyonu gibi şartlar içerir. Bu bir TED AB ilanıyla eşleştirilmedi; alternatif alan örneğidir. Sayfa 7 şartlar gösterilerek okundu; belgenin tamamı proje için 30–40 sayfayı karşıladı olarak sayılmamalı. Envantere iki örnek kaydedildi, belge dosyası indirilmedi.

## Growth karar motoru

Her lot için gereksinimin türü, zorunluluğu, kapsamı, alternatifleri, tarih ve kaynağı; şirket kanıtının geçerlilik dönemi saklanır. Üç durum: karşılandı, karşılanmadı, bilinmiyor. Tek bir bilinen zorunlu şart karşılanmıyorsa 'en az bir engel var'; hiçbir engel olmasa bile zorunlu koşulların en az biri bilinmiyorsa 'incelenmeli'; sadece tüm zorunlu şartların kapsamı ve her birinin karşılanması kanıtlanmışsa 'doğrulanmış koşullara göre uygun'. İlan değil lot/sözleşme düzeyi değerlendirilir. Bilinmeyen belge veya eksik kapsam bu son durumu engeller. A veya B gibi eşdeğer kanıtlar OR, birden fazla zorunlu şart AND ile temsil edilir; kaynak ve tarih yoksa UNKNOWN.

Her senaryo için aynı adaylar üzerinde motoru yeniden çalıştır. `potansiyel ek` = senaryo altında daha iyi duruma geçen **benzersiz** lot kümesi; 'bilinmiyor → incelenmeli' değişimi 'kesin uygunluk' diye sayılmaz. Gereksinim verilerinin tamlığı ve bilinmeyen sayısı gösterilmeli. 3 profil/6 senaryo ve bunlara ait gerçek veriye dayalı sayılar bu çalışmada üretilmedi; mevcut belgeler bunun için yeterli değil. İş planı TENDER_GROWTH_SIMULATION.md'de.

## TenderCash

TED örneğinde süre ve tahmini toplam değer görüldü; ödeme takvimi, personel ücretleri, banka teminat maliyeti, hizmet cezaları ve altyapı maliyetleri ilandan doğrulanmadı. Finansal simülasyon için sözleşme, takvim ve şirket girdileri gerekir; ilan değeri gelir garantisi değildir. Sadece birim test için tamamen temsili senaryo: başlangıç ayı çıkış 100.000 €, ay 1–3 her ay 40.000 € çıkış, ay 3'te 180.000 € tahsilat. Açılış nakdi sıfırsa ay sonu bakiyeler −100.000, −140.000, −180.000, −40.000 €; tahsilat ay 3 masrafıyla aynı anda gerçekleşirse tepe finansman ihtiyacı ay sonunda 180.000 €, önce masraf sonra ödeme ise gün içi 220.000 € olabilir. Bu rakamların hiçbirinin gerçek TED ilanıyla ilgisi yoktur. Teminatın nakit bloke tutarı/faiz ve KDV örneğe dahil değildir. MVP'den çıkar.

## Maliyet ve riskler

Açık modeller ve yerel SQLite/Chroma lisanslı kullanım koşulları kontrol edilerek düşük maliyetle kullanılabilir, fakat elektrik/hesaplama, veri hazırlama ve insan doğrulaması bedelsiz değildir. İş gücü tahmini, ekip kapasitesi, RTX 4060 VRAM miktarı, eğitim süresi ve gerçek ücretler ölçülmedi. Model belleği dizi uzunluğu, batch, context ve sürüme göre değişir; 1,5B 4-bit LoRA bir başlangıç hipotezidir, başarı garantisi değildir. Colab/Kaggle erişimi ve GPU kotası hesap ve zamana göre değişir. Geniş dil yelpazesi, küçük modelin maddeleri kaçırması, hatalı alıntı, yanlış LOT eşlemesi, yayın değişiklikleri, telif, gizlilik ve örneklem yanlılığı temel risklerdir.

## Karar kriterleri

| Kriter | Değerlendirme | Gerekçe |
|---|---|---|
| Özgünlük | Orta ve doğrulanmamış | Genel eşleştirme yaygın; çoklu yatırım karşıolgusal analizi olası fark |
| Kullanıcı ihtiyacı | Makul, müşteri doğrulaması eksik | Rakiplerin varlığı sinyal; müşteri görüşmesi yapılmadı |
| Ticari potansiyel | Belirsiz | Pazar var, ödeme isteği ve müşteri kazanma maliyeti ölçülmedi |
| Veri erişimi | Riskli | API denemesi başarısız; şartnameler dış portallarda |
| Teknik uygulanabilirlik | Koşullu | Alt bileşenler biliniyor, gerçek bütünleşik prototip yok |
| Ödeve uyum | Tasarım olarak iyi, henüz karşılanmadı | API, veri, eğitim ve deneyler yapılmalı |
| Fine-tuning | Koşullu | Küçük model önerisi var; VRAM/süre ve kalite ölçülmedi |
| 27 Aralık | Dar kapsamda mümkün olabilir | Kişi/gün kapasitesi bilinmiyor; garanti yok |
| Geliştirme maliyeti | Ölçülmedi | Ücretsiz araçlar var; zaman ve donanım bedeli var |
| Ana risk | Veri + etiket + eğitim | Üçü de erken aşamada gerçek test edilmeli |

Kaynak bağlantıları SOURCES.md'de; diğer ayrıntılar ilgili dosyalarda.
