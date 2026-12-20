# -*- coding: utf-8 -*-
"""Çevrimdışı çalışan gömülü SVG grafikler.  python -P kod/08_grafik.py"""
import json, pathlib

import numpy as np
import pandas as pd

OUT = pathlib.Path("cikti")
J = lambda n: json.load(open(OUT / f"{n}.json", encoding="utf-8"))
HZ, AR, KP, MD = J("hazirlik"), J("arz"), J("kpi"), J("model")
TK, HV = J("takvim_ozet"), J("hava_ozet")

AC = "var(--ch-a,#8b5cf6)"; AC2 = "var(--ch-b,#22d3ee)"; AC3 = "var(--ch-c,#f472b6)"
WARN = "var(--ch-w,#fbbf24)"; YES = "var(--ch-g,#34d399)"; GRID = "var(--ch-grid,#2a2738)"
TXT = "var(--ch-tx,#b2bed6)"; TXT2 = "var(--ch-tx2,#8793ad)"; NOTR = "#4b5878"
W = 730


def svg(w, h, ic, aria):
    return (f'<svg class="grafik" viewBox="0 0 {w} {h}" width="100%" role="img" '
            f'aria-label="{aria}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="Inter, system-ui, sans-serif">{ic}</svg>')


def yazi(x, y, t, boy=10, renk=None, hiza="start", kalin=False, dondur=None):
    r = renk or TXT2
    d = f' transform="rotate({dondur},{x:.1f},{y:.1f})"' if dondur else ""
    a = ' font-weight="600"' if kalin else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{boy}" fill="{r}" text-anchor="{hiza}"{a}{d}>{t}</text>'


def izgara(x0, x1, y0, y1, n, enb, enk=0, bicim="{:.0f}", birim="", onek=""):
    p = []
    for i in range(n + 1):
        v = enk + (enb - enk) * i / n
        y = y1 - (y1 - y0) * i / n
        p.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        p.append(yazi(x0 - 6, y + 3.2, onek + bicim.format(v).replace(".", ",") + birim, 9, TXT2, "end"))
    return "".join(p)


def tr(x, ond=0):
    return f"{x:,.{ond}f}".replace(",", " ").replace(".", ",")


def kutu(x, y, w, h, renk, rx=3, op=None):
    o = f' opacity="{op}"' if op is not None else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w,0.1):.1f}" '
            f'height="{max(h,0.1):.1f}" rx="{rx}" fill="{renk}"{o}/>')


def cizgi(pts, renk, kal=2, kesik=None):
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    k = f' stroke-dasharray="{kesik}"' if kesik else ""
    return (f'<polyline points="{d}" fill="none" stroke="{renk}" stroke-width="{kal}" '
            f'stroke-linejoin="round" stroke-linecap="round"{k}/>')


def lejant(ogeler, x, y, bosluk=150):
    p = []
    for i, (ad, renk) in enumerate(ogeler):
        cx = x + i * bosluk
        p.append(kutu(cx, y - 9, 11, 11, renk, 2.5))
        p.append(yazi(cx + 16, y, ad, 10, TXT))
    return "".join(p)


panel = pd.read_pickle(OUT / "panel.pkl")
takvim = pd.read_pickle(OUT / "takvim.pkl")
hava = pd.read_pickle(OUT / "hava.pkl")
sb = pd.read_pickle(OUT / "sefer_basina.pkl")
G = {}

