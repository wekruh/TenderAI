# Karar günlüğü
2026-12-11 CORE-002: TenderGrowth, fırsatları prosedür + lot ile tekilleştirir; baseline, tekil ve birleşik senaryolarda aynı doğrulama motorunu kullanır. Eksik olgu/kaynak bilinmeyen kalır; yalnızca tüm incelenen kriterleri karşılanan fırsat bu grupta sayılır ve her kriter kaynak/sayfa/inceleme durumu taşır.

2026-12-11 RAG-004: kapsamlı retrieval SQL'deki belge kapsamı allow-list'ini tüm aşamalara uygular; yalnızca kullanıcının seçtiği kapsam boyutlarındaki eksik bilgiler belgeyi dışlar ve sayar. Prosedür-only aramada lot/sürüm bilinmiyor olabilir.
2026-12-08: modüler Python + SQLite ve hedef Streamlit; gereksiz backend yok. TED ham yanıtları ayrı saklanır. Üç durumlu motor genişletilir; geçersiz/missing kapsam, para birimi ve tarih bilinmeyen olur. Ayrı kaynaklı kanıtla eşdeğerlik ifade edilir; otomatik eşdeğer sayılmaz. MLX smoke test tamamlandı, Windows test edilmedi.

2026-12-08 Faz 2: Chroma + all-MiniLM-L6-v2, BM25/RRF ve ms-marco MiniLM cross-encoder ilk yerel retrieval denemesi için seçildi; kalite kesinleşmedi. DOCX düzen tabanlı sayfa numarası bulunmadığından tek belge bölümü olarak işleniyor. İlk generative model çıktısı konu/prosedür belirtilmediğinde yanlış genellenebilir; ilan ve lot bağlamı ile kaynak doğrulaması sonraki önceliktir. SQLite inceleme olayları denetim iziyle saklanır; gerçek insan onayı kaydedilmeden eğitim dışa aktarımı yapılmaz.

2026-12-08 EVAL-001: Teslim tarihine (27 Aralık) yetişmek için değerlendirme seti DATA-002'nin (1.434 adayın tam incelemesi) bitmesi beklenmeden hazırlanıyor. Soru seti yalnızca kendi kaynak alıntısı ve sayfasıyla doğrulanır; aday kuyruğundaki kayıtlar onaylanmış sayılmaz. Taslaklar AI tarafından yazıldı ve `draft` durumunda; isimli ekip üyesi doğrulamadan sonuçlar ön sonuç olarak raporlanır. TED/veritabanı sorularının beklenen değerleri elle yazılmaz, anlık görüntüden yeniden hesaplanır; şirket profili soruları deterministik karar motoruyla kontrol edilir.

2026-12-08 FT: Eğitim Kaggle T4 üzerinde QLoRA ile yapılacak (Windows CUDA kurulumu riskini önlemek için). Eğitim verisi sentetik: gerçek etiketli örnek yalnızca 5 ve gerçek adayların insan incelemesi teslime yetişmeyecek. Sentetik veri ayrı `origin` etiketiyle tutulur, şablonlar train/valid/test arasında paylaşılmaz; temel model ile fine-tuned model karşılaştırması gerçek şartname alıntılarından oluşan ayrı test setinde raporlanır. Model yalnızca yapı önerir; uygunluk kararını deterministik motor verir.

2026-12-09 FT run 1: Sonuçlar ön sonuç olarak kaydedildi. Hata analizinden sonra iki değişiklik yapıldı ve raporlandı: (1) nitelik eksikliğini ayrı göstermek için 'core condition' metriği eklendi, ham çıktılar değişmeden yeniden puanlandı; (2) `eurofound_b2` etiketinden alıntıda geçmeyen `role` çıkarıldı (kural: yalnızca alıntıdaki bilgi). Düzeltme iki modele de aynı uygulanır ve fine-tuned modelin skorunu düşürür. Adaptör ağırlıkları (74 MB) repoya konmaz.

