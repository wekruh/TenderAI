# GitHub kurulum raporu

Özel depo: [wekruh/TenderAI](https://github.com/wekruh/TenderAI). Önceden yerel Git geçmişi veya remote yoktu; yerel depo oluşturuldu, güvenli dosyalar ilk commit ile gönderildi. Çalışan dosyalar taşınmadı veya silinmedi. Veritabanları, Chroma, büyük modeller, sanal ortamlar, ham veriler, PDF/Word ve kullanıcıya özel dosyalar `.gitignore` ile dışlandı. Bunlar yerelde korunuyor; `DATA_ACCESS.md` kaynak ve yeniden üretim sınırlarını anlatır. PDF yeniden dağıtım izni ve tam temiz klon veri hazırlığı doğrulanmadı.

38 issue oluşturuldu: 28 uygulama/araştırma, 9 bağımsız faz doğrulama, bir final doğrulama; görev kimlikleri `tasks/tasks.json` içinde eşlenir. Yerel bağımlılık görüntüsünde 7 ready, 31 blocked, 14 insan incelemesi isteyen ve 6 kritik görev var. GitHub Issues uzaktaki görev durumunun kaynağıdır; manifest anlık durum ve bağımlılık göstergesidir, durum değişikliklerinde elle senkronize edilmelidir. Henüz hiçbir faz veya final validation tamamlandı sayılmaz. Dokuz tarihsiz phase milestone ve alan/öncelik/insan inceleme etiketleri tanımlandı.

Kullanıcının tercihi üzerine ayrı GitHub Project panosu oluşturulmadı; ek Project yetkisi gerekmiyor. Şahıslara görev atanmadı. Branch protection ayarlanmadı. CI: [Lightweight checks](https://github.com/wekruh/TenderAI/actions/runs/48087607966) başarıyla tamamlandı; bu, ödev doğrulaması değildir.

Testler: Python 3.12 ile izole hafif ortamda manifest doğrulama 38 görev, 14 gereksinim, 0 hata; 14 unittest başarılı; compileall başarılı. Mevcut ortamda Streamlit açılış kontrolü 0 istisna. Tam temiz klonda veri/model kurulumu, Windows, tam uygulama akışı ve gerçek insan onayı doğrulanmadı. Credential örüntüsü ve kişisel mutlak yol taramasında ilk commit için bulgu yok; örüntü taraması kapsamlı güvenlik denetimi değildir.

Ekip başlangıcı: `AGENTS.md`, `AI_ONBOARDING.md`, `CONTRIBUTING.md`, ilgili Issue ve [yol haritasını](../ROADMAP.md) okuyun. Bağımsız başlanabilir işler RES-001, INFRA-001, INFRA-002, DATA-001, DATA-004, CORE-003 ve FT-001; FT-001 Windows GPU erişimine bağlıdır. Doğrulamalar [çerçeveye](VALIDATION_FRAMEWORK.md) göre bağımsız kanıt ve gerektiğinde insan incelemesi gerektirir.