# ---------------------------------------------------------------- 1 saat egrisi
def g_saat():
    t = takvim.copy()
    t["tip"] = np.where(t.secim | t.resmi_tatil, "ozel",
                np.where(t.hafta_gunu == 5, "cumartesi",
                np.where(t.hafta_gunu == 6, "pazar", "hafta ici")))
    d = panel.merge(t[["tarih", "tip"]], on="tarih")
    d = d[d.tip != "ozel"]
    gun = d.groupby("tip")["tarih"].nunique()
    e = d.groupby(["tip", "saat"])["yolcu"].sum().unstack(0)
    e = e.div(gun, axis=1) / 1e6

    x0, x1, y0, y1 = 48, W - 14, 30, 250
    enb = float(e.max().max()) * 1.12
    p = [izgara(x0, x1, y0, y1, 4, enb, bicim="{:.1f}", birim=" M")]
    px = lambda s: x0 + (x1 - x0) * s / 23
    py = lambda v: y1 - (y1 - y0) * v / enb
    for tip, renk in [("hafta ici", AC), ("cumartesi", AC2), ("pazar", AC3)]:
        p.append(cizgi([(px(s), py(e[tip].get(s, 0))) for s in range(24)], renk, 2.4))
    for s in range(0, 24, 2):
        p.append(yazi(px(s), y1 + 15, f"{s:02d}", 9, TXT2, "middle"))
    # zirveleri isaretle
    hi = e["hafta ici"]
    sab, aks = int(hi.loc[6:10].idxmax()), int(hi.loc[16:20].idxmax())
    for s, ad in [(sab, "sabah"), (aks, "akşam")]:
        p.append(f'<line x1="{px(s):.1f}" y1="{py(hi[s]):.1f}" x2="{px(s):.1f}" y2="{y1}" '
                 f'stroke="{WARN}" stroke-width="1" stroke-dasharray="3 3"/>')
        p.append(yazi(px(s), py(hi[s]) - 8, f"{ad} {s:02d}:00 · {tr(hi[s],2)} M", 9, WARN, "middle"))
    p.append(lejant([("Hafta içi", AC), ("Cumartesi", AC2), ("Pazar", AC3)], x0, y1 + 36, 110))
    fark = hi[aks] / hi[sab] - 1
    p.append(yazi(x0, y1 + 58, f"Hafta içi akşam zirvesi sabah zirvesinden %{tr(fark*100,1)} yüksek. "
                  f"Resmî tatil ve seçim günleri bu ortalamaların dışında.", 10, TXT2))
    p.append(yazi(x0, 16, "Saatlik yolcu sayısı, gün tipine göre günlük ortalama", 11, TXT, kalin=True))
    return svg(W, y1 + 74, "".join(p), "Saatlik yolcu eğrisi")


# ---------------------------------------------------------------- 2 yogunlasma
def g_yogunlasma():
    tl = panel.groupby("hat")["yolcu"].sum().sort_values(ascending=False)
    kum = (tl.cumsum() / tl.sum()).values
    x0, x1, y0, y1 = 48, W - 14, 30, 220
    n = len(kum)
    p = [izgara(x0, x1, y0, y1, 5, 100, bicim="{:.0f}", onek="%")]
    px = lambda i: x0 + (x1 - x0) * i / (n - 1)
    py = lambda v: y1 - (y1 - y0) * v / 100
    p.append(cizgi([(px(i), py(kum[i] * 100)) for i in range(n)], AC, 2.4))
    for k, renk in [(10, WARN), (50, AC2), (100, AC3)]:
        v = kum[k - 1] * 100
        p.append(f'<line x1="{px(k-1):.1f}" y1="{py(v):.1f}" x2="{px(k-1):.1f}" y2="{y1}" '
                 f'stroke="{renk}" stroke-width="1" stroke-dasharray="3 3"/>')
        p.append(f'<circle cx="{px(k-1):.1f}" cy="{py(v):.1f}" r="3.5" fill="{renk}"/>')
        p.append(yazi(px(k - 1) + 7, py(v) - 5, f"ilk {k} hat · %{tr(v,1)}", 9.5, renk))
    for i in (0, 200, 400, 600, n - 1):
        p.append(yazi(px(i), y1 + 15, str(i + 1), 9, TXT2, "middle"))
    p.append(yazi(x0, y1 + 34, f"{n} hattın tamamı. Yalnızca 50 hatta günün 24 saatinin "
                  f"hepsinde veri var; kalanlar gün içinde kesintili çalışıyor.", 10, TXT2))
    p.append(yazi(x0, 16, "Yolcunun hatlara dağılımı (birikimli pay)", 11, TXT, kalin=True))
    return svg(W, y1 + 50, "".join(p), "Hat yoğunlaşması")


