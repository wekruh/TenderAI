# Aşama 15 — Yeni belgelerde eşli soru-cevap değerlendirmesi

## Kapsam

Dondurulan 100 İngilizce soru, 7 UK4 ilanı ve 3 ITT belgesine dayanır. 90 soru yanıtlanabilir, 10 soru belgelerde bulunmayan bilgileri sorar. Kaynaklar ve referanslar ayrı tutuldu. Önceki 93 PDF ile özet karşılaştırması yeni dosyaları ayırmaya yardımcı olur. Prosedürlerin tüm geçmiş arşivlerde benzersiz olduğu garanti edilemez. Sorular kısa alan sorularını ağırlıklı olarak temsil eder. İnsan onayı beklenmektedir.

Aşama 12 hibrit çıktıları aynı girdiler üzerinde Aşama 14 kurallarıyla tekrar işlendi. Model eğitilmedi, indirme yapılmadı ve uygulama varsayılanları değiştirilmedi. Ham veriler ve yanıtlar `%LOCALAPPDATA%/TenderAI-stage15/v2` altında tutulur.

## Güvenlik ve çalıştırma

Önce tek soru, ardından kalan 99 soru çalıştırıldı. Hazırlanan 100 kaydın dondurulan sorularla eşitliği ve PDF özetleri doğrulandı. Kimlikler eksiksiz ve tekrarsızdır.

| Koşum | Örnek | En yüksek RAM | En düşük kullanılabilir RAM | En yüksek commit | GPU sıcaklığı | VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Smoke | 27 | %57,6 | 6,46 GiB | %55,82 | 46°C | 3464 MiB |
| Batch | 312 | %57,8 | 6,41 GiB | %57,49 | 68°C | 3524 MiB |

Her iki koşum sıfır çıkış koduyla tamamlandı. Durdurma tetiklenmedi. GPU kullanımı ve VRAM, sıcaklık, RAM, commit ve disk kaydedildi. İzleyici bir saniye bekleyerek örnek alır. Başlangıçta en az 5 GiB kullanılabilir RAM gerekir. RAM veya commit %80, GPU 80°C, kullanılabilir RAM 3 GiB veya altı, disk 35 GiB altı ya da telemetri hatasında sahip olunan Windows işi durdurulur. Windows iş nesnesi izleyici kapanınca alt süreçleri sonlandırır.

## Yeniden çalıştırma

Özel girdiler ve doğrulanmış yerel model gereklidir. Çıktı dizini yeni olmalıdır. Smoke ve batch aynı anda başlatılmamalıdır.

```powershell
python scripts/stage15_guard.py --work <private-work-dir> --base <verified-local-sharded-base>
python scripts/stage14_replay.py --source <combined.jsonl> --output <new-stage14.jsonl>
python -m unittest discover -s tests -p test_stage15_guard.py
python -m unittest discover -s tests -p test_stage15_audit.py
```

Dört koruma ve iki girdi denetimi testi geçti. İlk ön kontrol yanlış Python ortamında psutil bulunmadığı için GPU başlamadan durdu. Var olan proje ortamıyla yeniden başlatıldı.

## Geçici sonuçlar

| Sonuç | Aşama 12 | Aşama 14 |
| --- | ---: | ---: |
| Tam | 59 | 61 |
| Kısmi | 4 | 4 |
| Yanlış | 7 | 7 |
| Cevapsız | 30 | 28 |
| Tam ve kaynak sayfası eşleşen | 43 | 45 |
| Herhangi bir atıfta belge ve sayfa eşleşmesi | 49 | 51 |

UK4 için tam/kısmi/yanlış/cevapsız sayıları 43/0/6/21 → 45/0/6/19 oldu. ITT için iki sürümde de 16/4/1/9 oldu. Üç cevap tam düzeye çıktı (002, 008, 020), bir cevap çekimserliğe döndü (046). On olumsuz sorunun dokuzunda çekimserlik, 091'de yanlış cevap görüldü. 091'de kurum numarası banka hesabı gibi yorumlandı.

İlk beş kanıtta doğru belge ve fiziksel sayfa 84/90 (%93,3) bulundu. Sayfa eşleşmesi bütün iddiaların desteklendiğini göstermez. 004 ve 021'de yanıt içeriği doğru değerlendirilse de verilen sayfa alıntısı yanıtı taşımıyor. Gerçek kanıt sırasıyla 3. ve 2. sayfada.

Yüz soru üzerinden %61 tam, %7 yanlış ve %28 cevapsız sonuçlar hedefleri (%75, en fazla %5, en fazla %15) karşılamıyor. Sayfa bulma %95 hedefinin de altında. Varsayılan uygulamaya geçiş önerilmez. Puanlar geçicidir ve bağımsız insan incelemesi gerektirir.

## Önceki pilot için düzeltme

Önceki Aşama 14 incelemesinde S14-008 yanıtındaki 19 July 2031 tarihi gözden kaçmıştı. On bir cevapsız kaydın yedisi yanıtlanabilir durumdaydı. 004 ve 014 için kanıt bulunamamış, 008, 009, 013, 016 ve 019 için mevcut kanıt kullanılmamıştı. Bu sınıflandırma da bağımsız insan onayı taşımıyor.


İzleyicinin 60 dakikalık süre sınırı kontrolü koşumdan sonra düzeltildi ve birim testi eklendi. Tamamlanan koşumda kaynak sınırları izleniyordu. Aşama 14 tekrar testi 1, kural testi 7 başarılı oldu. `python scripts/validate_tasks.py` 38 görev, 14 gereksinim ve sıfır hata bildirdi.
