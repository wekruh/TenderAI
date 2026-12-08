# TenderAI teknik doğrulama — Faz 2

**Sonuç:** API, genel kurallı motor ve M2'de küçük LoRA duman testi çalıştı; ancak veri ve etiket kalitesi nedeniyle bütün riskler giderilmiş değil. Tam uygulama geliştirilmedi. 8 Aralık 2026 itibarıyla sonuçlar:

| Hedef | Sonuç | Sınır / kalan risk |
|---|---|---|
| 2024–2026 TED verisi | 300 gerçek, benzersiz ilan; 129 competition, 142 result, 29 diğer | Yıl başına tek son yayın gününden 100 kayıt; temsilî değil, 10 prosedür ID eksik, lot benzersizliği doğrulanmadı. [API](API_VERIFICATION.md) |
| 10 doğrulanmış ilan–şartname eşleşmesi | Önceki 3 eşleşme korundu; 3 yeni resmî PDF indirildi | Yeni üç belgenin ayrı ilan ve lot bağları doğrulanmadı; hedef tamamlanmadı. [Veri](DATASET_REPORT.md) |
| 100 gerçek yapılandırılmış gereksinim | 5 önceki gerçek kısmi manuel madde taşındı; 1434 incelenmemiş aday ayrı | Adaylar doğrulanmış gereksinim veya eğitim etiketi değil; insan incelemesi ve eksiksiz AND/OR kapsamı gerekli. [Veri](DATASET_REPORT.md) |
| Genel amaçlı motor | Mantıksal ifade ağacı, sayısal işlemler ve bilinmeyenler; 6 birim test geçti | Geçerlilik tarihi, kapsam, birim, lot ve tüzel kişi ilişkileri henüz yok. [Testler](DECISION_ENGINE_TESTS.md) |
| TenderGrowth | 3 sentetik profil × 6 senaryo, iki geçmiş prosedürün seçilmiş gerçek kriterleri | Yalnız engel değişikliği; uygunluk veya kazanma değil. [Sonuçlar](TENDER_GROWTH_RESULTS.md) |
| Eğitim verisi | İhale bazlı ayrım 2/2/1 gerçek örnek; sentetik eğitim örneği yok | Çok küçük ve kısmen incelenmiş; kalite eğitimi için yetersiz. [Fine-tuning](FINE_TUNING_REPORT.md) |
| Mac inference ve LoRA | Qwen2.5 1.5B 4-bit ile gerçek inference ve 10 adım LoRA tamamlandı; adapter ve loss var | Tek holdout örneği; model ölçülebilir biçimde daha iyi gösterilemedi. Bellek ayrı 3 adım koşuda ölçüldü. [Fine-tuning](FINE_TUNING_REPORT.md) |
| Windows CUDA/QLoRA | Kod, bağımlılıklar ve rehber hazır | Windows/RTX'e erişim ve gerçek test yok; sürüm/VRAM uyumu doğrulanmalı. [Rehber](WINDOWS_GPU_TRAINING_GUIDE.md) |

Bütün çalışmalar `verification_phase2` içine yazıldı; önceki araştırma korunuyor. Veri kümesi büyüklüğünü artırmak için adayları onaysız etiket olarak sunmayın. İlk geliştirme kapıları: 10 ayrı ilan–şartname–lot zincirini ve değişiklikleri doğrulamak; uzman denetimli yeterli çıkarım verisi hazırlamak; procedure bazında eğitim/holdout ile anlamlı karşılaştırma; çalışan ödev sistemi içinde bütünleştirilmiş değerlendirme. 27 Aralık teslimi için bu işler iş gücü ve süre açısından erken planlanmalı.