# ---------------------------------------------------------------- 3 gunluk seri
def g_gunluk():
    g = panel.groupby("tarih")["yolcu"].sum() / 1e6
    t = takvim.set_index("tarih")
    x0, x1, y0, y1 = 48, W - 14, 32, 228
    enb = float(g.max()) * 1.1
    p = [izgara(x0, x1, y0, y1, 4, enb, bicim="{:.0f}", birim=" M")]
    gunler = list(g.index)
    px = lambda i: x0 + (x1 - x0) * i / (len(gunler) - 1)
    py = lambda v: y1 - (y1 - y0) * v / enb
    # ramazan golgesi
    ram = [i for i, d in enumerate(gunler) if t.loc[d, "ramazan"]]
    if ram:
        p.insert(0, kutu(px(ram[0]), y0, px(ram[-1]) - px(ram[0]), y1 - y0, AC2, 0, 0.07))
        p.append(yazi((px(ram[0]) + px(ram[-1])) / 2, y0 + 12, "Ramazan", 9, AC2, "middle"))
    p.append(cizgi([(px(i), py(v)) for i, v in enumerate(g.values)], AC, 1.8))
    isaret = [(d, ad) for d, ad in [("2023-04-23", "23 Nisan"), ("2023-05-01", "1 Mayıs"),
                                    ("2023-05-14", "Seçim 1"), ("2023-05-28", "Seçim 2")]]
    for ds, ad in isaret:
        d = pd.Timestamp(ds)
        if d not in g.index:
            continue
        i = gunler.index(d)
        renk = AC3 if "Seçim" in ad else WARN
        p.append(f'<circle cx="{px(i):.1f}" cy="{py(g[d]):.1f}" r="3.6" fill="{renk}"/>')
        yy = py(g[d]) + (16 if g[d] < g.median() else -9)
        p.append(yazi(px(i), yy, ad, 9, renk, "middle"))
    for i in range(0, len(gunler), 14):
        p.append(yazi(px(i), y1 + 15, gunler[i].strftime("%d.%m"), 9, TXT2, "middle"))
    med = g[t.loc[g.index, "calisma_gunu"].values & ~t.loc[g.index, "secim"].values].median()
    p.append(f'<line x1="{x0}" y1="{py(med):.1f}" x2="{x1}" y2="{py(med):.1f}" '
             f'stroke="{YES}" stroke-width="1" stroke-dasharray="5 4"/>')
    p.append(yazi(x1, py(med) - 5, f"çalışma günü ortancası {tr(med,2)} M", 9, YES, "end"))
    p.append(yazi(x0, y1 + 34, "Haftalık dalga hafta sonlarından geliyor. En derin iki çukur "
                  "seçim pazarları; en yüksek sıçrama 23 Nisan.", 10, TXT2))
    p.append(yazi(x0, 16, "Günlük toplam yolcu · 1 Mart – 31 Mayıs 2023", 11, TXT, kalin=True))
    return svg(W, y1 + 50, "".join(p), "Günlük yolcu serisi")


