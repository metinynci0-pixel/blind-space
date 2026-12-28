#!/usr/bin/env python3
"""Büyücü okuluna kayıt (kısa komedi) mikseri. İkinci metin. Kullanım: karistir2.py EFEKT_KLASORU KAYIT_KLASORU CIKTI.mp3"""
import json, pathlib, subprocess, sys
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
SR = 48000
EF, ANL, CIK = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
ZAMAN = json.load(open(pathlib.Path(__file__).parent / "zaman2.json"))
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
# --- sözler ---
def sikis(x, en=.24):  # söz içindeki uzun boşluklar kısalır, sözün hızı değişmez
    g = sessizler(x, -42, en + .08); out, son_ = [], 0
    for a, b in g:
        if a < .1 or b > len(x) / SR - .12: continue
        k = int((a + en / 2) * SR); m = int((b - en / 2) * SR); p = x[son_:k].copy(); f = int(.01 * SR); p[-f:] *= np.linspace(1, 0, f)[:, None]
        out.append(p); son_ = m
    return np.concatenate(out + [x[son_:]])
def al(ad, i, en=.12): a, b = ZAMAN[ad][i]; return sikis(oku(pathlib.Path(ANL) / f"{ad}.ogg", max(0, a - .06), b + .1), en)
YANKI["salon"] = (oda(.9, .012, 3800), .10); YANKI["uzak"] = (oda(1.3, .03, 2600), .45); YANKI["karanlik"] = (oda(2.6, .02, 2200), .55)
for k_ in ("salon", "uzak", "karanlik"): gonder[k_] = np.zeros((L, 2))
MEMUR = {0, 2, 4, 6, 8, 10, 12, 13, 14, 15, 17, 18, 19, 21, 22}
def S(i, t, y="salon", kz=0): return soz(al("ikili_a", i), t, y, .16 if i in MEMUR else -.16, kz)
def K(i, t, y="salon", kz=0, en=.16): return soz(al("karanlik_b", i, en), t, y, 0, kz)
def cel(f, t, g, sure=1.6):  # çelesta benzeri çan: kendi bestemiz
    n = int(sure * SR); z = np.arange(n) / SR
    y = sum(a * np.sin(2 * np.pi * f * k * z) * np.exp(-z * c) for k, a, c in ((1, 1, 3.2), (3.98, .28, 6), (9.1, .07, 14)))
    y[:60] *= np.linspace(0, 1, 60); koy("muzik", (y * db(g))[:, None], t, 0, rng.uniform(-.3, .3), "uzak")
def ezgi(notalar, t, g=-21, v=.19):
    for n_, d in notalar:
        for x in (n_ if isinstance(n_, tuple) else (n_,)):
            if x: cel(440 * 2 ** ((x - 69) / 12), t, g - (3 if x < 72 else 0))
        t += d * v
    return t
isaret = {}
def tus(t, a=6, s=.7): ef("tus", a, a + s, t, -19, .3, "salon", .1)
def damga(t, g=-8): ef("damga", .1, 1.5, t, g, .3, "salon", .2)
# 1) ilk saniyede giriş
ezgi([((57, 81), 1), (84, 1), (88, 1), (86, 1), ((52, 83), 4)], .05, -20, .13)
t = S(0, .75, "salon", 1.5) + 0.07
t = S(1, t) + 0.07; t = S(2, t) + 0.09; t = S(3, t) + 0.09; damga(t - .1, -11); t = S(4, t + .15) + 0.09
ef("baykus3", 0, 1.6, t - .1, -17, -.45, "uzak", .3); t = S(5, t) + 0.13; t = S(6, t) + 0.07; t = S(7, t) + 0.24
tus(t - .4); t = S(8, t + .15) + 0.18; t = S(9, t) + 0.18; t = S(10, t) + 0.18; t = S(11, t) + 0.09; t = S(12, t) + 0.18
isaret["fisilti"] = t; t += .1; t = S(13, t) + 0.12; t = S(14, t) + 0.12; t = S(15, t, "salon", 1) + 0.09
# 2) karanlık gelir
isaret["gelis"] = g0 = t; ef("titrek", 1.2, 4.6, t, -17, .3, "salon", .6); ef("saskin", 1.2, 3.4, t + .25, -14, 0, "uzak", .4); ef("gumbur", 0, 6, t + .5, -7, 0, "karanlik", 3)
ef("ruzgar", 1, 8.5, t + .3, -17, -.2, "karanlik", 1.2, kan=2); t = K(0, t + 1.7, "karanlik", 1.5, .32) + 0.06
t = S(16, t, "salon", .5) + 0.45; isaret["geri"] = g1 = t
t = K(1, t, "salon", 0, .3) + 0.03; damga(t, -10); t += .3
# 3) dert büyür
t = S(17, t) + 0.09; t = K(2, t, "salon", 1) + 0.18; t = S(18, t) + 0.18
isaret["titrer"] = t; ef("gumbur", 0, 4, t + 1.2, -9, 0, "karanlik", 2); ef("titrek", 1.2, 3.6, t + 1.3, -20, .3, "salon", .5); t = K(3, t, "karanlik", 1.5) + 0.15
t = S(19, t) + 0.33; t = K(4, t, "salon", -1) + 0.36
t = S(20, t) + 0.18; t = K(5, t, "salon", 0, .2) + 0.12
t = S(21, t, "salon", 1.5) + 0.01; isaret["kepenk"] = kp = t; ef("kepenk", .3, 3.6, t - .1, -4, .2, "salon", .8); t += 1.7
isaret["itiraf"] = t; t = K(6, t, "salon", 0, .6) + 0.21
x = suz(al("ikili_a", 22), "low", 1100); koy("soz", x, t, 3, .2, "uzak"); t += len(x) / SR + .25
isaret["son"] = t; ezgi([((57, 81), 1), (84, 1), (88, 1), (87, 1), (88, 1), ((45, 69, 93), 5)], t, -20, .14); bitis = t + 2.6
# zeminler: karanlık gelince ve kepenk inince salon susar
for a, b in ((0, g0 + .5), (g1 - .2, kp + .25)):
    yatak("salon", 2, 60, a, b, -37, .1, .3, al=3200); yatak("tus", 0, 27, a, b, -45, .1, .1, al=4500, kan=1, yanki="salon"); yatak("yazici", 5, 50, a, b, -48, .1, .1, al=1600, kan=1, yanki="uzak")
yatak("salon", 2, 60, kp + .3, bitis - .6, -46, .5, 1, al=1500)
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
