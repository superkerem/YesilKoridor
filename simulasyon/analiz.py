"""
Yesil Koridor - sonuc analizi (Adim C + D + E)
Calistirma (proje klasorunde):  python analiz.py
Girdi : sonuclar/*.csv, sonuclar/tam_seed/*.xml
Cikti : sonuclar/ozet.json, sonuclar/grafikler/*.svg  (PNG'ye cevirme: svg2png.ps1)
Ek kutuphane gerektirmez.
"""
import csv
import glob
import json
import os
import re
import statistics as st
import xml.etree.ElementTree as ET

KLASOR = "sonuclar"
GRAFIK = os.path.join(KLASOR, "grafikler")
os.makedirs(GRAFIK, exist_ok=True)

SENARYOLAR = [
    ("normal", "Normal saat (yoğunluk 1)", "sonuc_normal_y1.csv", "1"),
    ("yogun", "Yoğun saat (yoğunluk 1,5)", "sonuc_yogun_y1.5.csv", "1.5"),
]
EKLER = [
    ("ek_normal", "Orijinal ışık planı, yoğunluk 1", "ek_orijinal_isik_normal_y1.csv"),
    ("ek_yogun", "Orijinal ışık planı, yoğunluk 1,5", "ek_orijinal_isik_yogun_y1.5.csv"),
]
AMB_PENCERE = (0, 700)   # s: ambulansla ayni zamanda yolda olan araclar (ambulans 120 s'de girer)


def oku(dosya):
    with open(os.path.join(KLASOR, dosya), encoding="utf-8") as f:
        satir = list(csv.DictReader(f))
    gecerli = [{k: (float(v) if k not in ("yon", "neden") and v != "" else v) for k, v in s.items()}
               for s in satir if not s["neden"]]
    atlanan = [s for s in satir if s["neden"]]
    return gecerli, atlanan


def ozetle(gecerli, atlanan):
    k = [s["sure_kapali_s"] for s in gecerli]
    a = [s["sure_acik_s"] for s in gecerli]
    kaz = [s["kazanc_s"] for s in gecerli]
    yuzde = [100 * s["kazanc_s"] / s["sure_kapali_s"] for s in gecerli]
    bk = [s["bekleme_kapali_s"] for s in gecerli]
    ba = [s["bekleme_acik_s"] for s in gecerli]
    r = lambda x: round(x, 1)  # noqa: E731
    return {
        "deney": len(gecerli) + len(atlanan), "gecerli": len(gecerli), "atlanan": len(atlanan),
        "atlanan_nedenler": [s["neden"] for s in atlanan],
        "sure_kapali_ort": r(st.mean(k)), "sure_acik_ort": r(st.mean(a)),
        "sure_kapali_medyan": r(st.median(k)), "sure_acik_medyan": r(st.median(a)),
        "kazanc_ort_s": r(st.mean(kaz)), "kazanc_medyan_s": r(st.median(kaz)),
        "kazanc_ort_yuzde": r(st.mean(yuzde)), "kazanc_medyan_yuzde": r(st.median(yuzde)),
        "kazanc_min_s": r(min(kaz)), "kazanc_maks_s": r(max(kaz)),
        "bekleme_kapali_ort": r(st.mean(bk)), "bekleme_acik_ort": r(st.mean(ba)),
        "bekleme_kapali_medyan": r(st.median(bk)), "bekleme_acik_medyan": r(st.median(ba)),
        "ise_yaradi": sum(1 for x in kaz if x > 0), "zarar": sum(1 for x in kaz if x < 0),
    }


def tripinfo(dosya):
    return {t.get("id"): (float(t.get("depart")), float(t.get("duration")), float(t.get("waitingTime")),
                          float(t.get("timeLoss")))
            for t in ET.parse(dosya).getroot().iter("tripinfo")}