# ---------------------------------------------------------------- 4 yagis etkisi
def g_yagis():
    d = panel.groupby(["tarih", "saat"])["yolcu"].sum().reset_index()
    t = takvim[takvim.calisma_gunu & ~takvim.secim][["tarih"]]
    d = d.merge(t, on="tarih").merge(hava[["tarih", "saat", "yagisli"]], on=["tarih", "saat"])
    o = d.groupby(["saat", "yagisli"])["yolcu"].mean().unstack()
    o = o.dropna()
    fark = ((o[True] / o[False] - 1) * 100)

    x0, x1, y0, y1 = 52, W - 14, 34, 212
    enb = max(float(fark.max()), 4) * 1.2
    enk = min(float(fark.min()), -4) * 1.2
    p = []
    for i in range(5):
        v = enk + (enb - enk) * i / 4
        y = y1 - (y1 - y0) * (v - enk) / (enb - enk)
        p.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        p.append(yazi(x0 - 6, y + 3.2, f"%{tr(v,0)}", 9, TXT2, "end"))
    sifir = y1 - (y1 - y0) * (0 - enk) / (enb - enk)
    bw = (x1 - x0) / len(fark) * 0.66
    for i, (s, v) in enumerate(fark.items()):
        cx = x0 + (x1 - x0) * (i + 0.5) / len(fark)
        yv = y1 - (y1 - y0) * (v - enk) / (enb - enk)
        renk = YES if v >= 0 else AC3
        p.append(kutu(cx - bw / 2, min(yv, sifir), bw, abs(yv - sifir), renk, 2))
        if s in (8, 12, 19):
            p.append(yazi(cx, yv + (-5 if v >= 0 else 12), f"%{tr(v,1)}", 9, renk, "middle"))
        if s % 2 == 0:
            p.append(yazi(cx, y1 + 15, f"{s:02d}", 9, TXT2, "middle"))
    p.append(f'<line x1="{x0}" y1="{sifir:.1f}" x2="{x1}" y2="{sifir:.1f}" stroke="{TXT2}" stroke-width="1.2"/>')
    p.append(yazi(x0, y1 + 34, f"Yağışlı saatin yağışsız saate göre farkı, yalnızca çalışma günleri. "
                  f"{HV['yagisli_saat']} yağışlı saat ({HV['toplam_yagis_mm']:.0f} mm).", 10, TXT2))
    p.append(yazi(x0, y1 + 50, "Sabah zirvesinde yağış talebi artırıyor: yürüyen ve özel araç "
                  "kullanan işe gitmek zorunda,", 10, TXT2))
    p.append(yazi(x0, y1 + 65, "toplu taşımaya geçiyor. Akşam ve gündüz ise esnek yolculuklar "
                  "erteleniyor.", 10, TXT2))
    p.append(yazi(x0, 16, "Yağışın saatlik talebe etkisi", 11, TXT, kalin=True))
    return svg(W, y1 + 81, "".join(p), "Yağış etkisi")


# ---------------------------------------------------------------- 5 arz dogrulama
def g_arz():
    d = sorted(AR["dogrulama"], key=lambda r: -(r["oran"] or 0))
    x0, x1, y0 = 56, W - 150, 34
    bh, bo = 15, 7
    p = [yazi(x0, 16, "GTFS tarifesi ile resmî sefer sayıları ne kadar örtüşüyor?", 11, TXT, kalin=True)]
    enb = 2.8
    bir = x0 + (x1 - x0) * 1.0 / enb
    p.append(f'<rect x="{x0 + (x1-x0)*0.75/enb:.1f}" y="{y0-4}" '
             f'width="{(x1-x0)*0.5/enb:.1f}" height="{len(d)*(bh+bo)+4}" fill="{YES}" opacity="0.07"/>')
    p.append(f'<line x1="{bir:.1f}" y1="{y0-4}" x2="{bir:.1f}" y2="{y0+len(d)*(bh+bo)}" '
             f'stroke="{YES}" stroke-width="1" stroke-dasharray="4 3"/>')
    renkler = {"dogrulandi": YES, "sapma": WARN, "gtfs_bos": AC3}
    etiket = {"dogrulandi": "doğrulandı", "sapma": "sapma", "gtfs_bos": "GTFS boş"}
    for i, r in enumerate(d):
        yy = y0 + i * (bh + bo)
        o = r["oran"] or 0
        w = (x1 - x0) * min(o, enb) / enb
        renk = renkler[r["durum"]]
        p.append(kutu(x0, yy, w, bh, renk, 2.5))
        p.append(yazi(x0 - 7, yy + bh - 3, r["hat"], 9.5, TXT, "end"))
        p.append(yazi(x0 + w + 7, yy + bh - 3,
                      f"{o:.2f}×".replace(".", ",") + f"   ({r['gtfs_hafta_ici']} / {r['resmi_gunluk']:.0f})",
                      9, renk))
        p.append(yazi(x1 + 86, yy + bh - 3, etiket[r["durum"]], 9, TXT2))
    ye = y0 + len(d) * (bh + bo)
    p.append(yazi(bir, ye + 14, "tam uyum", 9, YES, "middle"))
    pay = AR["saatlik_kullanilabilir_yolcu_payi"] * 100
    p.append(yazi(x0 - 48, ye + 34, f"Yeşil bant ±%25 tolerans. Doğrulanan {len(AR['saatlik_kullanilabilir_hat'])} "
                  f"hat yolcunun %{tr(pay,1)}'ini taşıyor; saatlik arz yalnızca bu hatlarda "
                  f"kullanıldı.", 10, TXT2))
    p.append(yazi(x0 - 48, ye + 50, "Metrobüs ve otobüsler bu GTFS'te hiç yok. İETT'nin ayrı GTFS'i "
                  "Mart 2026 tarihli olduğu için nicel hesaba katılmadı.", 10, TXT2))
    return svg(W, ye + 66, "".join(p), "GTFS doğrulama")


