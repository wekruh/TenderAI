# Teknik mimari ve eğitim

## Akış

1. TED API'den ilan metadata → SQLite; manuel indirilen şartname → metin çıkarımı, sayfa ve lot kimliği ile doğrulama.
2. İki ayrı chunk indeksi oluştur: (A) 500–800 token sabit, 10–15% örtüşme; (B) başlık/paragraf bazlı, sınır büyükse böl. Gerçek tokenization ve parametreler deneyde kaydedilir.
3. Chroma dense + BM25 lexical top-k → RRF → cross-encoder rerank → child'ın üst bölümünü getir. Bu hibrit arama ve parent retrieval iki advanced RAG yaklaşımıdır. Her kanıtta belge/sayfa/lot göster.
4. Fine-tune edilmiş üretici model ilgili kanıttan önerilen JSON çıkarır; kullanıcının düzeltip onayladığı kayıt SQLite'a yazılır. Çıkarımın eksiksiz olduğunun doğrulanmadığı durumda karar unknown kalır.
5. Deterministik Python kural motoru her şirket/lot/senaryo için AND/OR ve üç durumlu mantıkla değerlendirir. LLM açıklama oluşturur, hesaplama yapmaz. Streamlit sonuç, kanıt ve bilinmeyenleri gösterir. FastAPI yalnız ikinci istemci gerekiyorsa eklenir. OR-Tools MVP'de gerekli değil, birkaç yatırımın kombinasyonu brute-force ile yeterli.

## SFT önerisi

Görev: kısa kanıt pasajından JSON gereksinim ve zorunluluk/eşdeğerlik çıkarımı. Aday Qwen/Qwen2.5-1.5B-Instruct, 4-bit QLoRA (Apache 2.0 model kartı, SOURCES); İngilizce belgelerle başla. Gerçek 30–40 sayfadan insan gözden geçirmeli, izlenebilir span etiketleri oluştur; yok/ambiguous/hatalı extraction örneklerini içer. Sentetik örnekler yalnız eğitim için, kaynak ve üretimi açık; altın test gerçek, elle etiketlenmiş. İhale/prosedür bazında train/validation/test ayır; aynı ihale, ek, değişiklik veya şablon varyantlarını farklı gruplara dağıtma. Herhangi bir test bilgisini sentetik eğitime sokma. Önerilen örnek sayıları veri erişimiyle belirlenmeli; belge azsa sonuçları keşifsel olarak raporla.

Ölçümler: geçerli JSON yüzdesi, alan bazında precision/recall/F1, mandatory/unknown doğruluğu, sayfa ve kaynak kanıt doğruluğu, yanlış pozitif zorunluluk oranı. Base ve adapter aynı prompt/girdilerle çalıştır; kendi kendine üretilen cevapları altın etiket olarak alma. Küçük kaynaklı GPU için batch 1, gradient accumulation, düşük context, gradient checkpointing ile başla; VRAM'i ölç. RTX 4060 masaüstü modelinin belleğini `nvidia-smi` ile kullanıcı doğrulasın; bellek tahmini kesin değil. Linux/WSL veya Colab/Kaggle alternatifleri; kota garantisi yok. Fine-tune adapter'ı ve değerlendirme kaydını sakla, uygulamada erişilebilir kıl. Kaynak hakları ve şirket mahremiyetini gözden geçir.
