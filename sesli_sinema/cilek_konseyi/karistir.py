#!/usr/bin/env python3
"""Çilek konseyi (kısa komedi) mikseri. Kullanım: karistir.py EFEKT_KLASORU KAYIT_KLASORU CIKTI.mp3"""
import json, pathlib, subprocess, sys
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
SR = 48000
EF, ANL, CIK = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
rng = np.random.default_rng(1866)
db = lambda d: 10 ** (d / 20)

def oku(f, a=0, b=None, kan=1):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", str(kan), "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(r, np.float32).astype(float).reshape(-1, kan)
    x = x[int(a * SR): int(b * SR) if b else None].copy()
    n = min(int(.012 * SR), len(x) // 4)
    x[:n] *= np.linspace(0, 1, n)[:, None]; x[-n:] *= np.linspace(1, 0, n)[:, None]
    return x
def suz(x, tip, f, d=2):
    return sosfilt(butter(d, f, tip, fs=SR, output="sos"), x, axis=0)
def sessizler(x, esik=-42, en=.28):
    q = SR // 100; r = np.sqrt((x[: len(x) // q * q, 0].reshape(-1, q) ** 2).mean(1)) < db(esik); o, i = [], 0
    while i < len(r):
        j = i
        while j < len(r) and r[j] == r[i]: j += 1
        if r[i] and (j - i) / 100 >= en: o.append((i / 100, j / 100))
        i = j
    return o
def oda(sure, on, koyu):
    n = int(sure * 1.3 * SR); t = np.arange(n) / SR
    h = rng.standard_normal((n, 2)) * (10 ** (-3 * t / sure))[:, None]
    h = suz(suz(h, "low", koyu), "high", 180); h[: int(on * SR)] = 0
    return h / np.sqrt((h ** 2).sum(0))
YANKI = {"kuru": None, "sokak": (oda(.5, .03, 2500), .05), "merdiven": (oda(2.3, .02, 3200), .42), "oda": (oda(.34, .005, 3600), .13), "zihin": (oda(1.8, .05, 2400), .10), "anlat": (oda(.35, .01, 3500), .04)}
L = int(110 * SR)
hat = {k: np.zeros((L, 2)) for k in ("soz", "efekt", "yatak", "muzik")}
gonder = {k: np.zeros((L, 2)) for k in YANKI}
def koy(k, x, t, kazanc=0, pan=0., yanki="kuru"):
    x = np.repeat(x, 2, 1) if x.shape[1] == 1 else x
    p = (pan + 1) * np.pi / 4
    x = x * db(kazanc) * np.array([np.cos(p), np.sin(p)]) * 2 ** .5
    i = int(t * SR); x = x[: L - i]
    hat[k][i:i + len(x)] += x; gonder[yanki][i:i + len(x)] += x
def ef(ad, a, b, t, tepe, pan=0., yanki="oda", sol=0, al=None, yu=None, kan=1):
    """Efekt: tepe değeri verilen dBFS'e getirilir."""
    x = oku(EF / f"{ad}.ogg", a, b, kan)
    if al: x = suz(x, "low", al)
    if yu: x = suz(x, "high", yu)
    if sol: n = min(int(sol * SR), len(x)); x[-n:] *= np.linspace(1, 0, n)[:, None]
    koy("efekt", x * db(tepe) / np.abs(x).max(), t, 0, pan, yanki); return t + (b - a)
def yatak(ad, a, b, t0, t1, rms, gir=1.5, cik=1.5, al=None, yu=None, kan=2, hatti="yatak", yanki="kuru"):
    """Zemin sesi: uçları birbirine karıştırılarak döndürülür."""
    x = oku(EF / f"{ad}.ogg", a, b, kan); g = int(1.0 * SR); n = int((t1 - t0) * SR)
    if al: x = suz(x, "low", al)
    if yu: x = suz(x, "high", yu)
    y = np.zeros((n + len(x), x.shape[1])); i = 0; r = np.sqrt(np.linspace(0, 1, g))[:, None]
    while i < n:
        p = x.copy(); p[-g:] *= r[::-1]
        if i: p[:g] *= r
        y[i:i + len(p)] += p; i += len(p) - g
    y = y[:n]; y *= db(rms) / np.sqrt((y ** 2).mean())
    a_, c_ = min(int(gir * SR), n), min(int(cik * SR), n)
    y[:a_] *= np.linspace(0, 1, a_)[:, None]; y[-c_:] *= np.linspace(1, 0, c_)[:, None]
    koy(hatti, y, t0, 0, 0, yanki)
def adimlar(ad, a, b, t0, t1, aralik, tepe, yanki, pan=0., yorul=0., al=None):
    """Tek tek adımlar: kayıttaki gerçek adımlar ayrılır, insan gibi düzensiz aralık ve güçle dizilir."""
    x = oku(EF / f"{ad}.ogg", a, b); x = suz(x, "low", al) if al else x
    q = SR // 100; r = np.sqrt((x[: len(x) // q * q, 0].reshape(-1, q) ** 2).mean(1)); es = r.max() * .3; v = []; i = 1
    while i < len(r) - 25:
        if r[i] > es and r[i - 1] <= es: v.append(i); i += 28
        else: i += 1
    t, k = t0, 0
    while t < t1:
        i = v[int(rng.integers(len(v)))]; p = x[max(0, (i - 2) * q): (i + 32) * q].copy()
        n = len(p) // 3; p[-n:] *= np.linspace(1, 0, n)[:, None]; p[:q] *= np.linspace(0, 1, q)[:, None]
        ilerle = (t - t0) / max(.1, t1 - t0)
        koy("efekt", p * db(tepe + rng.normal(0, 1.6) - (1.2 if k % 2 else 0)) / np.abs(p).max(), t, 0, pan + (.06 if k % 2 else -.06), yanki)
        t += aralik * (1 + yorul * ilerle) * (1 + rng.normal(0, .06)) + (rng.uniform(.5, .9) if yorul and k % 9 == 8 else 0); k += 1
def soz(x, t, mekan, pan=0., kz=0): koy("soz", x, t, kz, pan, mekan); return t + len(x) / SR
def sessizler(x, esik=-42, en=.28):
    q = SR // 100; r = np.sqrt((x[: len(x) // q * q, 0].reshape(-1, q) ** 2).mean(1)) < db(esik)
    o, i = [], 0
    while i < len(r):
        j = i
        while j < len(r) and r[j] == r[i]: j += 1
        if r[i] and (j - i) / 100 >= en: o.append((i / 100, j / 100))
        i = j
    return o
# --- sözler: dosya, (başlangıç, bitiş), minikler inceltilir (yarım ses adımı) ---
KAYIT = {"B": ("sinema_cilek_1/baba_a.ogg", 3, [(.23, 5.65), (7.2, 9.7), (11.6, 12.7), (14.2, 21.75)]),
 "G": ("sinema_cilek_1/gargara_a.ogg", -1, [(.2, 2.6), (3.62, 7.72), (7.88, 12.55), (13.28, 17.45), (19.12, 20.8), (21.9, 22.75), (23.55, 24.95)]),
 "Z": ("sinema_cilek_2/gozluklu_b.ogg", 4.5, [(.2, 5.12), (6.1, 9.0)]),
 "U": ("sinema_cilek_1/guclu_a.ogg", 3, [(.2, 4.6)]),
 "M": ("sinema_cilek_1/minnos_a.ogg", 4, [(.18, 7.2), (8.7, 10.05)])}
YER = {"B": -.1, "G": .2, "Z": -.45, "U": .5, "M": -.25}
YANKI["orman"] = (oda(.7, .03, 2600), .07); YANKI["kovuk"] = (oda(1.1, .015, 2400), .16); YANKI["uzak"] = (oda(1.6, .03, 2200), .4)
for k_ in ("orman", "kovuk", "uzak"): gonder[k_] = np.zeros((L, 2))
def sikis(x, en):
    g = sessizler(x, -40, en + .1); out, son_ = [], 0
    for a, b in g:
        if a < .1 or b > len(x) / SR - .12: continue
        k = int((a + en / 2) * SR); m = int((b - en / 2) * SR); p = x[son_:k].copy(); f = int(.01 * SR); p[-f:] *= np.linspace(1, 0, f)[:, None]
        out.append(p); son_ = m
    return np.concatenate(out + [x[son_:]])
def D(k, i, t, en=.4, kz=0, yanki="kovuk", pan=None):
    f, yarim, z = KAYIT[k]; a, b = z[i]
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(ANL / f), "-ac", "1", "-ar", str(SR), "-af", f"rubberband=pitch={2 ** (yarim / 12)}", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(r, np.float32).astype(float).reshape(-1, 1).copy(); n = int(.012 * SR); x[:n] *= np.linspace(0, 1, n)[:, None]; x[-n:] *= np.linspace(1, 0, n)[:, None]
    x = sikis(x, en); v = np.sort(np.abs(x[:, 0]))[int(len(x) * .95)]; x *= db(-13.5) / v
    koy("soz", x, t, kz, YER[k] if pan is None else pan, yanki); return t + len(x) / SR
# --- müzik: kendi bestemiz (telli çalgı, dip ses, davul) ---
def tel(nota, t, g=-17, sure=2.6, pan=0.):
    f = 440 * 2 ** ((nota - 69) / 12); n = int(sure * SR); N = int(SR / f); y = np.zeros(n); y[:N] = suz(rng.standard_normal(N)[:, None], "low", 5200)[:, 0]
    for b in range(N, n, N):
        m = min(N, n - b); o = y[b - N: b - N + m]; o1 = np.concatenate([y[max(0, b - N - 1): b - N] if b > N else [0.], o[:-1]]); y[b:b + m] = .996 * (.52 * o + .48 * o1)
    y *= np.minimum(1, np.linspace(1, 0, n) * 4); y /= np.abs(y).max(); koy("muzik", (y * db(g))[:, None], t, 0, pan, "uzak")
def davul(t, g=-9):
    n = int(1.4 * SR); z = np.arange(n) / SR; y = np.sin(2 * np.pi * (46 * z + 5 * (1 - np.exp(-z * 18)))) * np.exp(-z * 4.2) + .12 * suz(rng.standard_normal(n)[:, None], "low", 900)[:, 0] * np.exp(-z * 40)
    koy("muzik", (y / np.abs(y).max() * db(g))[:, None], t, 0, 0, "uzak")
def dip(t0, t1, g=-30, nota=38):
    n = int((t1 - t0) * SR); z = np.arange(n) / SR; f = 440 * 2 ** ((nota - 69) / 12); y = np.zeros(n)
    for k, a in ((1, 1), (1.003, .8), (1.498, .5), (2.004, .35), (3.01, .12)): y += a * np.sin(2 * np.pi * f * k * z + rng.uniform(0, 6) + .6 * np.sin(2 * np.pi * .21 * k * z))
    y *= .8 + .2 * np.sin(2 * np.pi * .13 * z); y *= np.minimum(1, z / 1.2) * np.minimum(1, (z[-1] - z) / .35); koy("muzik", (y / np.sqrt((y ** 2).mean()) * db(g))[:, None], t0)
def vurus(t, g=0):  # dizi usulü vurgu: üç ağır vuruş, telde inen ses
    for i, (d, n_) in enumerate(((0, 50), (.42, 51), (.84, 45))): davul(t + d, -8 + g - (2 if i < 2 else 0)); tel(n_, t + d, -14 + g); tel(n_ - 12, t + d, -16 + g)
    return t + 1.7
def saz(t, notalar, g=-20, v=.24):
    for n_, d in notalar:
        if n_: tel(n_, t, g, 2.2, rng.uniform(-.25, .25))
        t += d * v
    return t
isaret = {}; ADIM_SN = min(.3, len(oku(EF / 'adim1.ogg')) / SR)
def tesbih(t, g=-20): i = rng.integers(len(TANE)); x = TANE[i]; koy("efekt", x * db(g + rng.normal(0, 1)) / np.abs(x).max(), t, 0, .6, "kovuk")
_x = oku(EF / "tesbih.ogg"); _h = np.abs(_x[:, 0]); TANE = []; _i = 0; _esik = _h.max() * .35
while _i < len(_h) - SR // 5 and len(TANE) < 14:
    if _h[_i] > _esik: TANE.append(_x[max(0, _i - 200): _i + int(.09 * SR)] * np.r_[np.linspace(0, 1, 200), np.linspace(1, 0, int(.09 * SR))][-len(_x[max(0, _i - 200): _i + int(.09 * SR)]):, None]); _i += int(.25 * SR)
    else: _i += 1
def miyav(n, t, g=-13, pan=.6): ef("kedi_miyav" + n, 0, None or {"": 1.24, "_2": 1.08, "_3": .56}[n], t, g, pan, "kovuk", .05)
# 1) konsey
t = vurus(.05)
for q_ in np.arange(1.0, 5.2, .3): tesbih(q_, -17)
t = D("G", 0, 1.5, .25) + .3; t = D("G", 1, t, .35)
for q_ in (t + .15, t + .95): tesbih(q_, -16)
miyav("_3", t + 1.15); t += 1.6
saz(t - .1, ((50, 2), (51, 1), (54, 1), (55, 2), (54, 1), (51, 1), (50, 4)), -25)
t = D("G", 2, t, .25) + .1; t = D("G", 3, t, .2) + .1
# 2) kapı
isaret["kapi"] = k0 = t; dip(.6, k0 + .05, -31); ef("kapi", 0, 1.0, t, -3, -.3, "kovuk"); ef("kapi2", 0, 1.9, t + .05, -8, -.3, "kovuk"); ef("gumbur", 0, 3, t, -10, 0, "uzak", 2); t += 1.1
ef("tahta_gicirti", 0, 1.25, t - .5, -20, -.3, "kovuk")
t = D("B", 0, t, .35, 1.5) + .1; isaret["vurus1"] = t; t = vurus(t, -1) - .1
# 3) hesap
t = D("Z", 0, t, .12) - .02; isaret["kes"] = t; t = D("B", 1, t, .3, 3) + 1.0; isaret["kapadim"] = t; t = D("Z", 1, t, .3, 1) + .45
t = D("U", 0, t, .2) + .1; miyav("_2", t, -11); t += 1.2
isaret["latte"] = t; t = D("M", 0, t, .28) + .4; t = D("G", 4, t, .2) + .12; t = D("M", 1, t, .2, 1) + .6
# 4) son çilek
isaret["isirik"] = t; dip(t - .2, t + 13, -33); ef("isirik", 0, .86, t, -9, -.1, "kovuk"); ef("isirik", 0, .86, t + .9, -15, -.1, "kovuk"); t += 1.7
t = D("B", 2, t, .5) + .5; t = D("B", 3, t, .42, 1) + .1; isaret["vurus2"] = t; t = vurus(t, 0) - .1; miyav("", t, -17); t += 1.5
[ef("adim1", 0, None or ADIM_SN, t - .3 + i * .2 + rng.normal(0, .015), -25 - i * 1.2, -.3 - i * .05, "orman") for i in range(9)]; ef("tahta_gicirti", 0, 1.25, t + 1.3, -21, -.5, "kovuk"); ef("lunapark_tahta_vur_1", 0, .3, t + 2.3, -9, -.4, "kovuk"); t += 2.75
isaret["son"] = t; t = D("G", 5, t, .3, -1) + .45; t = D("G", 6, t, .4, -1) + .25
saz(t, ((57, 2), (55, 1), (54, 1), (51, 2), (50, 5)), -17, .2); bitis = t + 3.4
yatak("gece", 5, 60, 0, bitis, -43, .6, 1.5)
# --- birleştir: söz varken zemin iner ---
g = np.abs(hat["soz"]).max(1); q = SR // 50; z = np.maximum.reduceat(g, np.arange(0, L, q)) > .015
e = np.zeros(len(z)); v = 0.
for i, k_ in enumerate(z): v += ((1. if k_ else 0.) - v) * (.25 if k_ else .035); e[i] = v
e = np.interp(np.arange(L), np.arange(len(e)) * q, e)[:, None]
mix = hat["soz"] + hat["efekt"] * db(-3 * e) + (hat["yatak"] + hat["muzik"]) * db(-5 * e)
for k_, y in YANKI.items():
    if y: mix += np.stack([fftconvolve(gonder[k_][:, c], y[0][:, c])[:L] for c in (0, 1)], 1) * y[1]
mix = mix[: int(bitis * SR)]; n = int(.8 * SR); mix[-n:] *= np.linspace(1, 0, n)[:, None]
h = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"], input=mix.astype(np.float32).tobytes(), capture_output=True).stderr.decode()
lufs = float(h[h.rindex("I:"):].split()[1])
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", f"volume={-16.5 - lufs}dB,alimiter=limit=0.84:attack=3:release=80:level=false", "-b:a", "192k", CIK], input=mix.astype(np.float32).tobytes(), check=True)
print("süre", round(bitis, 1), "ölçülen", lufs, {a: round(b, 1) for a, b in isaret.items()})
json.dump({a: round(b, 2) for a, b in isaret.items()}, open(CIK + ".json", "w"))
