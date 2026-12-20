# Aşama 14 — Açık alanlardan kaynaklı cevap

## Kapsam

Stage 13 çıktılarındaki 14 yanlış, 21 cevapsız ve 6 kısmi cevap incelendi. Deneysel `app/stage14_guard.py` yalnızca soru, model sonucu ve gerçek arama kanıtını kullanır. Referans cevaplar değerlendirme içindir. Etiketli alanlar tekil ve aynı kapsamda olduğunda kaynak metniyle cevap çıkarılabilir. Belirsiz alanlar inceleme gerektirir. Varsayılan uygulama değişmedi.

## Hata dağılımı

| Sonuç | Sayı | Alanlar |
|---|---:|---|
| Yanlış | 14 | 3 belirtilmeyen, 3 ödül sayfası, 3 açıklama, 2 konum, 1 tarih, 1 prosedür, 1 son başvuru |
| Cevapsız | 21 | 7 doğru çekimserlik, 5 konum, 3 ödül sayfası, 3 soru son tarihi, 2 tarih aralığı, 1 değer |
| Kısmi | 6 | 2 konum, 2 açıklama, 1 prosedür, 1 değer/VAT |

## Yöntem ve sınırlar

Kaynakların özgün sayfa, belge, prosedür, lot ve sürüm bilgileri korunur. Çıkarım kuralları etiketli ilan alanlarına dayanır. Genel anlamsal doğrulama veya insan onayı sağlamaz. Geçmiş veride geliştirilen yöntem yeni veri üzerinde ayrıca sınanmalıdır.

GPU kullanılmadan geçmiş kayıtlar tekrar işlendi. Yeni belgelerde mevcut Stage 12 izleme mekanizmasıyla tek süreç çalıştırıldı. Başlangıç ve sürekli izleme sınırları korundu.

## Testler

`python -m unittest discover -s tests -p test_stage14_guard.py` 7 test geçti.

`python -m unittest discover -s tests -p test_stage14_replay.py` 1 test geçti.

Özel PDF, referans ve ham cevaplar yerel AppData dizininde tutuldu.

## Geçici sonuçlar

Geçmiş 100 soruda 48 çıktı değişti. Aşağıdaki sayılar otomatik eşleşme ve seçili
manuel inceleme üzerinden aday düzeltmeleri içerir. Tüm değişiklikler anlamsal
destek açısından bağımsız insan incelemesinden geçmedi.

| Sonuç | Aşama 12 | Aşama 14 aday |
|---|---:|---:|
| Tam | 59 | 73 |
| Kısmi | 6 | 4 |
| Yanlış | 14 | 9 |
| Cevapsız | 21 | 14 |

Yeni 30 soruda ihtiyatlı incelemede iki sürüm de yaklaşık 18 tam, 1 kısmi,
0 yanlış ve 11 cevapsız sonuç verdi. Beş cevapsız soruda çekimserlik doğruydu.
Yeni belgelerde iyileşme gösterilemedi. Geçmiş veri geliştirmede kullanıldığı
için bağımsız başarı ölçüsü sayılmaz.

## Güvenlik ve yeniden üretim

Yeni koşumun 77 izleme örneğinde RAM zirvesi %63,6, minimum kullanılabilir RAM
5,53 GiB, commit zirvesi %62,12 ve GPU sıcaklığı 65°C oldu. Durdurma tetiklenmedi.
CPU tekrar değerlendirmesi için

```powershell
python scripts/stage14_replay.py --source <results.jsonl> --output <new-output.jsonl>
```

Çıktı dosyası önceden mevcut olmamalıdır. Üretim girdisi soru, önceki yanıt ve
retrieval kanıtıdır. Referans dosyası yalnız değerlendirme için kullanılır.
Özel kayıtlar `%LOCALAPPDATA%/TenderAI-stage14` altında tutulur.
