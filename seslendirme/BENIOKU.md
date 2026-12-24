# Seslendirme

`paketler/` altına tablo biçiminde paket konur (| Dosya | Konuşan | Ses | Ton, hareket | Cümle |); "Seslendir" iş akışı
elle başlatılır, Gemini'nin hazır sesleriyle okur ve `cikti/<paket>/` altına yazar. Biten paket silinir.
Anahtar: depo ayarları > Secrets and variables > Actions > GEMINI_API_KEY.
Ek anahtarlar: GEMINI_API_KEY_2 ... GEMINI_API_KEY_5 (seçmeli); kota dolunca sıradakine geçilir.

SES ASLA DEĞİŞMEZ (sahibinin kesin kararı, 25 Ara): her kişi hep aynı ses adı ve aynı modelle okunur. Kota bitince başka modele
geçilmez, ertesi gün beklenir. Eski kayıtlara benzemeyen kayıt kullanılmaz.
