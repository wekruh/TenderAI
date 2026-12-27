# Ödev uyumluluğu

## Teslim durumu — 27 Aralık 2026

| Gereksinim | Kanıt |
|---|---|
| PDF belgeleri (en az 30–40 sayfa) | 9 resmi PDF, 721 sayfa: [kaynaklar](docs/SOURCE_DOCUMENTS.json) |
| Yapısal veritabanı ve ayrı vektör veritabanı | SQLite ([şema](database/schema.sql)) ve Chroma |
| Dış veri API'si | [TED API](core/api/ted.py), Notices sayfası |
| Üretici model ve embedding modeli | Qwen2.5 Instruct ve all-MiniLM-L6-v2 |
| İki chunking yönteminin karşılaştırılması | [Arama sonuçları](results/retrieval/app_settings.json) |
| Reranking, öncesi ve sonrası | [Arama sonuçları](results/retrieval/app_settings.json) |
| İki gelişmiş RAG tekniği | Hibrit arama ve parent page; [Run 2](results/run2/README.md) |
| İki prompt karşılaştırması | [Run 2](results/run2/README.md) |
| Üretici model fine-tuning | [Fine-tuning belgesi](finetune/README.md) |
| En az 20 test sorusu | 30 soru: [değerlendirme seti](data/eval/README.md) |
| Uçtan uca değerlendirme | [Ayrılmış test](results/heldout/README.md) |
| Arayüz ve demo | [Demo rehberi](docs/DEMO.md) |
| Teknik rapor (5–8 sayfa) | Depoda değil, ayrıca teslim edilir |

Bilinen sınırlar için [README](README.md) dosyasına bakın.

## Arşiv: ilk planlama notları

Aşağıdaki tablo proje başlamadan önceki fizibilite aşamasına aittir ve bugünkü durumu göstermez.

Kaynak: hocanın 12 sayfalık Generative AI – Final Project PDF'i. Durumlar mevcut araştırmayı ve önerilen uygulamayı ayırır. 'Uygulanabilir' yapılmış demek değildir.

| Gereksinim | Durum | TenderAI önerisi / eksik kanıt |
|---|---|---|
| Gerçek değer ve bütünleşik uygulama | Uygulanabilir | Tek görev: ihale ve şirket kayıtlarını karşılaştır; prototip yok |
| PDF/Word en az toplam 30–40 anlamlı sayfa | Riskli | İlgili belgeleri manuel seç, say ve kaynaklarını kaydet; henüz toplanmadı |
| Belge çıkarımı, temizleme, bölme, metaveri | Uygulanabilir | PDF sayfa numarası, ihale/lot ID ve kaynak URL |
| Structured database | Uygulanabilir | SQLite: şirket, kanıt, ihale, lot, gereksinim, senaryo |
| Ayrı vector database | Uygulanabilir | Chroma; SQLite tek başına yeterli değil |
| Dış veri API'si | Riskli | TED; gerçek uygulama bağlantısı henüz doğrulanmadı; sadece LLM API yeterli değil |
| En az bir generative model | Uygulanabilir | Qwen2.5 1.5B Instruct aday; gerçek ölçüm yok |
| Embedding ve semantic retrieval | Uygulanabilir | İngilizce için küçük BGE, çok dillilik gerekirse multilingual-e5; deneyle seç |
| İki chunking yaklaşımını karşılaştır | Uygulanabilir | Sabit boyut/örtüşme ve sayfa-bölüm temelli; aynı sorularla |
| Reranking pipeline'da gerçekten çalışmalı | Uygulanabilir | Cross-encoder; önce/sonra Recall@k veya MRR ölç |
| İki advanced RAG tekniği | Uygulanabilir | BM25+dense hibrit ve child→parent context; en az birini baseline ile karşılaştır |
| İki prompt yapılandırması karşılaştır | Uygulanabilir | Doğrudan çıkarım vs şemalı birkaç örnek + bilinmiyor; eşit test |
| Üretici model fine-tuning | Riskli | QLoRA SFT; ayrı gruplanmış test ve uygulamaya entegrasyon zorunlu |
| Fine-tuning çıktıları | Riskli | Eğitim konfigürasyonu, örnek sayısı, loss, adapter, aynı holdout'ta karşılaştırma; henüz yok |
| Arayüz ve canlı uygulama | Uygulanabilir | Streamlit; veri kaynağı, kanıt ve belirsizlik göster |
| En az 20 temsilî değerlendirme sorusu/test vakası | Uygulanabilir | Farklı güçlükler, çok kaynaklı sorular ve yanıtsız kalanlar; henüz yazılmadı |
| Deneyler: chunking, retrieval, rerank, advanced RAG, prompt, fine-tuning, end-to-end | Riskli | Sayısal ve örneklerle; sonuç üretilmedi |
| Kaynak kodu ve README | Uygulanabilir | Kurulum, veri kaynağı, yeniden üretim ve demo komutları |
| Teknik rapor 5–8 sayfa ve değerlendirme sonuçları | Uygulanabilir | 26 Aralık ön taslak; gerçek sonuçlar gerekli |
| Canlı demo 29–30 Aralık, grup başına 20 dk | Doğrulandı | Tarih ve format PDF'de yer alıyor; demoyu çalıştırma henüz doğrulanmadı |
| Teslim 27 Aralık 2026 | Doğrulandı | PDF tarih bilgisi; saat belirtilmedi |

Not: PDF en az 20 temsilî soru/test vakası ister; mutlaka 20 ayrı ihale veya 20 bağımsız belge istemez. Bağımsız held-out veri tasarımı araştırmanın güvenilirliği için öneridir.
