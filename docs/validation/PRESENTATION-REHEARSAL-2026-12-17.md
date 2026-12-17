# Sunum provası ve teknik kontrol — 16–17 Aralık 2026

## Yapılanlar

- Yerel SQLite ve Chroma yedeklenerek eksik üç PDF içe aktarıldı ve indekslendi.
  EACEA prosedür bağlantısı eklendi. ITO_RPA için prosedür bilinmediğinden
  kapsamlı prosedür aramasına bağlanmadı. Mevcut şart ve inceleme durumları korundu.
- Soru veya arama ayarları değişince eski kaynaklar temizleniyor. Şirket,
  prosedür veya senaryo seçimi değişince önceki karşılaştırma temizleniyor.
- Modelin açık sayısal eşik ifadesini yanlış karşılaştırma işlecine çevirdiği
  basit İngilizce örnekler için uyarı eklendi. Bu kontrol tüm anlam hatalarını
  yakalamaz ve model çıktısına insan onayı vermez.

## Sonuçlar

- `python -m unittest discover -s tests` — 142 test geçti.
- `python scripts/validate_tasks.py` — 38 görev, 14 gereksinim, 0 hata.
- `python scripts/validate_eval.py --strict` — 30 vaka, 22 PDF alıntısı.
- `python scripts/check_decision_safety.py` — 20 kayıt, 15 grup, 5 çelişki;
  doğrulanmamış şartlardan yeni karşılanan şart üretilmedi.
- Canlı TED araması 30 günlük aralıkta 5 ilan döndürdü. İlanlar kaydedilmedi.
- `python scripts/presentation_retrieval_check.py` ile D01–D13 üzerinde
  ilk beşte doğru sayfa 8/13, MRR@5 0,577 oldu.
- `python scripts/presentation_retrieval_check.py --rerank` ile 10/13,
  MRR@5 0,519 oldu. D03, D06 ve D10 ilk beşte bulunamadı. Bu küçük
  değerlendirme kümesi genel başarı garantisi sağlamaz. Daha geniş ve
  sayfa çeşitliliği gözeten aday havuzu 10/13 ve 0,487 verdiği için korunmadı.

## Sunum akışı

1. Streamlit'i `streamlit run app/main.py` ile açın, **Akış** seçin.
2. Temsili şirket oluşturun, iki yıllık ortalama ciroyu 500000 EUR ve son yıl
   cirosunu 600000 EUR girin.
3. **İlan** sekmesinde EUROHPC/2026/OP/0004 arayın. **Şartlar** altında F1'in
   kaynak sayfasını ve teknik öneriyi açın.
4. **Senaryo** altında 800000 EUR ortalama ciro değişikliği kaydedip
   karşılaştırın. Taslak hesap değişebilir, doğrulanmış şart sayısı artmaz.
5. **Soru** altında “What is the minimum annual turnover required?” arayın.
   Model yanıtı kısa olabilir. Kaynak bağlamında iki ciro alternatifi bulunur.
   Kazanan şirket sorusunu da deneyin ve desteklenmeyen yanıt uyarısını gösterin.

## Tekrar çalıştırma

Playwright ve Chromium ayrıca kurulu olmalıdır. `python scripts/presentation_smoke.py
--models` geçici veri kopyasında gerçek tarayıcı, arama, üretim ve adaptör
çıkarımını çalıştırır. Model ve embedding önbellekleri yerelde bulunmalıdır.
`python scripts/sync_local_sources.py` değişiklik yapmadan eksikleri gösterir.
Güncelleme gerekiyorsa uygulamayı kapatıp `--apply` kullanın. Betik önce
`data/processed/source-sync-backups/` altında yerel yedek oluşturur.

Bağımsız kaynak incelemesi, faz doğrulaması ve final onayı bekleniyor.
Gerçek şartlar için kesin uygunluk veya kazanma olasılığı hesaplanmaz.

## Son tarayıcı provası

Gerçek Chrome ve yerel Qwen modeliyle geçici veri kopyasında akış tamamlandı.
Tarayıcı JavaScript hatası görülmedi. Ciro sorusunda model yalnızca
“EUR 650,000” yanıtını verdi. Yanındaki EuroHPC_admin 17. sayfa bağlamı,
iki yıllık ortalama ve son yıl alternatiflerini gösterdi. Sunumda bu
alternatifleri kaynaktan okuyun.

Kazanan şirket sorusunun yanıtı kaynakla desteklenmediği için gizlendi.
Adaptör örneğinde JSON şeması geçti. Modelin “above” ifadesini “ge” olarak
çevirmesi için karşılaştırma uyarısı görüldü. Bu, adaptörün her şartı doğru
çıkaracağını göstermiyor. Canlı gösterimde çıkarım ekranını isteğe bağlı tutun.

Bu prova bir yerel demo kontrolüdür. Beş çelişkili şart grubu hâlâ insan
incelemesi bekliyor. Arama üç değerlendirme sorusunda doğru sayfayı ilk beşe
getiremedi. Bağımsız faz ve final onayı henüz verilmedi.