# ---------------------------------------------------------------- 6 M3 arz-talep
def g_m3():
    d = sb[(sb.hat == "M3") & (sb.gun_tipi == "hafta ici") & sb.sefer_basina.notna()]
    d = d[d.saat.between(6, 23)].sort_values("saat")
    x0, x1, y0, y1 = 48, W - 56, 36, 218
    p = [yazi(x0, 16, "M3: sefer sayısı neredeyse düz, sefer başına yolcu beş kat oynuyor", 11, TXT, kalin=True)]
    enb_s = float(d.sefer.max()) * 2.6
    enb_y = float(d.sefer_basina.max()) * 1.18
    bw = (x1 - x0) / len(d) * 0.6
    for i in range(5):
        y = y1 - (y1 - y0) * i / 4
        p.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        p.append(yazi(x1 + 6, y + 3.2, tr(enb_y * i / 4, 0), 9, AC3))
        p.append(yazi(x0 - 6, y + 3.2, tr(enb_s * i / 4, 0), 9, AC2, "end"))
    for i, (_, r) in enumerate(d.iterrows()):
        cx = x0 + (x1 - x0) * (i + 0.5) / len(d)
        h = (y1 - y0) * r.sefer / enb_s
        p.append(kutu(cx - bw / 2, y1 - h, bw, h, AC2, 2, 0.75))
        if i % 2 == 0:
            p.append(yazi(cx, y1 + 15, f"{int(r.saat):02d}", 9, TXT2, "middle"))
    pts = [(x0 + (x1 - x0) * (i + 0.5) / len(d), y1 - (y1 - y0) * r.sefer_basina / enb_y)
           for i, (_, r) in enumerate(d.iterrows())]
    p.append(cizgi(pts, AC3, 2.4))
    enb_i = int(np.argmax(d.sefer_basina.values))
    p.append(f'<circle cx="{pts[enb_i][0]:.1f}" cy="{pts[enb_i][1]:.1f}" r="4" fill="{AC3}"/>')
    p.append(yazi(pts[enb_i][0], pts[enb_i][1] - 9,
                  f"{int(d.sefer_basina.max())} yolcu/sefer", 9.5, AC3, "middle"))
    p.append(lejant([("Planlanan sefer (sol)", AC2), ("Sefer başına yolcu (sağ)", AC3)], x0, y1 + 36, 190))
    p.append(yazi(x0, y1 + 58, "Saat 08:00'de 19 sefer 429'ar yolcu taşıyor, 18:00'de 18 sefer 690'ar. "
                  "Arz talebi takip etmiyor.", 10, TXT2))
    return svg(W, y1 + 74, "".join(p), "M3 arz ve talep")


