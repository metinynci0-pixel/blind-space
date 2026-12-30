# Sesli oyun üretimi

Görme engelli oyuncular için yapılan sesli ve görüntülü bir oyunun **ses ve görüntü üretim projesi**. Oyunun konuşmaları, anlatıcısı,
gösterileri, tanıtım filmleri ve resimleri burada hazırlanır, denetlenir ve yayınlanır.

## Bölümler
- `seslendirme/`: konuşma paketleri, seslendirme ve denetim araçları, hazır kayıtlar (`cikti/`)
- `gorsel/`: resim işleri ve denetimleri
- `sesli_sinema/`: sesli kısa filmler
- `.github/workflows/`: bu projenin üretim ve sınama işleri

## Nasıl çalışır
Bir paket yazılır, "Seslendir" işi onu okutur, ölçer, denetler ve sonucu depoya koyar. Oyunun program kodu bu depoda değildir.

Eski "Blind Space" uzay oyunu bitirildi; son hâli `arsiv-uzay-oyunu` dalında durur.