def tam_analiz(y):
    sonuc = {"seedler": []}
    fark_pencere, fark_genel = [], []
    for kap in sorted(glob.glob(os.path.join(KLASOR, "tam_seed", f"tripinfo_normal_y{y}_s*.xml"))):
        s = re.search(r"_s(\d+)\.xml", kap).group(1)
        acik = kap.replace("tripinfo_normal", "tripinfo_koridor")
        tk, ta = tripinfo(kap), tripinfo(acik)
        tel = []
        for et in ("normal", "koridor"):
            t = ET.parse(os.path.join(KLASOR, "tam_seed", f"stats_{et}_y{y}_s{s}.xml")).getroot().find("teleports")
            tel.append(int(t.get("total")))
        ortak = [v for v in tk if v in ta and v != "ambulans_1"]
        pencere = [v for v in ortak if AMB_PENCERE[0] <= tk[v][0] <= AMB_PENCERE[1]]
        m = lambda d, ids, i: st.mean(d[v][i] for v in ids)  # noqa: E731
        kayit = {
            "seed": int(s), "arac": len(ortak), "pencere_arac": len(pencere),
            "genel_sure_kapali": round(m(tk, ortak, 1), 1), "genel_sure_acik": round(m(ta, ortak, 1), 1),
            "genel_bekleme_kapali": round(m(tk, ortak, 2), 1), "genel_bekleme_acik": round(m(ta, ortak, 2), 1),
            "genel_kayip_kapali": round(m(tk, ortak, 3), 1), "genel_kayip_acik": round(m(ta, ortak, 3), 1),
            "pencere_sure_kapali": round(m(tk, pencere, 1), 1), "pencere_sure_acik": round(m(ta, pencere, 1), 1),
            "teleport_kapali": tel[0], "teleport_acik": tel[1],
            "ambulans_kapali": tk.get("ambulans_1", (0, None))[1], "ambulans_acik": ta.get("ambulans_1", (0, None))[1],
        }
        sonuc["seedler"].append(kayit)
        fark_genel.append(kayit["genel_sure_acik"] - kayit["genel_sure_kapali"])
        fark_pencere.append(kayit["pencere_sure_acik"] - kayit["pencere_sure_kapali"])
    ss = sonuc["seedler"]
    for alan in ("genel_sure", "genel_bekleme", "genel_kayip", "pencere_sure"):
        sonuc[alan + "_kapali_ort"] = round(st.mean(x[alan + "_kapali"] for x in ss), 1)
        sonuc[alan + "_acik_ort"] = round(st.mean(x[alan + "_acik"] for x in ss), 1)
    sonuc["genel_fark_ort"] = round(st.mean(fark_genel), 1)
    sonuc["genel_fark_min_maks"] = [round(min(fark_genel), 1), round(max(fark_genel), 1)]
    sonuc["pencere_fark_ort"] = round(st.mean(fark_pencere), 1)
    sonuc["pencere_fark_min_maks"] = [round(min(fark_pencere), 1), round(max(fark_pencere), 1)]
    sonuc["genel_fark_yuzde"] = round(100 * sonuc["genel_fark_ort"] / sonuc["genel_sure_kapali_ort"], 1)
    sonuc["pencere_fark_yuzde"] = round(100 * sonuc["pencere_fark_ort"] / sonuc["pencere_sure_kapali_ort"], 1)
    sonuc["teleport_kapali_toplam"] = sum(x["teleport_kapali"] for x in ss)
    sonuc["teleport_acik_toplam"] = sum(x["teleport_acik"] for x in ss)
    return sonuc


# ---------------------------------------------------------------- SVG grafikler
KAPALI, ACIK = "#f47230", "#257de0"      # kategorik slot 2 / slot 1
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
FONT = 'font-family="Segoe UI, system-ui, sans-serif"'


def svg_bas(w, h, baslik, alt):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
            f'<text x="24" y="34" {FONT} font-size="20" font-weight="600" fill="{INK}">{baslik}</text>',
            f'<text x="24" y="58" {FONT} font-size="13" fill="{INK2}">{alt}</text>']


def eksen_y(p, x0, x1, ust, alt, vmin, vmax, adim, etiket):
    ys = lambda v: alt - (v - vmin) / (vmax - vmin) * (alt - ust)  # noqa: E731
    v = vmin
    while v <= vmax + 1e-9:
        y = ys(v)
        p.append(f'<line x1="{x0}" x2="{x1}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID if v != 0 else AXIS}" stroke-width="1"/>')
        p.append(f'<text x="{x0 - 8}" y="{y + 4:.1f}" {FONT} font-size="12" fill="{INK2}" text-anchor="end">{v:g}</text>')
        v += adim
    p.append(f'<text transform="translate({x0 - 46},{(ust + alt) / 2}) rotate(-90)" {FONT} font-size="12" fill="{INK2}" text-anchor="middle">{etiket}</text>')
    return ys


