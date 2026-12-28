#!/usr/bin/env python3
"""Sesli sinema mikseri. Kullanım: karistir.py EFEKT_KLASORU ANLATICI.ogg CIKTI.mp3
Zaman çizelgesi konuşmaların gerçek sürelerinden kurulur; mekân değişince yankı değişir."""
import json, pathlib, subprocess, sys
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
SR = 48000
EF, ANL, CIK = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
SES = pathlib.Path(__file__).resolve().parents[2] / "seslendirme/cikti/sinema_suc_ceza_1"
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
def oda(sure, on, koyu):
    n = int(sure * 1.3 * SR); t = np.arange(n) / SR
    h = rng.standard_normal((n, 2)) * (10 ** (-3 * t / sure))[:, None]
    h = suz(suz(h, "low", koyu), "high", 180); h[: int(on * SR)] = 0
    return h / np.sqrt((h ** 2).sum(0))
YANKI = {"kuru": None, "sokak": (oda(.5, .03, 2500), .05), "merdiven": (oda(2.3, .02, 3200), .42), "oda": (oda(.34, .005, 3600), .13), "zihin": (oda(1.8, .05, 2400), .10), "anlat": (oda(.35, .01, 3500), .04)}
L = int(330 * SR)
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
an = oku(ANL); s = sessizler(an); sn = len(an) / SR
ic_ = [p for p in s if p[0] > .3 and p[1] < sn - .3]
bol = sorted(sorted(ic_, key=lambda p: p[0] - p[1])[:8])
kes = [(s[0][1] if s and s[0][0] < .05 else 0)] + [v for p in bol for v in p] + [sn if not s or s[-1][1] < sn - .1 else s[-1][0]]
N = [oku(ANL, max(0, kes[2 * i] - .06), kes[2 * i + 1] + .12) for i in range(9)]
print("anlatıcı bölümleri:", [(round(kes[2 * i], 1), round(kes[2 * i + 1], 1)) for i in range(9)])
I = [oku(SES / "ic_b.ogg", a, b) for a, b in ((0, 12.5), (14.4, 20.1), (21.35, 24.9), (26.3, 29.3), (30.75, 41.0), (41.55, 43.1), (43.8, 45.7), (46.5, 56.86))]
D = [oku(SES / "oda_a.ogg", a, b) for a, b in ((.25, 6.1), (6.45, 11.95), (12.3, 15.85), (16.15, 18.45), (18.75, 20.45), (20.8, 23.7), (24.15, 29.2), (29.55, 32.5), (32.8, 37.15), (37.5, 40.45), (40.85, 45.2), (45.55, 49.0), (49.45, 52.5), (52.9, 54.25), (54.6, 57.5), (57.85, 58.5), (58.85, 65.05), (65.4, 71.8), (72.25, 74.05), (74.35, 79.4), (79.85, 82.45), (82.85, 87.3))]
RP, AP = -.18, .2  # Raskolnikov biraz solda, Alyona biraz sağda
R = lambda i, t, m="oda": soz(D[i], t, m, RP); A = lambda i, t, m="oda": soz(D[i], t, m, AP)
isaret = {}
# 1) SOKAK
bas = 0.
ef("araba", 2.4, 32, .1, -7, -.1, "sokak", 5, kan=2)
t = soz(N[0], 4.2, "anlat") + .7; yuru0 = 1.0
t = soz(I[0], t, "zihin") + .9
t = soz(N[1], t, "anlat") + .8
yuru1 = t
# 2) BİNA KAPISI, MERDİVEN
kapi = t; ef("kapidis", .2, 4.6, kapi, -11, 0, "merdiven", .4); ic = kapi + 2.6
isaret["merdiven"] = ic
m0 = ic + .9; t = soz(N[2], m0 + 1.8, "anlat") + .8
t = soz(I[1], t, "zihin") + .9; m1 = t + 1.6
t = soz(N[3], m1 + .5, "anlat") + .9
isaret["cingirak"] = t
def cingir(t, tepe, y="merdiven"): return ef("cingirak2", 15.0, 17.9, t, tepe, .1, y, 1.2, yu=900) - 1.2
t = cingir(t, -14) + 1.3
t = soz(I[2], t, "zihin") + .7
ef("surgu2", 2.0, 4.6, t, -13, .1, "merdiven", .3); t += 2.6
ef("kapi2", 5.5, 7.6, t, -17, .1, "merdiven", .3); t += 1.7
t = soz(N[4], t, "anlat") + .6
t = R(0, t, "merdiven") + .35; t = A(1, t, "merdiven") + .3; t = R(2, t, "merdiven") + 1.7
t = A(3, t, "merdiven") + .3
ef("kapi2", 7.0, 9.4, t, -16, .1, "merdiven", .3)
ef("adimoda", 10.0, 12.6, t + 1.3, -21, -.1, "oda", .3)
ef("kapan", .2, 2.6, t + 3.5, -10, .1, "oda", .5); ef("surgu1", .7, 2.7, t + 4.7, -14, .15, "oda", .2)
# 3) ODA
o0 = t + 3.7; isaret["oda"] = o0; t += 7.6
t = soz(N[5], t, "anlat") + .8; t = soz(I[3], t, "zihin") + 1.1
t = A(4, t) + .4; ef("kumas", 5.3, 7.2, t, -24, RP, "oda", .3); t += .7
ef("saat2", 0, 5.5, t + 1.6, -26, RP, "oda", 1.5); t = R(5, t) + .8
for i, ara in ((6, .4), (7, .35), (8, .5), (9, .9), (10, .4), (11, .5), (12, .15), (13, .35), (14, .5)): t = (A if i % 2 == 0 else R)(i, t) + ara
t = soz(N[6], t, "anlat") + .5; t = R(15, t) + .4
ef("anahtar2", 0, 2.4, t, -10, .2, "oda", .4); ef("adimoda", 20.0, 22.6, t + 1.8, -24, .35, "oda", .4); ef("perde", 2.2, 3.5, t + 4.0, -20, .4, "oda", .3)
t = soz(N[7], t + 1.7, "anlat") + .5; isaret["dinliyor"] = t
ef("anahtar2", 4.0, 6.6, t, -14, .5, "oda", .4, al=6000); t += 1.9
c0 = t; ef("cekmece", 5.2, 7.0, t + 1.0, -17, .5, "oda", .3, al=3200)
t = soz(I[4], t, "zihin"); ef("anahtar2", 5.0, 7.4, c0 + 5.0, -17, .5, "oda", .4, al=6000)
t = soz(I[5], t + .2, "zihin"); t = soz(I[6], t + .5, "zihin") + .4
ef("cekmece", 3.2, 5.2, t, -15, .5, "oda", .3, al=3000); ef("adimoda", 24.0, 26.3, t + 1.9, -24, .3, "oda", .4); t += 3.9
k = t; t = A(16, t); ef("para4", .4, 3.0, t - .3, -17, .1, "oda", .5); t += 2.4
t = R(17, t) + .5; t = A(18, t) + 1.2
t = R(19, t); isaret["donma"] = t; sus = t + .1; t += 2.6
t = A(20, t) + .7; t = R(21, t) + .3
ef("adimoda", 30.0, 31.6, t, -21, -.1, "oda", .3); ef("surgu2", 2.0, 3.6, t + 1.0, -13, 0, "oda", .3); ef("kapi2", 5.5, 7.6, t + 2.2, -15, 0, "oda", .3)
o1 = t + 4.0; ef("kapan", .2, 2.6, o1, -8, 0, "merdiven", .5); ef("surgu1", .7, 2.7, o1 + 1.1, -17, .1, "merdiven", .2, al=3000)
# 4) KAÇIŞ
isaret["kacis"] = o1; f0 = o1 + 1.6
adimlar("adimoda2", 0, 19, f0, f0 + 7.0, .33, -12, "merdiven"); ef("nefes2", 20, 28, f0 + .3, -27, 0, "merdiven", 1, al=5000)
d = f0 + 7.2; ef("kapidis", .2, 3.4, d, -9, 0, "sokak", .6); s1 = d + .8
t = soz(I[7], d + 2.6, "sokak", 0, 1.5) + 1.3
t = soz(N[8], t, "anlat") + 1.0; isaret["son"] = t
bitis = cingir(t, -19, "merdiven") + 3.6
# --- zeminler ---
yatak("at3", 4.3, 19, 0, kapi + 2.4, -27, 1.5, .5); yatak("meyhane", 2, 60, 0, kapi + 2.4, -42, 2, .5, al=1300)
yatak("at3", 4.3, 19, kapi + 2.2, o0, -50, .5, .5, al=350)
adimlar("adimsokak", 0, 36, yuru0, yuru1, .60, -19, "sokak")
adimlar("adimoda", 0, 50, m0, m1, .62, -17, "merdiven", 0, .35); yatak("gic2", 2, 50, m0 + .5, m1, -38, .5, .5, kan=1, hatti="efekt", yanki="merdiven")
yatak("ds4", 2, 48, o0 + .4, o1, -44, 1.5, .1, al=5000, kan=1, yanki="oda"); yatak("sinek", 12, 40, o0 + 1, sus, -49, 2, .05, kan=1)
yatak("at3", 4.3, 19, o0, sus, -52, 1, .3, al=300)
yatak("ds4", 2, 48, sus, sus + 2.6, -38, .1, .1, kan=1, yanki="oda")
yatak("at3", 4.3, 19, s1, isaret["son"], -28, .4, 4); yatak("meyhane", 5, 60, s1, isaret["son"], -42, .3, 4, al=1300)
yatak("kalp", 0, 14.6, f0, isaret["son"] - 1, -30, 1.5, 3, al=480, yu=65, kan=1); yatak("kalp", 0, 14.6, c0, k, -37, 2, 1.5, al=480, yu=65, kan=1)
yatak("celo1", 20, 100, ic, isaret["cingirak"] - .15, -40, 5, .15, al=900, hatti="muzik"); yatak("celo1", 30, 110, isaret["dinliyor"] - 3, k, -37, 5, 1.5, al=1100, hatti="muzik")
yatak("celo1", 45, 120, o1 - 1, isaret["son"] + .2, -36, 5, 1.5, al=1500, hatti="muzik")
# --- birleştir: söz varken zemin iner ---
g = np.abs(hat["soz"]).max(1); q = SR // 50; z = np.maximum.reduceat(g, np.arange(0, L, q)) > .015
e = np.zeros(len(z)); v = 0.
for i, k_ in enumerate(z): v += ((1. if k_ else 0.) - v) * (.25 if k_ else .035); e[i] = v
e = np.interp(np.arange(L), np.arange(len(e)) * q, e)[:, None]
mix = hat["soz"] + hat["efekt"] * db(-3 * e) + (hat["yatak"] + hat["muzik"]) * db(-5 * e)
for k_, y in YANKI.items():
    if y: mix += np.stack([fftconvolve(gonder[k_][:, c], y[0][:, c])[:L] for c in (0, 1)], 1) * y[1]
mix = mix[: int(bitis * SR)]; n = int(1.5 * SR); mix[-n:] *= np.linspace(1, 0, n)[:, None]
h = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"], input=mix.astype(np.float32).tobytes(), capture_output=True).stderr.decode()
lufs = float(h[h.rindex("I:"):].split()[1])
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", f"volume={-16.5 - lufs}dB,alimiter=limit=0.84:attack=3:release=80:level=false", "-b:a", "192k", CIK], input=mix.astype(np.float32).tobytes(), check=True)
print("süre", round(bitis, 1), "ölçülen", lufs, {a: round(b, 1) for a, b in isaret.items()})
json.dump({a: round(b, 2) for a, b in isaret.items()}, open(CIK + ".json", "w"))
