# TED API test kaydı

8 Aralık 2026: `python3 ted_api_test.py --output-dir api_output` çalıştırıldı. POST için istek JSON'u `api_output/request.json` içinde kaydedildi. Sonuç: `<urlopen error [Errno 8] nodename nor servname provided, or not known>`; `curl -I` de DNS çözümleme hatası verdi. HTTP cevabı alınmadı; bu TED'in çalışmadığını veya isteğin geçerli/geçersiz olduğunu göstermez. Bu ortamın ağ kısıtlaması veya DNS nedeniyle olabilir. `response.json` yoktur. Örnek kodun Python sözdizimi ve hata yolu denendi; başarılı canlı yanıt ve CPV sorgu kapsamı doğrulanmadı. 100 ihale çekilmedi.

Belgelere göre Search API için auth anahtarı gerekmiyor; POST isteğinin biçimi için dokümantasyon ve açık kod örneği incelendi. `scope`, alan adları, CPV hiyerarşisi ve response yapısını gerçek ağ üzerinden doğrula. Kodun sorgusu dört örnek tam CPV içerir; tüm bilişim alt kodlarını kapsadığı varsayılmamalıdır. Yayın tarihine göre parçalayıp yinelenen publication-number/procedure/lotları yönet. `scope=ALL` ve ihale ilanı/sonuç ilanı ayrımını test et. API limit ve lisans için FEASIBILITY_REPORT.md ve SOURCES.md'ye bak.

Yerel tekrar: `python3 ted_api_test.py --output-dir api_output`. Başarılıysa ham yanıt kaydedilir; hassas bilgi varsa paylaşmadan önce kontrol et. Belge indirme ve eşleştirme bu betikte uygulanmadı.
