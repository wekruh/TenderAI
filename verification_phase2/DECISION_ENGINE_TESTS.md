# Genel amaçlı karar motoru ve testler

`code/engine.py` ihale ID'sine özel mantık içermez; JSON ifade ağacı `and`, `or`, `not`, `eq`, `contains`, `ge`, `gt`, `le`, `lt` destekler. AND/OR üç değerli mantıktır; eksik/uygunsuz sayı ve boş mantık ifadeleri unknown olur. Sertifika eşdeğerliği ihale özelinde veriye açık OR dalı olarak girilmelidir; tüm sertifikalar otomatik eşdeğer sayılmaz. Zorunlu, zorunlu olmayan/belirsiz kayıtlar ayrı raporlanır. Bilinmeyen expression da unknown'dur. Kaynakların tamlığı, tarihler ve kanıt doğrulaması henüz otomatik değil; hiçbir sonuç tam uygunluk değildir.

Çalıştırma `python3 -m unittest discover -s verification_phase2/code -p 'test_*.py' -v`; 6 test geçti, günlük `data/engine_tests.log`. AND/OR bilinmeyen yayılımı, eşdeğerlik, sayısal sınır, kötü sayı/boolean, boş ifade, optional/unknown, NOT/contains sınandı. Hukuki kapsam, lotlar, birimler, süre ve tüzel kişilerin ortak kapasiteleri için ek modelleme ve test gerekir.