# ---------------------------------------------------------------- 7 sabah-aksam
def g_zirve():
    d = sorted(KP["hat_karsilastirmasi"], key=lambda r: -r["aksam_sabah_farki_yuzde"])
    x0, x1, y0 = 54, W - 215, 36
    bh, bo = 13, 16
    enb = max(max(r["sabah_sefer_basina"], r["aksam_sefer_basina"]) for r in d) * 1.08
    p = [yazi(x0, 16, "Sefer başına yolcu: sabah zirvesi ile akşam zirvesi", 11, TXT, kalin=True)]
    for i, r in enumerate(d):
        yy = y0 + i * (bh * 2 + bo)
        for j, (k, renk) in enumerate([("sabah_sefer_basina", AC2), ("aksam_sefer_basina", AC3)]):
            w = (x1 - x0) * r[k] / enb
            p.append(kutu(x0, yy + j * bh, w, bh - 1.5, renk, 2))
            p.append(yazi(x0 + w + 6, yy + j * bh + bh - 4, tr(r[k], 0), 8.5, renk))
        p.append(yazi(x0 - 7, yy + bh + 2, r["hat"], 9.5, TXT, "end"))
        f = r["aksam_sabah_farki_yuzde"]
        p.append(yazi(x1 + 112, yy + bh + 2, ("%+" if f >= 0 else "%") + tr(f, 1),
                      9.5, AC3 if f > 0 else YES, "end"))
        p.append(yazi(x1 + 196, yy + bh + 2,
                      f"{r['sabah_sefer']} → {r['aksam_sefer']}", 9, TXT2, "end"))
    ye = y0 + len(d) * (bh * 2 + bo)
    p.append(yazi(x1 + 112, y0 - 8, "akşam / sabah", 8.5, TXT2, "end"))
    p.append(yazi(x1 + 196, y0 - 8, "sefer sayısı", 8.5, TXT2, "end"))
    p.append(lejant([("Sabah 07–09", AC2), ("Akşam 17–19", AC3)], x0, ye + 10, 120))
    p.append(yazi(x0 - 46, ye + 32, f"{KP['aksami_agir_hat']} hatta akşam yükü sabahtan ağır, "
                  f"ama sefer sayıları neredeyse eşit. M3'te akşam seferi sabahtan az.", 10, TXT2))
    p.append(yazi(x0 - 46, ye + 48, "Pay biniş sayısıdır, araç içi doluluk değil. Araç kapasitesi açık "
                  "veride olmadığı için hatlar birbiriyle değil, kendi içinde karşılaştırıldı.", 10, TXT2))
    return svg(W, ye + 64, "".join(p), "Sabah akşam karşılaştırması")


# ---------------------------------------------------------------- 8 model
def g_model():
    s = MD["sonuc"]
    sira = [("Geçen hafta aynı saat", "taban2", NOTR), ("Hat × gün × saat ortalaması", "taban1", NOTR),
            ("Model + hava değişkenleri", "model", WARN), ("Model (seçilen, havasız)", "model_havasiz", AC)]
    x0, x1, y0 = 210, W - 90, 34
    bh, bo = 26, 14
    enb = max(s[k]["WAPE"] for _, k, _ in sira) * 1.15
    p = [yazi(14, 16, "Mayıs ayı tahmin hatası (WAPE, düşük iyi)", 11, TXT, kalin=True)]
    for i, (ad, k, renk) in enumerate(sira):
        yy = y0 + i * (bh + bo)
        w = (x1 - x0) * s[k]["WAPE"] / enb
        p.append(kutu(x0, yy, w, bh, renk, 3))
        p.append(yazi(x0 - 8, yy + bh / 2 + 4, ad, 9.5, TXT, "end"))
        p.append(yazi(x0 + w + 8, yy + bh / 2 + 4, f"%{tr(s[k]['WAPE']*100,2)}", 10, renk, kalin=True))
    ye = y0 + len(sira) * (bh + bo)
    kz = MD["secilen_modelin_taban1_uzerine_kazanci"] * 100
    hv = MD["hava_degiskenlerini_eklemenin_etkisi"] * 100
    p.append(yazi(14, ye + 8, f"Seçilen model tabanı %{tr(kz,1)} geçiyor. Hava değişkenlerini eklemek "
                  f"hatayı %{tr(abs(hv),1)} ARTIRDI, bu yüzden modelden çıkarıldı.", 10, TXT2))
    p.append(yazi(14, ye + 24, f"Eğitim 1 Mart – 30 Nisan ({MD['egitim_gun']} gün), test 1 – 31 Mayıs "
                  f"({MD['test_gun']} gün). Gecikmeli değişken yok.", 10, TXT2))
    return svg(W, ye + 40, "".join(p), "Model karşılaştırması")


