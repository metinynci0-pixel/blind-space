# Seslendirme

`paketler/` altına tablo biçiminde paket konur (| Dosya | Konuşan | Ses | Ton, hareket | Cümle |); "Seslendir" iş akışı
elle başlatılır, Gemini'nin hazır sesleriyle okur ve `cikti/<paket>/` altına yazar. Biten paket silinir.
Anahtar: depo ayarları > Secrets and variables > Actions > GEMINI_API_KEY.
Ek anahtarlar: GEMINI_API_KEY_2 ... GEMINI_API_KEY_5 (seçmeli); kota dolunca sıradakine geçilir.