def lejant(p, x, y):
    for i, (renk, ad) in enumerate(((KAPALI, "Koridor kapalı"), (ACIK, "Koridor açık"))):
        xx = x + i * 150
        p.append(f'<rect x="{xx}" y="{y - 10}" width="12" height="12" rx="3" fill="{renk}"/>')
        p.append(f'<text x="{xx + 18}" y="{y}" {FONT} font-size="13" fill="{INK}">{ad}</text>')


def ceyrek(v):
    v = sorted(v)
    n = len(v)
    q = lambda f: v[0] if n == 1 else v[int(f * (n - 1))] + (f * (n - 1) % 1) * (v[min(int(f * (n - 1)) + 1, n - 1)] - v[int(f * (n - 1))])  # noqa: E731
    return q(0), q(.25), q(.5), q(.75), q(1)


def kutu_grafik(veri, dosya):
    w, h = 900, 520
    p = svg_bas(w, h, "Ambulansın hastane girişine varış süresi",
                "Her senaryoda 30 deney · kutu: çeyrekler arası · çizgi: medyan · bıyık: en küçük–en büyük · noktalar: tek tek deneyler")
    lejant(p, 24, 88)
    x0, x1, ust, alt = 90, w - 30, 115, h - 60
    ys = eksen_y(p, x0, x1, ust, alt, 0, 550, 50, "Süre (sn)")
    grup_w = (x1 - x0) / len(veri)
    for gi, (ad, gec) in enumerate(veri):
        cx = x0 + grup_w * (gi + .5)
        p.append(f'<text x="{cx}" y="{alt + 28}" {FONT} font-size="14" fill="{INK}" text-anchor="middle">{ad}</text>')
        for j, (alan, renk) in enumerate((("sure_kapali_s", KAPALI), ("sure_acik_s", ACIK))):
            vals = [s[alan] for s in gec]
            mn, q1, md, q3, mx = ceyrek(vals)
            bx = cx + (j - .5) * 130
            bw = 70
            p.append(f'<line x1="{bx}" x2="{bx}" y1="{ys(mx):.1f}" y2="{ys(q3):.1f}" stroke="{renk}" stroke-width="2"/>')
            p.append(f'<line x1="{bx}" x2="{bx}" y1="{ys(q1):.1f}" y2="{ys(mn):.1f}" stroke="{renk}" stroke-width="2"/>')
            for yv in (mn, mx):
                p.append(f'<line x1="{bx - 12}" x2="{bx + 12}" y1="{ys(yv):.1f}" y2="{ys(yv):.1f}" stroke="{renk}" stroke-width="2"/>')
            p.append(f'<rect x="{bx - bw / 2}" y="{ys(q3):.1f}" width="{bw}" height="{ys(q1) - ys(q3):.1f}" rx="4" fill="{renk}" fill-opacity="0.18" stroke="{renk}" stroke-width="2"/>')
            p.append(f'<line x1="{bx - bw / 2}" x2="{bx + bw / 2}" y1="{ys(md):.1f}" y2="{ys(md):.1f}" stroke="{renk}" stroke-width="3"/>')
            for k, v in enumerate(vals):
                jit = ((k * 37) % 21 - 10) * 1.6
                p.append(f'<circle cx="{bx + bw / 2 + 18 + jit / 2:.1f}" cy="{ys(v):.1f}" r="3" fill="{renk}" fill-opacity="0.55"/>')
            p.append(f'<text x="{bx - bw / 2 - 6}" y="{ys(md) + 4:.1f}" {FONT} font-size="12" font-weight="600" fill="{INK}" text-anchor="end">{f"{md:g}".replace(".", ",")}</text>')
    p.append("</svg>")
    open(os.path.join(GRAFIK, dosya), "w", encoding="utf-8").write("\n".join(p))