# ---------------------------------------------------------------- 9 model kesit
def g_kesit():
    oz = MD["ozel_gunler"]
    ad_ = {"olagan calisma gunu": "Olağan çalışma günü", "zirve (07-09,17-19)": "Zirve saatler",
           "yagisli saat": "Yağışlı saat", "tum test": "Tüm test ayı",
           "resmi tatil": "Resmî tatil", "secim gunu": "Seçim günü"}
    sira = ["olagan calisma gunu", "zirve (07-09,17-19)", "yagisli saat", "tum test",
            "resmi tatil", "secim gunu"]
    x0, x1, y0 = 170, W - 110, 36
    bh, bo = 12, 20
    enb = max(max(oz[k]["WAPE_model_sade"], oz[k]["WAPE_taban1"]) for k in sira) * 1.08
    p = [yazi(14, 16, "Modelin kazandığı ve kaybettiği yerler", 11, TXT, kalin=True)]
    for i, k in enumerate(sira):
        yy = y0 + i * (bh * 2 + bo)
        for j, (alan, renk) in enumerate([("WAPE_model_sade", AC), ("WAPE_taban1", NOTR)]):
            w = (x1 - x0) * oz[k][alan] / enb
            p.append(kutu(x0, yy + j * bh, w, bh - 1.5, renk, 2))
            p.append(yazi(x0 + w + 6, yy + j * bh + bh - 4, f"%{tr(oz[k][alan]*100,1)}", 8.5, renk))
        p.append(yazi(x0 - 8, yy + bh + 1, ad_[k], 9.5, TXT, "end"))
        iyi = oz[k]["WAPE_model_sade"] < oz[k]["WAPE_taban1"]
        p.append(yazi(x1 + 66, yy + bh + 1, "model iyi" if iyi else "model KÖTÜ",
                      9, YES if iyi else AC3))
    ye = y0 + len(sira) * (bh * 2 + bo)
    p.append(lejant([("Model", AC), ("Taban", NOTR)], 14, ye + 8, 90))
    p.append(yazi(14, ye + 30, "Seçim günlerinde model tabandan belirgin kötü. Eğitim döneminde hiç "
                  "seçim yok; model bu değişkeni bir kez bile 1 olarak görmedi.", 10, TXT2))
    p.append(yazi(14, ye + 46, "Örneği olmayan değişken modele yardım etmez, zarar verir.", 10, AC3))
    return svg(W, ye + 62, "".join(p), "Kesitlere göre hata")


