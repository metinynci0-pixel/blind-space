#!/usr/bin/env python3
"""Seslendirme (Gemini TTS). Kullanım (seslendirme/ içinde): python3 seslendir.py paketler/<paket>.md
Paket tablosu: | Dosya | Konuşan | Ses | Ton, hareket | Cümle | An | (An seçmeli: yer, az önce ne oldu, kime)
Paketin başında '## Kişiler' altında konuşan başına kart: '- Ad: kim, yaş, karakter, ses rengi, Jordan'la ilişkisi, söyleyiş'.
Yönlendirme yönetmen notu biçimindedir (ses profili, sahne, yönetmen notları, metin); yalnız METİN okunur.
Çıktı cikti/<paket>/<Dosya>, rapor cikti/<paket>/rapor.md. Var olan dosya yeniden üretilmez (yarıda kalan iş sürer).
Ölçüt: hız 1,25 (perde korunur), baş/son sessizlik kırpılır, içte 0,5 sn'den uzun sessizlik 0,3 sn'ye
kısaltılır, -19 LUFS, OGG Vorbis mono 22050 Hz ~32 kb/s; saniyede en çok 20 harf; erkek perde < 150 Hz, kadın >= 170 Hz.
Ölçüte uymayan kayıt 3 kez yeniden üretilir; yine uymazsa raporda SORUN yazar."""
import base64, json, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.request

import numpy as np

# Birden çok anahtar (sahibi 15 Ara): GEMINI_API_KEY, GEMINI_API_KEY_2 ... _5; kota (429) dolunca sıradakine geçilir.
ANAHTARLAR = [a for a in [os.environ.get("GEMINI_API_KEY", "")] + [os.environ.get(f"GEMINI_API_KEY_{i}", "") for i in range(2, 6)] if a]
_ak = 0  # kullanılan anahtarın sırası
if os.environ.get("TEK_ANAHTAR"):  # ölçüm (16 Ara): yalnız bir anahtar
    ANAHTARLAR = [a for a in [os.environ.get(os.environ["TEK_ANAHTAR"], "")] if a]
URETIM = 0  # başarılı TTS çağrısı sayısı (yeniden denemeler dahil)
ANAHTAR = ANAHTARLAR[0] if ANAHTARLAR else ""
KOK = "https://generativelanguage.googleapis.com/v1beta"
KADIN = {"zephyr", "kore", "leda", "aoede", "callirrhoe", "autonoe", "despina", "erinome", "laomedeia", "achernar",
         "gacrux", "pulcherrima", "vindemiatrix", "sulafat"}
ORNEK = 24000  # Gemini TTS: 24 kHz, 16 bit, mono PCM
DENEME = 3