def kazanc_grafik(veri, dosya):
    w, h = 1000, 640
    p = svg_bas(w, h, "Deney başına kazanç (koridor kapalı − açık)",
                "Pozitif = koridor ambulansı hızlandırdı · kesikli çizgi: medyan kazanç · deneyler ambulansın giriş sırasıyla")
    panel_h = (h - 100) / 2
    for pi, (ad, gec) in enumerate(veri):
        ust = 90 + pi * panel_h + 22
        alt = 90 + (pi + 1) * panel_h - 24
        x0, x1 = 80, w - 30
        p.append(f'<text x="{x0}" y="{ust - 8}" {FONT} font-size="14" font-weight="600" fill="{INK}">{ad}</text>')
        ys = eksen_y(p, x0, x1, ust + 10, alt, 0, 300, 100, "Kazanç (sn)")
        n = len(gec)
        bw = (x1 - x0) / n
        for i, s in enumerate(gec):
            v = s["kazanc_s"]
            x = x0 + i * bw + 2
            y = ys(max(v, 0))
            hgt = abs(ys(v) - ys(0))
            p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 4:.1f}" height="{max(hgt, 1):.1f}" rx="3" fill="{ACIK}"/>')
            if i % 5 == 0 or i == n - 1:
                p.append(f'<text x="{x + (bw - 4) / 2:.1f}" y="{alt + 16}" {FONT} font-size="11" fill="{INK2}" text-anchor="middle">{int(s["deney"])}</text>')
        md = st.median(s["kazanc_s"] for s in gec)
        p.append(f'<line x1="{x0}" x2="{x1}" y1="{ys(md):.1f}" y2="{ys(md):.1f}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6 4"/>')
        p.append(f'<text x="{x0 + 4}" y="{ys(md) - 6:.1f}" {FONT} font-size="12" fill="{INK}">medyan {md:.0f} sn</text>')
    p.append(f'<text x="{w / 2}" y="{h - 8}" {FONT} font-size="12" fill="{INK2}" text-anchor="middle">Deney no</text>')
    p.append("</svg>")
    open(os.path.join(GRAFIK, dosya), "w", encoding="utf-8").write("\n".join(p))


def bekleme_grafik(oz, dosya):
    w, h = 900, 480
    p = svg_bas(w, h, "Ambulansın kırmızı ışıklarda/kuyrukta bekleme süresi",
                "30 deneyin ortalaması (çubuk) ve medyanı (◆) · bekleme = ambulansın hızı &lt; 0,1 m/s olduğu süre")
    lejant(p, 24, 88)
    x0, x1, ust, alt = 90, w - 30, 115, h - 60
    ys = eksen_y(p, x0, x1, ust, alt, 0, 100, 20, "Bekleme (sn)")
    grup_w = (x1 - x0) / len(oz)
    for gi, (ad, o) in enumerate(oz):
        cx = x0 + grup_w * (gi + .5)
        p.append(f'<text x="{cx}" y="{alt + 28}" {FONT} font-size="14" fill="{INK}" text-anchor="middle">{ad}</text>')
        for j, (ort, med, renk) in enumerate(((o["bekleme_kapali_ort"], o["bekleme_kapali_medyan"], KAPALI),
                                               (o["bekleme_acik_ort"], o["bekleme_acik_medyan"], ACIK))):
            bx = cx + (j - 1) * 92 + 4
            bw = 84
            p.append(f'<path d="M{bx},{ys(0)} V{ys(ort) + 4:.1f} q0,-4 4,-4 H{bx + bw - 4} q4,0 4,4 V{ys(0)} Z" fill="{renk}"/>')
            p.append(f'<text x="{bx + bw / 2}" y="{ys(ort) - 8:.1f}" {FONT} font-size="13" font-weight="600" fill="{INK}" text-anchor="middle">{f"{ort:.1f}".replace(".", ",")} sn</text>')
            my = ys(med)
            p.append(f'<path d="M{bx + bw / 2},{my - 6:.1f} l6,6 l-6,6 l-6,-6 Z" fill="#ffffff" stroke="{INK}" stroke-width="1.5"/>')
    p.append("</svg>")
    open(os.path.join(GRAFIK, dosya), "w", encoding="utf-8").write("\n".join(p))


def main():
    ozet = {"senaryolar": {}, "ekler": {}, "diger_araclar": {}}
    veri = []
    for kod, ad, dosya, y in SENARYOLAR:
        gec, atl = oku(dosya)
        ozet["senaryolar"][kod] = {"ad": ad, **ozetle(gec, atl)}
        ozet["diger_araclar"][kod] = tam_analiz(y)
        veri.append((ad, gec))
    for kod, ad, dosya in EKLER:
        gec, atl = oku(dosya)
        ozet["ekler"][kod] = {"ad": ad, **ozetle(gec, atl)}
    with open(os.path.join(KLASOR, "ozet.json"), "w", encoding="utf-8") as f:
        json.dump(ozet, f, ensure_ascii=False, indent=2)
    kutu_grafik(veri, "1_ambulans_suresi_kutu.svg")
    kazanc_grafik(veri, "2_deney_basina_kazanc.svg")
    bekleme_grafik([(ad, ozet["senaryolar"][k]) for k, ad, _, _ in SENARYOLAR], "3_ambulans_bekleme.svg")
    print(json.dumps(ozet, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