2026-12-09 FT data v2 ve puanlama kriterleri: Run 1 hata analizine göre yalnız eğitime eklenen 167 sentetik örnek hazırlandı (`train_v2.jsonl`); doğrulama ve sentetik test dosyaları değişmedi. Bu örneklerin test hataları görüldükten sonra yazıldığı raporda belirtilecek. Puanlama kriteri kuralı (Atlas'ın isteğiyle Claude tarafından önerildi, ekip değiştirebilir): fiyat/kalite ağırlıkları şart değildir (`optional`, `null`); teklifi eleyen asgari kalite puanı eşiği zorunludur ama şirket bilgisiyle önceden kontrol edilemez (`mandatory`, `null`).

2026-12-09 RAG/üretim/API: Arayüzdeki macOS'a özgü MLX çağrısı kaldırıldı; cevap üretimi transformers ile her platformda çalışır ve şart çıkarıcıyla aynı modeli paylaşır (RAG cevapları adaptör kapalıyken, yani base modelle üretilir). Modelin verdiği atıflar getirilen sayfalarla karşılaştırılır. RAG deneylerinde cevap doğruluğu kelime örtüşmesi sezgiseliyle ölçülür ve tahminler elle kontrol için kaydedilir. Canlı TED araması, anlık görüntüyü üreten script ile aynı istek biçimini kullanır.

2026-12-10 RAG Kaggle sonuçları: Sonuçlar `results/rag/` altına ön sonuç olarak kondu (10 retrieval, 11 üretim sorusu; hiçbiri insan onaylı değil). Hibrit arama açık kazanç (MRR 0,38 → 0,72). Genel amaçlı ms-marco reranker sıralamayı kötüleştirdi (MRR 0,72 → 0,54); öneri: varsayılan hibrit + sayfa bağlamı + sabit chunking, reranker opsiyonel. Bu öneri ekip onayı bekliyor; kod varsayılanı değiştirilmedi. Çalıştırmadan sonra iki puanlama değişikliği yapıldı, ikisi de daha katı ve raporlanacak: (1) `id` biçimindeki atıflar ayrıştırılıyor ve atıf belge adı içermiyorsa desteklenmiş sayılmıyor; kayıtlı çıktılar `scripts/rescore_rag_generation.py` ile yeniden puanlandı, model yeniden çalıştırılmadı; (2) alıntı eşleştirmesi noktalamadan önceki boşluğu yok sayıyor (D05/X01 alıntıları sayfa 41'de mevcut, tablo hücresi "role ," biçiminde).

2026-12-10 FT few-shot baseline: "Yalnız prompting yeterli mi?" sorusunu ölçmek için eğitimsiz temel modele 6 çözülmüş örnek veren bir karşılaştırma eklendi (`evaluate.py --few-shot 6`). Örnekler yalnız `train.jsonl`'dan deterministik seçilir ve test setiyle aile düzeyinde ayrıdır; aile çakışması olan hedefler atlanır ve `metrics.json` içinde kaydedilir. Kalan ailelerden "or", Türkçe, koşulsuz (null), opsiyonel ve "and" hedefleri mümkün olduğunda kapsanır. Prompt, model, 4-bit ağırlıklar ve greedy decoding diğer iki koşulla aynı. Sonuç bir sonraki Kaggle çalıştırmasında temel ve fine-tuned modelle aynı tabloda raporlanacak.

2026-12-10 Değerlendirme ve gerçek test genişletmesi: Kaggle sayfa dışa aktarımından 9 yeni belge sorusu (D06–D13, X02; BUDG, EC, EACEA, EuroHPC) ve 19 yeni gerçek fine-tuning test alıntısı taslak olarak eklendi (`data/finetune/test_real_extra.jsonl`). Hepsi Claude tarafından taslaklandı, `draft` durumunda; alıntıların sayfada geçtiği kontrol edildi, etiketlerin doğruluğu insan onayı bekliyor. Gerçek test setine şart olmayan ama tutar içeren cümleler (ör. yabancı finansal katkı bildirimi) bilerek kondu: model bunları ciro şartına çevirmemeli. Gerçek Türkçe alıntı henüz yok.

2026-12-11: A normalized 8-word-shingle leakage check (lowercase, digits and punctuation removed, whitespace collapsed) found that new excerpt `budg_f1` overlaps `train.jsonl` rows 712, 797 and 811 and `train_v2.jsonl` rows 160, 661 and 903 (four shared shingles per row). Removed `budg_f1` from `test_real_extra.jsonl` and rebuilt `test_real.jsonl` with `python3 finetune/real_test.py`; the extra file now has 18 excerpts and the rebuilt test has 23 rows, with zero overlaps among the remaining new excerpts. The rebuilt file also has overlaps in two pre-existing baseline excerpts: `euspa_t5` against `valid.jsonl` rows 11, 21, 32, 50, 51, 59 and 76, and `hpc_f1` against `train.jsonl` rows 47, 446, 693, 712, 744, 797, 811 and `train_v2.jsonl` rows 160, 282, 365, 661, 891, 903 and 978. All excerpt labels remain drafts; these findings are not human review.

2026-12-11: Run 1 gerçek test setindeki EuroHPC yıllık ciro alıntısı, sentetik eğitim verisindeki neredeyse aynı şablonla kirlenmişti; incelemede bulunduğu için gerçek testten çıkarıldı. Base ve fine-tuned tahmin satırları ham çıktılar korunarak dosyalarda tutulur ve yalnızca toplama dışında bırakılır. 8-kelime shingle denetiminde doğrulama alıntılarıyla örtüşmeler uyarı olarak raporlanır; validasyon model seçimi için kullanılmadığından bu örtüşmeler hata sayılmaz. `train_v2.jsonl` içindeki 167 örnek run-1 test hataları görüldükten sonra yazıldı; bu nedenle v2 ile elde edilen `test_synthetic` skorları iyimserdir ve **tuned-on-test** olarak raporlanmalıdır.

2026-12-12 Birleşik çalıştırma 2: `scripts/kaggle_run2.ipynb` tek Kaggle oturumunda RAG ve fine-tuning karşılaştırmalarını yapar, sonuçları `results/run2/` altına yazar (run 1 dosyaları korunur). Bootstrap artık dokuz PDF'in hepsini işler; önceden `verification_phase2` altındaki BUDG, EC ve EFSA işlenmediği için bu belgelerdeki 7 değerlendirme alıntısı aramayla hiç bulunamazdı. `link_sources.py` EACEA, BUDG, EC ve EFSA belgelerini ilk sayfalarındaki prosedür numarasına bağlar; ITO_RPA'da numara olmadığı için bağlanmaz ve kapsamlı aramada dışarıda kalır. RAG deneyi `--scope` ile her soruyu kendi prosedür(ler)iyle sınırlı da çalıştırır, her sonucun füzyon ve cross-encoder skorunu ve sonlu olmayan skor sayısını kaydeder (run 1'deki reranker düşüşünün NaN kaynaklı olmadığını göstermek için). Cevap üretimi iki arama ayarıyla yapılır: run 1 ayarı (hibrit + sayfa + rerank) ve önerilen varsayılan (hibrit + sayfa, kapsamlı); cevap doğrulamanın gizleyeceği cevapların oranı da raporlanır. Sonuçlar taslak değerlendirme verisiyle üretildiği için ön sonuçtur.

2026-12-13 Run 2 sonuçları `results/run2/` altına eklendi (adaptör ağırlıkları hariç). Kapsam filtresi aramayı hem iyileştirdi (MRR@5 0.526 → 0.581) hem hızlandırdı; genel reranker NaN olmadan da sıralamayı düşürdü, bu yüzden önerimiz hibrit + sayfa + kapsam filtresi, reranker kapalı (ekip kararı bekliyor). Cevaplar elle okunurken `…OP_0024` gibi belge adlarının atıf eşleştirmesinde bozulduğu bulundu; düzeltme ayrı PR'da (#57). Fine-tuned v2 gerçek 22 alıntıda 6-shot temel çizgiyi geçti (çekirdek koşul F1 0.29 → 0.55), ama alternatifleri düşürme ve uydurma koşul hataları sürüyor; karar motoru model çıktısına insan onayı olmadan dayanmamalı.

2026-12-16: The local prompt comparison did not establish an improvement for the experimental advanced prompt. The original remains the default. Numeric answers now show a nearby cited source window for inspection. The window does not verify completeness. See docs/validation/PROMPT-local.md.

2026-12-16: Definitive criterion results require human-verified source
expressions. Draft calculations are labelled separately. Repeated source
excerpts are grouped, conflicting expressions remain unknown, and conflicting
scalar scenario values cannot establish a combined result. No human review
statuses were changed. See DECISION-SAFETY-2026-12-16.md.

2026-12-16: Source reconciliation proposals are bound to document, page,
procedure, lot, version and excerpt hash. Stored variants and review statuses
are preserved. Proposals may be previewed and never count as human approval.

2026-12-16: The local presentation rehearsal exposed missing source documents.
An additive sync backed up SQLite and Chroma, ingested three manifest PDFs and
linked EACEA to its printed procedure reference. ITO_RPA remains unlinked.
The wider retrieval candidate experiment did not improve hit@5 and reduced
MRR@5 on the 13-case diagnostic set, so the original ranking was retained.
Simple explicit numeric comparison mismatches in model proposals now trigger
a warning and suppress the preview. This check is limited to a small set of
English comparison phrases.

2026-12-17 V4 extraction: keep the 22 previously inspected, human-verified
real excerpts as development evidence. A fresh independent real test
requires separately reviewed, procedure-disjoint sources and training
provenance checks. Synthetic scores are reported separately. The split
screen never changes review status. See
[V4 evaluation readiness](validation/V4-REAL-EXTRACTION-2026-12-17.md).

2026-12-17 V5: V5 is retained as an experimental adapter. Real development
Core F1 tied V3 and missed the initial targets. The application default
remains unchanged. See [Windows evaluation](validation/V5-WINDOWS-EVALUATION-2026-12-17.md)
and [case analysis](validation/V5-ERROR-ANALYSIS.md).

The frozen-adapter A–E inference study was exploratory on the same 22
development examples. C reached 100% schema validity without improving
Core F1. E reached 69.77% Core F1 and 81.82% schema validity with higher
latency. D reduced schema validity to 50%. Legacy JSON parsing can accept
trailing content, so whole-response validity is reported separately.
See [inference experiments](validation/V5-INFERENCE-EXPERIMENTS.md).

Do not start V6 training yet. First adjudicate disputed source and reference
interpretations without overwriting the original results. Test E combined
with C under a fixed protocol and compare paired outcomes and latency.
Collect new human-reviewed real examples and separate procedures before
training and independent evaluation. Existing development examples cannot
establish generalization.

2026-12-18 F–H: F, evidence identification followed by constrained
extraction, reached 71.11% Core F1 and 100% schema validity on the
22 inspected examples. The core gain over E came from one case and included
extra conditions. F remains a candidate for independent evaluation only.
G and H reached 53.33% and 59.09% Core F1. No integration or V6 training
was performed. See [F–H results](validation/V5-FGH-EXPERIMENTS.md).

2026-12-18 V6 source preparation: 31 new candidates plus nine legacy
records yielded 40 distinct PDF hashes. The audit found 132 near-duplicate
page pairs. Fifteen groups received tentative partitions, with 11 train,
two validation and two test. All nine legacy PDFs were excluded from
planning. All 40 records remain quarantined because
reuse rights are unconfirmed. Verify rights and provenance and obtain
independent human labels before training or evaluation. See
[source collection](validation/V6-SOURCE-COLLECTION.md) and
[data preparation](validation/V6-DATA-PREPARATION.md).

2026-12-23 RAG-008: Fallback search for answers the first pass refuses. When the first pass returns N or NONE, the model judges whole sentences from up to five retrieved pages one by one. The sentence with the highest margin above FALLBACK_MARGIN = 0.0 is shown as a long quotation marked "broader search" for review. Reason: on ten unused EU tenders the first pass refused 9 of 29 answerable questions, and in 6 of those 9 a word-overlap filter removed the right sentence before the model saw it. The fallback answered 3 more. The 34 earlier answers and the 19 retrieval questions did not change, and 20 probe questions on absent topics were refused. The 36 questions were used to design the fix, so the after result is not independent. Off switch: fallback=False. Revisit after human review of the held-out grades. See results/heldout/README.md.