def istek(yol, govde=None):
    global _ak
    while True:
        req = urllib.request.Request(KOK + yol, data=json.dumps(govde).encode() if govde else None,
                                     headers={"x-goog-api-key": ANAHTARLAR[_ak], "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and ":generateContent" in yol:
                raise  # üretimde kota kararı ana döngüde: önce öteki model, sonra öteki anahtar
            if e.code == 429 and _ak + 1 < len(ANAHTARLAR):
                _ak += 1
                print(f"KOTA DOLDU: {_ak + 1}. anahtara geçildi")
                continue
            raise


def _ak_al():
    return _ak


def _ak_ilerle():
    global _ak
    _ak += 1
    print(f"KOTA DOLDU: {_ak + 1}. anahtara geçildi")


def modeller():
    adlar = [m["name"].split("/")[-1] for m in istek("/models?pageSize=200").get("models", []) if "tts" in m["name"]]
    # EN İYİ ÖNCE (sahibi 16 Ara): en iyi SONUÇ önce. 3.8 notları okuyabiliyor (16 Ara ölçüm), 3.1 temiz: pro, 3.1, 3.8, 2.5, lite.
    sira = ["pro", "3.1-flash", "3.8-flash-tts", "2.5-flash", "lite"]
    def puan(a):
        return (next((i for i, k in enumerate(sira) if k in a), len(sira)), a)
    adlar.sort(key=puan)
    return adlar


GENEL_NOT = ("Dil Türkçe; doğal, günlük konuşma: okuma değil, sahnedeki bir oyuncu gibi yaşayarak söyle. "
             "Türkçe sesleri doğru çıkar (ğ uzatır, ı, ö, ü net); yabancı adları yazıldığı gibi Türkçe söyle. "
             "Anlam vurgusunu doğal yere koy, cümle sonunu yutma. Spiker ya da reklam tonu yok.")


GENEL_NOT_EN = ("The language is ENGLISH: a native General American speaker, no foreign accent. Say it like an actor living it, not reading. "
                "Do not swallow sentence endings; put the stress where the meaning is.")


def yonerge(metin, ton, kart, an):
    """Gemini TTS için yönetmen notu (Google'ın önerdiği bölüm düzeni); yalnız METİN okunur."""
    b = ["Aşağıdaki METİN'i seslendir. Yalnız METİN'deki cümleyi söyle; başlıkları ve notları ASLA okuma, ekleme yapma.", ""]
    if kart:
        b += ["# SES PROFİLİ", kart, ""]
    if an:
        b += ["# SAHNE", an, ""]
    b += ["# YÖNETMEN NOTLARI", (f"Okuyuş: {ton}. " if ton else "") + GENEL_NOT, "", "# METİN", metin]
    return "\n".join(b)


SISTEM_YOK = set()  # systemInstruction kabul etmeyen modeller (16 Ara: notlar okunmasın diye ayrı)


def _govde(yazi, ses, sistem=None):
    g = {"contents": [{"role": "user", "parts": [{"text": yazi}]}],
         "generationConfig": {"responseModalities": ["AUDIO"],
                              "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": ses}}}}}
    if "+" in ses:  # İKİ KİŞİ TEK KAYITTA (28 Ara): Ses sütunu 'Ad=Ses+Ad=Ses', metinde satır başları 'Ad: söz'
        g["generationConfig"]["speechConfig"] = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": k, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}} for k, v in (c.split("=") for c in ses.split("+"))]}}
    if sistem:
        g["systemInstruction"] = {"parts": [{"text": sistem}]}
    return g


