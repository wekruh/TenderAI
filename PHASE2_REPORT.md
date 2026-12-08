# TenderAI Faz 2 raporu — 8 Aralık 2026

## Çalışan parçalar ve veri

SQLite `data/processed/tenderai.sqlite` 300 TED ilanı, 1.434 incelenmemiş aday, 5 önceki kısmi gereksinim, 6 belge ve 416 sayfa içerir. `database/store.py` içe aktarım, inceleme durumu ve olay geçmişi, şirket ve senaryo tablolarını kullanır. Kaynak eşleşmeleri önceki üç prosedür düzeyi eşleşme ve Faz 1'deki EC-OP prosedür eşleşmesidir; EC-OP PDF'i bu ingestion koşusuna dahil edilmedi. Lot/sürüm kesinliği ve 10 farklı eşleşme hedefi eksik. 100 doğrulanmış gereksinim yok. İnsan tarafından onaylanmış yeni kayıt: 0. İnceleme aracı kaynak sayfa bağlamını ve düzenlenebilir JSON'u gösterir; onay/reddet/belirsiz, inceleyen adı, SQLite olay günlüğü ve CSV/JSONL dışa aktarımı desteklenir. İhale başlığı adaylarda her zaman mevcut değil; kaynak dosyası gösterilir. İki kullanıcılı çakışma çözümü ve erişim kontrolü yok.

## Belge, retrieval ve model

`core/ingestion/pipeline.py` pypdf ve python-docx ile sayfa/ayraç bazlı çıkarım yapar; DOCX için güvenilir fiziksel sayfa numarası yoktur. PDF'lerde tam header/footer temizliği ve görsel OCR kalite kontrolü uygulanmadı. 1496 fixed (900 karakter, 150 overlap) ve 1641 paragraf (900 karakter üst sınır) chunk SQLite ve kalıcı Chroma'da ayrı indekslendi. Bölüm başlığı çıkarımı, lot etiketleri ve kapsamlı sürüm yönetimi henüz yok.

`core/retrieval/search.py` all-MiniLM-L6-v2 dense embedding, BM25, RRF, parent sayfa bağlamı (3500 karakter sınırı) ve gerçek `cross-encoder/ms-marco-MiniLM-L-6-v2` reranker içerir; hybrid/parent/rerank bağımsız kapatılır. Belge ID filtresi var, lot/prosedür metadata filtresi henüz yok. Tek gerçek sorgu `data/processed/retrieval_comparison.json`: dense ilk sonuç EuroHPC s.17; hybrid + rerank ilk sonuç EUSPA s.38, ikinci s.49 ve üçüncü içindekiler s.4. Bu örnek nicel başarı kanıtı değildir; içindekiler gürültüsü ve birden fazla ihale eşiklerinin karışması önemli sorundur.

İki prompt `prompts/` altında. Gerçek sorgu için MLX Qwen2.5 1.5B 4-bit çıktıları `data/processed/rag_baseline.log` ve `rag_advanced.log`; advanced EUSPA s.38 ve 49'a atıf yaparak 8.750.000 EUR dedi. Soru ihale belirtmediğinden cevabın genelleştirilmesi ve atıf doğruluğu insan denetimi gerektirir. Prompt enjeksiyonuna karşı talimat var; güvenlik garantisi değildir. Boş/alakasız retrieval için güvenilir otomatik eşik ve citation doğrulaması henüz yok. Modelin üretimi değerlendirme için sayısal hesap yerine kullanılamaz.

## Karar motoru ve eğitim

Önceki 10 teste ek 4 testle 14 test geçti (`data/processed/phase2_tests.log`). Kaynak bilgisi olmayan gereksinimi `unknown` sayan `assess_requirement` eklendi; kısmi doğrulanmış kayıtlar provisional. Kaynağın gerçekliği veya eşdeğer kanıtların hukuki geçerliliği otomatik doğrulanmaz. Senaryo JSON değişikliklerini karşılaştıran basit arayüz var; benzersiz geçmiş fırsat sayımı, detaylı yatırım kombinasyonu ve tam bütünleşik TenderGrowth henüz yok. `scripts/export_training.py` yalnız insan onaylı ve prosedür ID'li kayıtları, aynı metin/prosedür sızıntısını kontrol ederek böler; 0 onaylı prosedürle güvenli biçimde durdu. Windows QLoRA scripti yeni veri şemasıyla çalıştırılarak test edilmedi.

## Çalıştırma ve test

Mevcut Mac ortamında: `verification_phase2/model/venv/bin/streamlit run app/main.py`; yeniden kurulum için `requirements.txt` ve MLX için ayrıca `mlx-lm` kurulmalı. DB hazırlığı `python -m database.store`, ingestion `python -m core.ingestion.pipeline`, kaynak bağı `python scripts/link_sources.py`, indeks `python -m core.retrieval.search`; bölüm indeksi için `Search().index('section')`. Streamlit HTTP health 200; AppTest dört sayfayı açtı, hata yok (`data/processed/app_test.log`). Bu yalnız açılış kontrolü, tüm etkileşimlerin uçtan uca testi değildir. 14 unittest başarılı. 20 değerlendirme sorusu, sistematik ölçüm, güvenilir otomatik kaynak kontrolü, kullanıcı onayı ve tam çalışan uçtan uca RAG demo henüz yok.

Mac M2/16 GB: önceki Qwen inference ~1.6 GB MLX peak; bu koşuda model stdout ölçümü baseline 1.614 GB, advanced 1.606 GB. Embedding ve reranker için ayrı tepe bellek ölçülmedi; donanım ve kullanılan modeller yerel dosyalar. Windows RTX eğitim ve CUDA ortamı test edilmedi. Sonraki faz: gerçek ilan-belge-lot bağlarını doğrula, kullanıcı onaylı etiketleri oluştur, 20 kaynaklı test yaz, retrieval/citation ölç, lot filtrelerini ve güvenilir yetersiz kanıt davranışını uygula, senaryoları ve RAG'ı tam kullanıcı akışında doğrula.