# ---------------------------------------------------------------- 10 oneri
def g_oneri():
    d = [r for r in KP["hat_karsilastirmasi"] if r["aksam_sabah_farki_yuzde"] > 1]
    d = sorted(d, key=lambda r: -(r["aksam_sefer"] * (r["aksam_sefer_basina"] / r["sabah_sefer_basina"] - 1)))
    x0, x1, y0 = 54, W - 180, 36
    bh, bo = 20, 12
    hes = [(r["hat"], r["aksam_sefer"],
            r["aksam_sefer"] * (r["aksam_sefer_basina"] / r["sabah_sefer_basina"] - 1)) for r in d]
    enb = max(m + e for _, m, e in hes) * 1.05
    p = [yazi(14, 16, "Akşam zirvesini sabahla aynı yüke indirmek için gereken sefer", 11, TXT, kalin=True)]
    for i, (hat, mev, ek) in enumerate(hes):
        yy = y0 + i * (bh + bo)
        wm = (x1 - x0) * mev / enb
        we = (x1 - x0) * ek / enb
        p.append(kutu(x0, yy, wm, bh, AC2, 2.5))
        p.append(kutu(x0 + wm, yy, we, bh, AC3, 2.5))
        p.append(yazi(x0 - 7, yy + bh / 2 + 4, hat, 9.5, TXT, "end"))
        p.append(yazi(x0 + wm + we + 8, yy + bh / 2 + 4,
                      f"{int(mev)} + {int(round(ek))}  (%{tr(ek/mev*100,0)})", 9, AC3))
    ye = y0 + len(hes) * (bh + bo)
    kucuk = [h for h, _, _ in hes if h in ("TF2", "F1")]
    buyuk = [(h, m, e) for h, m, e in hes if h not in kucuk]
    tm, te = sum(m for _, m, _ in buyuk), sum(e for _, _, e in buyuk)
    p.append(lejant([("Mevcut 17–19 seferi", AC2), ("Gereken ek sefer", AC3)], 14, ye + 8, 170))
    p.append(yazi(14, ye + 30, f"Küçük hatlar (TF2, F1) yüzde olarak büyük görünür; metro ve tramvay "
                  f"hatlarıyla sınırlandığında ek sefer ihtiyacı {int(round(te))} / {int(tm)} = "
                  f"%{tr(te/tm*100,1)}.", 10, TXT2))
    p.append(yazi(14, ye + 46, "\"Sabahla aynı yük\" normatif bir hedeftir; gerçek planlama araç "
                  "kapasitesi ve konfor standardıyla yapılır.", 10, TXT2))
    return svg(W, ye + 62, "".join(p), "Sefer önerisi")


# ---------------------------------------------------------------- 11 bilet turu
def g_bilet():
    x0, x1, y0 = 14, W - 14, 40
    paylar = [("Tam ücretli", HZ["tam_pay"], AC), ("Ücretsiz geçiş", HZ["ucretsiz_pay"], AC2),
              ("Aktarma", HZ["aktarma_pay"], AC3)]
    p = [yazi(x0, 16, "Yolcunun bilet türüne dağılımı", 11, TXT, kalin=True)]
    bh = 30
    enb = 1.0
    acc = 0
    for ad, v, renk in paylar:
        w = (x1 - x0) * v / enb
        p.append(kutu(x0 + acc, y0, w, bh, renk, 0 if acc else 3))
        if v > 0.08:
            p.append(yazi(x0 + acc + w / 2, y0 + bh / 2 + 4, f"%{tr(v*100,1)}", 10, "#0b0a12", "middle", True))
        acc += w
    p.append(kutu(x0 + acc, y0, (x1 - x0) - acc, bh, NOTR, 3))
    p.append(yazi(x0 + acc + ((x1 - x0) - acc) / 2, y0 + bh / 2 + 4,
                  f"%{tr((1-sum(v for _,v,_ in paylar))*100,1)} diğer", 10, TXT, "middle"))
    p.append(lejant([(a, r) for a, _, r in paylar] + [("Diğer / sınıflanmamış", NOTR)], x0, y0 + 54, 150))
    p.append(yazi(x0, y0 + 80, "Satır sayısına göre ücretsiz geçiş %26, aktarma %18,4 çıkıyor; "
                  "yolcu ağırlıklı hesapta %14,5 ve %9,2. İkisi de doğru, denklemleri farklı.", 10, TXT2))
    p.append(yazi(x0, y0 + 96, "Rapor boyunca yolcu ağırlıklı pay kullanıldı: soru \"kaç kişi\", "
                  "\"kaç kayıt\" değil.", 10, TXT2))
    return svg(W, y0 + 112, "".join(p), "Bilet türü dağılımı")


for ad, fn in [("saat", g_saat), ("yogunlasma", g_yogunlasma), ("gunluk", g_gunluk),
               ("yagis", g_yagis), ("arz", g_arz), ("m3", g_m3), ("zirve", g_zirve),
               ("model", g_model), ("kesit", g_kesit), ("oneri", g_oneri), ("bilet", g_bilet)]:
    G[ad] = fn()

json.dump(G, open(OUT / "grafik.json", "w", encoding="utf-8"), ensure_ascii=False)
print("ok", len(G), "grafik")