def uret(model, ses, metin, ton, kart="", an="", kisa=False):
    """NOT OKUNMASIN (16 Ara): yönetmen notu systemInstruction'a, okunacak metin tek başına contents'e.
    Model systemInstruction almazsa eski tek-parça düzene döner. kisa=True: not okunduysa yeniden denemede
    yalnız kısa ton + metin gönderilir."""
    if kisa:
        # 16 Ara akşam: kısa denemede ton yazıya konunca model onu da okuyordu ("... söyle."); artık yalnız cümle gider.
        govde = _govde(metin, ses)
    elif model not in SISTEM_YOK:
        sistem = yonerge("", ton, kart, an).rsplit("# METİN", 1)[0].strip()
        sistem += "\n\nKullanıcının gönderdiği metni olduğu gibi seslendir; bu notları asla okuma, bir şey ekleme."
        govde = _govde(metin, ses, sistem)
    else:
        govde = _govde(yonerge(metin, ton, kart, an), ses)
    try:
        c = istek(f"/models/{model}:generateContent", govde)
    except urllib.error.HTTPError as e:
        if e.code == 400 and not kisa and "systemInstruction" in govde:
            print(model, "systemInstruction kabul etmedi; bu modelde tek parça düzen:", e.read()[:120])
            SISTEM_YOK.add(model)
            return uret(model, ses, metin, ton, kart, an)
        raise
    global URETIM
    URETIM += 1
    return ham_ses(base64.b64decode(c["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]))


def ham_ses(b):
    """Yanıttaki örnekler. CIZIRTI (22 Ara): 3.8 modellerinde her kaydın sonunda ses olmayan bir ek vardı; WAV gelirse
    yalnız 'data' bölümü alınır, düz PCM gelirse sondaki ek son_gurultu ile bulunup kesilir."""
    if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
        i, veri = 12, b""
        while i + 8 <= len(b):
            boy = int.from_bytes(b[i + 4:i + 8], "little")
            if b[i:i + 4] == b"fmt ":
                tur, kanal, hiz = (int.from_bytes(b[i + 8 + k:i + 8 + k + n], "little") for k, n in ((0, 2), (2, 2), (4, 4)))
                bit = int.from_bytes(b[i + 22:i + 24], "little")
                if (kanal, hiz, bit) != (1, ORNEK, 16) or tur not in (1, 0xFFFE):
                    raise ValueError(f"beklenmeyen ses biçimi: tür {tur}, {kanal} kanal, {hiz} Hz, {bit} bit")
            if b[i:i + 4] == b"data":
                veri = b[i + 8:i + 8 + boy]
                break
            i += 8 + boy + boy % 2
        b = veri
    x = np.frombuffer(b[:len(b) // 2 * 2], np.int16)
    k = son_gurultu(x, ORNEK)
    return x if k is None else x[:k]


def son_gurultu(x, hiz):
    """Son 0,45 sn'de konuşma olmayan beyaz gürültü (yüksek, düz tayf, sert örnek sıçraması) varsa başladığı örnek, yoksa None."""
    q = hiz // 100
    y = np.asarray(x, float) / 32768
    n = len(y) // q
    if n < 20:
        return None
    def bozuk(w):
        F = np.abs(np.fft.rfft(w * np.hanning(len(w)))) ** 2 + 1e-14
        return np.sqrt((w ** 2).mean()) > 0.08 and np.exp(np.log(F).mean()) / F.mean() > 0.12 and np.abs(np.diff(w, 2)).max() > 0.9
    ilk = max(0, n - 45)
    isaret = [i for i in range(ilk, n) if bozuk(y[i * q:(i + 1) * q])]
    while any(b - a > 5 for a, b in zip(isaret, isaret[1:])):  # yalnız en sondaki küme: önceki ş/s sesleri konuşmadır
        isaret = isaret[next(i for i in range(1, len(isaret)) if isaret[i] - isaret[i - 1] > 5):]
    if len(isaret) < 3:
        return None
    # Konuşmanın kendi sert sessizleri (ş, s, ç) kesilmez: ek düz tayflıdır ve ardından sesli konuşma gelmez.
    def olc(i):
        w = y[i * q:(i + 2) * q]
        F = np.abs(np.fft.rfft(w * np.hanning(len(w)))) ** 2 + 1e-14
        return float(np.sqrt((w ** 2).mean())), float(np.exp(np.log(F).mean()) / F.mean())
    guclu = [d for g, d in map(olc, range(isaret[0], min(isaret[-1] + 1, n - 1))) if g > 0.08]
    if not guclu or np.median(guclu) < 0.12 or any(g > 0.01 and d < 0.02 for g, d in map(olc, range(isaret[-1] + 2, n - 1))):
        return None
    bas = isaret[0]  # ekin sessizce başlayan ilk parçası da gitsin: önceki 40 ms'nin en sessiz noktası
    en = [float((y[j * q // 2:(j + 1) * q // 2] ** 2).mean()) for j in range(2 * max(0, bas - 4), 2 * bas)]
    return (2 * max(0, bas - 4) + int(np.argmin(en))) * q // 2 if en else bas * q


def sessizlik_duzelt(x):
    """Baş/son sessizliği 0,05 sn'ye, içte 0,5 sn'den uzunları 0,3 sn'ye indirir (20 ms pencere, -40 dBFS)."""
    p = ORNEK // 50
    n = len(x) // p
    if n == 0:
        return x
    rms = np.sqrt((x[: n * p].astype(float).reshape(n, p) ** 2).mean(axis=1))
    ses = rms > 32768 * 10 ** (-40 / 20)
    if not ses.any():
        return x
    # CIZIRTI (sahibi 17 Ara): B modeli bazen başa/sona yalıtık bir hışırtı ekler (<=200 ms, düz tayf, iki yanı >=160 ms sessiz); atılır.
    def _duz(seg):
        S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) + 1e-9
        return float(np.exp(np.mean(np.log(S))) / np.mean(S))
    kos = []
    k = 0
    while k < n:
        if ses[k]:
            m = k
            while m < n and ses[m]:
                m += 1
            kos.append([k, m])
            k = m
        else:
            k += 1
    while len(kos) > 1 and kos[0][1] - kos[0][0] <= 10 and kos[1][0] - kos[0][1] >= 8 and _duz(x[kos[0][0] * p: kos[0][1] * p].astype(float)) > 0.5:
        ses[kos[0][0]: kos[0][1]] = False
        kos.pop(0)
    while len(kos) > 1 and kos[-1][1] - kos[-1][0] <= 10 and kos[-1][0] - kos[-2][1] >= 8 and _duz(x[kos[-1][0] * p: kos[-1][1] * p].astype(float)) > 0.5:
        ses[kos[-1][0]: kos[-1][1]] = False
        kos.pop()
    bas, son = int(np.argmax(ses)), int(n - np.argmax(ses[::-1]))
    parca, i = [], bas
    while i < son:
        j = i
        while j < son and ses[j] == ses[i]:
            j += 1
        uzun = j - i
        if not ses[i] and uzun > 25:  # 0,5 sn
            uzun = 15  # 0,3 sn
        parca.append(x[i * p: (i + uzun) * p])
        i = j
    kenar = np.zeros(ORNEK // 20, np.int16)
    y = np.concatenate([kenar, *parca, kenar]).astype(float)
    # TIK (sahibi 17 Ara): sessiz bağlamda (iki yanı -50 dB altı) 10 ms'lik kısa yükselme ya da sert tepe susturulur.
    q = ORNEK // 100
    m = len(y) // q
    if m > 4:
        db = 20 * np.log10(np.sqrt((y[: m * q].reshape(m, q) ** 2).mean(axis=1)) / 32768 + 1e-9)
        hp = np.abs(np.diff(y, 2))
        for i in range(2, m - 2):
            if db[i - 2] < -50 and db[i + 2] < -50 and (db[i] > -45 or hp[i * q:(i + 1) * q].max() > 1500):
                a, b, r = max(0, (i - 1) * q), min(len(y), (i + 2) * q), q // 2
                env = np.zeros(b - a)
                env[:r] = np.linspace(1, 0, r)
                env[-r:] = np.linspace(0, 1, r)
                y[a:b] *= env
    return y.astype(np.int16)


# SAHNE KAYDI (24 Ara): paketteki 'Akış: doğal' satırı hızlandırmayı ve iç sessizlik kısaltmasını kapatır; bekleyişler oyuncunundur.
DOGAL = False


def ogg(x, hedef):
    hiz = 1.0 if DOGAL else 1.25
    hedef.parent.mkdir(parents=True, exist_ok=True)
    girdi = ["-f", "s16le", "-ar", str(ORNEK), "-ac", "1", "-i", "-"]
    olc = subprocess.run(["ffmpeg", "-hide_banner", *girdi, "-af", f"atempo={hiz},loudnorm=I=-19:TP=-1.5:LRA=11:print_format=json",
                          "-f", "null", "-"], input=x.tobytes(), capture_output=True).stderr.decode(errors="replace")
    o = json.loads(olc[olc.rindex("{"): olc.rindex("}") + 1])
    filtre = (f"atempo={hiz},loudnorm=I=-19:TP=-1.5:LRA=11:measured_I={o['input_i']}:measured_TP={o['input_tp']}"
              f":measured_LRA={o['input_lra']}:measured_thresh={o['input_thresh']}:offset={o['target_offset']}:linear=true")
    if "inf" in str(o["input_i"]):  # 0,4 sn'den kısa tek sözcük: loudnorm ölçemez, düz kazanç uygulanır (22 Ara)
        y = x.astype(float) / 32768
        k = min(10 ** (-19 / 20) / max(float(np.sqrt((y ** 2).mean())), 1e-6), 10 ** (-1.5 / 20) / max(float(np.abs(y).max()), 1e-6))
        filtre = f"atempo={hiz},volume={k:.4f}"
    # CIZIRTI (sahibi 16 Ara): baş ve sonda kısa yumuşatma; kayıt sıfırdan başlayıp sıfırda biter, geçişte tık olmaz.
    sure = len(x) / ORNEK / hiz
    filtre += f",afade=t=in:d=0.02,afade=t=out:st={max(0.0, sure - 0.05):.3f}:d=0.05"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *girdi, "-af", filtre, "-ar", "24000" if DOGAL else "22050", "-ac", "1",
                    "-c:a", "libvorbis", "-b:a", "80k" if DOGAL else "32k", str(hedef)], input=x.tobytes(), check=True)


def pcm16k(dosya):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(dosya), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(float)


def perde(x):
    out = []
    for i in range(0, len(x) - 1024, 320):
        w = x[i:i + 1024] - x[i:i + 1024].mean()
        if np.sqrt((w ** 2).mean()) < 500:
            continue
        a = np.correlate(w, w, "full")[1023:]
        lo, hi = 16000 // 400, 16000 // 70
        k = lo + int(np.argmax(a[lo:hi]))
        if a[k] > 0.4 * a[0]:
            out.append(16000 / k)
    return float(np.median(out)) if out else 0.0


def en_uzun_ic_sessizlik(x):
    p = 320
    n = len(x) // p
    sesli = np.sqrt((x[: n * p].reshape(n, p) ** 2).mean(axis=1)) > 32768 * 10 ** (-40 / 20)
    if not sesli.any():
        return 0.0
    bas, son = int(np.argmax(sesli)), int(n - np.argmax(sesli[::-1]))
    en, s = 0, 0
    for v in sesli[bas:son]:
        s = 0 if v else s + 1
        en = max(en, s)
    return en * p / 16000


def denetle(dosya, ses, metin):
    x = pcm16k(dosya)
    sure = len(x) / 16000
    hz = perde(x)
    harf = len(re.findall(r"\w", metin))
    hiz = harf / sure if sure else 99
    ic = en_uzun_ic_sessizlik(x)
    kadin = ses.lower() in KADIN
    sorun = []
    if hiz > 20:
        sorun.append("hızlı")
    if sure > 1.5 and hiz < (3 if DOGAL and sure > 40 else 7):  # uzun sahnede oyuncunun susuşları sayılır (28 Ara)
        sorun.append("uzun (not okunmuş olabilir)")
    if ic > 0.5:
        sorun.append("sessizlik")
    if hz and "+" not in ses and (hz < 170 if kadin else hz >= 150):
        sorun.append("perde")
    # CIZIRTI (22 Ara): bitmiş kayıtta sondaki ek kaldıysa raporda görünsün
    if son_gurultu(x, 16000) is not None:
        sorun.append("sonda gürültü")
    return sure, hz, hiz, sorun


def kartlar(paket):
    """'## Kişiler' altındaki '- Ad: kart' satırları."""
    k, icinde = {}, False
    for s in paket.read_text(encoding="utf-8").splitlines():
        if s.startswith("## "):
            icinde = s[3:].strip().lower().startswith("kişiler")
        elif icinde and s.startswith("- ") and ":" in s:
            ad, kart = s[2:].split(":", 1)
            k[ad.strip()] = kart.strip()
    return k


def satirlar(paket):
    for s in paket.read_text(encoding="utf-8").splitlines():
        h = [c.strip() for c in s.strip().strip("|").split("|")]
        if len(h) >= 5 and h[0].endswith(".ogg"):
            yield h[0], h[1], h[2], h[3], h[4].replace("<br>", "\n"), (h[5] if len(h) > 5 else "")


def main():
    if not ANAHTAR:
        sys.exit("GEMINI ANAHTARI YOK (depo ayarları > Secrets > GEMINI_API_KEY)")
    paket = pathlib.Path(sys.argv[1])
    global DOGAL, GENEL_NOT
    if paket.exists() and re.search(r"^Dil:\s*İngilizce", paket.read_text(encoding="utf-8"), re.M): GENEL_NOT = GENEL_NOT_EN # paketteki 'Dil: İngilizce' satırı (26 Ara)
    DOGAL = bool(re.search(r"^Akış:\s*doğal", paket.read_text(encoding="utf-8"), re.M)) if paket.exists() else False
    if paket.stem == "anahtar_sina":  # her anahtarı model listesiyle dener (TTS kotası harcamaz)
        global _ak
        for i in range(len(ANAHTARLAR)):
            _ak = i
            try:
                n = len(modeller())
                print(f"ANAHTAR {i + 1}: ÇALIŞIYOR ({n} TTS modeli)")
            except Exception as e:  # noqa: BLE001
                print(f"ANAHTAR {i + 1}: HATA {getattr(e, 'code', '')} {repr(e)[:120]}")
        return
    kok = pathlib.Path("cikti") / paket.stem
    mod = modeller()
    print("TTS modelleri:", mod, "| anahtar sayısı:", len(ANAHTARLAR))
    if not mod:
        sys.exit("TTS modeli yok")
    # TEK MODEL (sahibi 16 Ara akşam): paket 'Model: <ad>' satırıyla modelini adlarsa yalnız o kullanılır; kotası bütün
    # anahtarlarda bitince paket durur, ertesi gün aynı modelle sürer (öteki modele geçmek sesi değiştiriyor).
    sabit = re.search(r"^Model:\s*(\S+)", paket.read_text(encoding="utf-8"), re.M)
    if sabit:
        if sabit.group(1) not in mod:
            sys.exit(f"Paketin modeli yok: {sabit.group(1)} (var olanlar: {mod})")
        mod = [sabit.group(1)]
        print("TEK MODEL:", mod[0])
    rapor = [f"# {paket.stem} raporu", "", "| Dosya | Konuşan | Ses | Model | Süre | Perde | Harf/sn | Durum |", "|---|---|---|---|---:|---:|---:|---|"]
    sorunlu = 0
    kart = kartlar(paket)
    tukenen = set()  # (anahtar sırası, model): günlük kotası biten
    kota_bitti = False
    for dosya, kisi, ses, ton, metin, an in satirlar(paket):
        hedef = kok / dosya
        model_adi = "önceden"
        if not hedef.exists():
            sonuc = None
            kisa = False
            for deneme in range(DENEME):
                # KOTA (15 Ara): 429'da önce aynı anahtarla öteki model (pro kotası küçük), o da bitince sıradaki anahtar.
                # Dakikalık sınırda kısa beklenir; günlük kota hepsinde bittiyse paket durur, üretilenler gönderilir.
                hatali = set()
                bekleme = 0
                while not hedef.exists() and not kota_bitti:
                    adaylar = [m for m in mod if (_ak_al(), m) not in tukenen and m not in hatali]
                    if not adaylar:
                        if any((_ak_al(), m) in tukenen for m in mod) and _ak_al() + 1 < len(ANAHTARLAR):
                            _ak_ilerle()
                            continue
                        if all((_ak_al(), m) in tukenen for m in mod):
                            kota_bitti = True
                            print("KOTA BİTTİ: bütün anahtarlarda günlük kota doldu; paket burada duruyor")
                        break
                    model = adaylar[0]
                    try:
                        ogg((lambda h: h if DOGAL else sessizlik_duzelt(h))(uret(model, ses, metin, ton, kart.get(kisi, ""), an, kisa or "3.8" in model)), hedef)  # 3.8 notu hep okuyor (22 Ara: 67 ilk denemenin 67'si): doğrudan yalnız cümle, hak ikiye katlanmaz
                        model_adi = model
                    except urllib.error.HTTPError as e:
                        govde = e.read()[:6000].decode(errors="replace")
                        print("HATA", dosya, model, f"{_ak_al() + 1}. anahtar", e.code, " ".join(re.findall(r'"quota(?:Id|Value)": "[^"]*"', govde)) or govde[:200])
                        if e.code == 429 and ("PerDay" in govde or bekleme >= 4):
                            tukenen.add((_ak_al(), model))  # bu anahtarın bu modeldeki kotası bitti
                        elif e.code == 429:
                            bekleme += 1
                            time.sleep(25)  # dakikalık sınır
                        else:
                            hatali.add(model)
                            time.sleep(3)
                    except Exception as e:  # noqa: BLE001
                        print("HATA", dosya, model, repr(e)[:200])
                        hatali.add(model)
                if not hedef.exists():
                    break
                sonuc = denetle(hedef, ses, metin)
                # YENİDEN YALNIZ GERÇEK BOZUKLUKTA (sahibi 16 Ara): not okunması; hız/perde yalnız rapora yazılır.
                if not any("uzun" in x for x in sonuc[3]):
                    break
                print("YENİDEN", dosya, sonuc[3])
                kisa = kisa or any("uzun" in x for x in sonuc[3])  # not okunduysa kısa yönergeyle dene
                if deneme < DENEME - 1:
                    hedef.unlink()
                time.sleep(2)
            if not hedef.exists():
                rapor.append(f"| {dosya} | {kisi} | {ses} | - | - | - | - | ÜRETİLEMEDİ |")
                sorunlu += 1
                continue
        sure, hz, hiz, sorun = denetle(hedef, ses, metin)
        durum = "GEÇTİ" if not sorun else "SORUN: " + ", ".join(sorun)
        sorunlu += 1 if sorun else 0
        rapor.append(f"| {dosya} | {kisi} | {ses} | {model_adi} | {sure:.2f} | {hz:.0f} | {hiz:.1f} | {durum} |")
        print(durum, dosya)
    rapor += ["", f"Sorunlu: {sorunlu}"]
    kok.mkdir(parents=True, exist_ok=True)
    (kok / "rapor.md").write_text("\n".join(rapor) + "\n", encoding="utf-8")
    print("ÖZET sorunlu:", sorunlu, "| başarılı TTS çağrısı:", URETIM, "| kota bitti:", kota_bitti)
    rapor_ek = kok / "rapor.md"
    rapor_ek.write_text(rapor_ek.read_text(encoding="utf-8") + f"Başarılı TTS çağrısı: {URETIM}; kota bitti: {kota_bitti}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
