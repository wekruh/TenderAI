# Türkçe kaynak incelemesi

[Yerel inceleme ekranı](http://127.0.0.1:8765) yalnızca bu bilgisayarda açılır.
Sunucu kapalıysa proje klasöründe `./scripts/start_uk_review.ps1` çalıştırın.
Durdurmak için `./scripts/stop_uk_review.ps1` kullanın. Farklı bir port seçtiyseniz
iki komuta da `-Port <numara>` ekleyin. Python için gerekirse `-Python <yol>` verin.

Her örnekte İngilizce kaynak, Türkçe çeviri ve modelin yapılandırılmış
koşullardan üretilen yorumu ayrı gösterilir. Çeviri yapay zekâ üretimidir ve
henüz insan tarafından doğrulanmamıştır. Kaynak bağlantısını açarak bağlamı,
alternatifleri, süreleri ve istisnaları kontrol edin.

`Evet doğru`, `Hayır yanlış` veya `Emin değilim` seçimi yerelde kaydedilir ve
sonraki yanıtsız örneğe geçilir. `Düzenle` ile doğru yorumu Türkçe yazıp
`Düzeltmeyi kaydet ve ilerle` seçebilirsiniz. İsim veya JSON girmeniz gerekmez.
`Önceki` önceki örneğe döner. `İlerleme özeti` yanıtları ve kalan örnekleri gösterir.
Son yanıtla özet ekranı açılır. Önceki yanıtlar tekrar açılıp değiştirilebilir.

Geri bildirim model yorumuna ilişkindir. Önceden kaydedilmiş kararlar korunur.
Bu işlem kısmi öneriyi tam koşula dönüştürmez ve eğitim onayı vermez. Yanıtlar
`%LOCALAPPDATA%/TenderAI-v7-data/uk-human-reviews.sqlite` içinde saklanır.
Kaynaklar ve çeviriler aynı klasörde tutulur. Kaynak veya çeviri değişirse
eşleşen kaynak özeti kontrol edilir. OGL ve üçüncü taraf hakları ayrıca incelenmelidir.

Varsayılan sıra 24 yerel kayıttır. `-Manifest`, `-Suggestions` ve `-Database`
ile başka yerel dosyalar seçilebilir. Kaynak ve inceleme kayıtları Git'e eklenmez.
Sunucu yalnızca loopback adresini dinler ve isteklerde oturum anahtarını doğrular.
