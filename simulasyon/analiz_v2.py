"""
Yesil Koridor v2 - uc modlu (yok / yerel / onceden) sonuc analizi
Calistirma: python analiz_v2.py
Girdi : sonuclar/v2/*.csv, sonuclar/v2/tam/*
Cikti : sonuclar/v2/ozet_v2.json, sonuclar/grafikler/v2_*.svg (PNG: svg2png.ps1)
"""
import csv
import glob
import json
import os
import statistics as st
import xml.etree.ElementTree as ET

from analiz import svg_bas, eksen_y, ceyrek, FONT, INK, INK2, GRAFIK

K = os.path.join("sonuclar", "v2")
MODLAR = ("yok", "yerel", "onceden")
AD = {"yok": "Koridor kapalı", "yerel": "Yerel öncelik (mevcut)", "onceden": "Çok kavşaklı ön-temizleme"}
RENK = {"yok": "#f47230", "yerel": "#257de0", "onceden": "#1baf7a"}
SENARYOLAR = [
    ("amb_normal", "Ambulans, normal (y=1)", "amb_normal_y1.csv"),
    ("amb_yogun", "Ambulans, yoğun (y=1,5)", "amb_yogun_y1.5.csv"),
    ("karma_normal", "Tüm acil araçlar, normal", "karma_normal_y1.csv"),
    ("karma_yogun", "Tüm acil araçlar, yoğun", "karma_yogun_y1.5.csv"),
]
r1 = lambda x: round(x, 1)  # noqa: E731


def oku(dosya):
    with open(os.path.join(K, dosya), encoding="utf-8") as f:
        satir = list(csv.DictReader(f))
    sayisal = lambda k: k.startswith(("sure_", "bekleme_", "teleport_", "eta_", "on_sure", "onceden_isik",  # noqa: E731
                                      "zaman_asimi", "isikli", "rota_m"))
    gec = []
    for s in satir:
        if s["neden"]:
            continue
        gec.append({k: (float(v) if sayisal(k) and v not in ("", "None") else v) for k, v in s.items()})
    return gec, [s for s in satir if s["neden"]]


def ozet(gec, atl):
    o = {"gecerli": len(gec), "atlanan": len(atl), "atlanan_nedenler": [s["neden"] for s in atl]}
    for m in MODLAR:
        o[f"sure_{m}_medyan"] = r1(st.median(s[f"sure_{m}"] for s in gec))
        o[f"sure_{m}_ort"] = r1(st.mean(s[f"sure_{m}"] for s in gec))
        o[f"bekleme_{m}_ort"] = r1(st.mean(s[f"bekleme_{m}"] for s in gec))
        o[f"bekleme_{m}_medyan"] = r1(st.median(s[f"bekleme_{m}"] for s in gec))
    for m in ("yerel", "onceden"):
        kaz = [s["sure_yok"] - s[f"sure_{m}"] for s in gec]
        yz = [100 * k / s["sure_yok"] for k, s in zip(kaz, gec)]
        o[f"kazanc_{m}_medyan_s"] = r1(st.median(kaz))
        o[f"kazanc_{m}_medyan_yuzde"] = r1(st.median(yz))
        o[f"kazanc_{m}_ort_s"] = r1(st.mean(kaz))
        o[f"kazanc_{m}_min_maks"] = [r1(min(kaz)), r1(max(kaz))]
        o[f"ise_yaradi_{m}"] = sum(1 for k in kaz if k > 0)
    ek = [s["sure_yerel"] - s["sure_onceden"] for s in gec]
    o["ek_kazanc_medyan_s"] = r1(st.median(ek))
    o["ek_kazanc_ort_s"] = r1(st.mean(ek))
    o["ek_kazanc_medyan_yuzde"] = r1(st.median(100 * e / s["sure_yerel"] for e, s in zip(ek, gec)))
    o["ek_kazanc_min_maks"] = [r1(min(ek)), r1(max(ek))]
    o["onceden_daha_iyi"] = sum(1 for e in ek if e > 0)
    o["esit"] = sum(1 for e in ek if e == 0)
    o["onceden_daha_kotu"] = sum(1 for e in ek if e < 0)
    o["onceden_isik_ort"] = r1(st.mean(s["onceden_isik"] for s in gec))
    o["zaman_asimi_toplam"] = int(sum(s["zaman_asimi"] for s in gec))
    eh = [s["eta_hata_ort"] for s in gec if isinstance(s["eta_hata_ort"], float)]
    os_ = [s["on_sure_ort"] for s in gec if isinstance(s["on_sure_ort"], float)]
    o["eta_hatasi_ort_s"] = r1(st.mean(eh)) if eh else None
    o["on_temizleme_suresi_ort_s"] = r1(st.mean(os_)) if os_ else None
    return o


def tip_ozet(gec):
    out = {}
    for tip in ("ambulans", "itfaiye", "polis"):
        g = [s for s in gec if s["tip"] == tip]
        if not g:
            continue
        d = {"n": len(g)}
        for m in MODLAR:
            d[f"sure_{m}_medyan"] = r1(st.median(s[f"sure_{m}"] for s in g))
        for m in ("yerel", "onceden"):
            kaz = [s["sure_yok"] - s[f"sure_{m}"] for s in g]
            d[f"kazanc_{m}_medyan_s"] = r1(st.median(kaz))
            d[f"kazanc_{m}_medyan_yuzde"] = r1(st.median(100 * k / s["sure_yok"] for k, s in zip(kaz, g)))
        d["ek_kazanc_medyan_s"] = r1(st.median(s["sure_yerel"] - s["sure_onceden"] for s in g))
        d["bekleme_yok_ort"] = r1(st.mean(s["bekleme_yok"] for s in g))
        d["bekleme_yerel_ort"] = r1(st.mean(s["bekleme_yerel"] for s in g))
        d["bekleme_onceden_ort"] = r1(st.mean(s["bekleme_onceden"] for s in g))
        ist = {}
        for s in g:
            if s.get("istasyon"):
                ist[s["istasyon"]] = ist.get(s["istasyon"], 0) + 1
        if ist:
            d["istasyonlar"] = ist
        out[tip] = d
    return out


# ---- tam saat ---------------------------------------------------------------
def tripinfo(dosya):
    return {t.get("id"): (float(t.get("depart")), float(t.get("duration")), float(t.get("waitingTime")),
                          float(t.get("timeLoss")))
            for t in ET.parse(dosya).getroot().iter("tripinfo")}


def teleport(dosya):
    return int(ET.parse(dosya).getroot().find("teleports").get("total"))


def tam(senaryo, y):
    tk = os.path.join(K, "tam")
    acil_json = os.path.join(tk, f"acil_araclar_{senaryo}_y{y}.json")
    acil = json.load(open(acil_json, encoding="utf-8")) if os.path.exists(acil_json) else {}
    seedler = sorted({int(p.rsplit("_s", 1)[1][:-4]) for p in
                      glob.glob(os.path.join(tk, f"tripinfo_{senaryo}_yok_y{y}_s*.xml"))})
    kayit = []
    for s in seedler:
        try:
            d = {m: tripinfo(os.path.join(tk, f"tripinfo_{senaryo}_{m}_y{y}_s{s}.xml")) for m in MODLAR}
            for m in MODLAR:
                teleport(os.path.join(tk, f"stats_{senaryo}_{m}_y{y}_s{s}.xml"))
        except (ET.ParseError, OSError, AttributeError):
            continue   # kosu henuz bitmemis
        acil_id = {v for m in MODLAR for v in d[m] if v.split("_")[0] in ("ambulans", "itfaiye", "polis")}
        ortak = [v for v in d["yok"] if all(v in d[m] for m in MODLAR) and v not in acil_id]
        pencere = [v for v in ortak if 0 <= d["yok"][v][0] <= 700]
        k = {"seed": s, "arac": len(ortak)}
        for m in MODLAR:
            k[f"sure_{m}"] = r1(st.mean(d[m][v][1] for v in ortak))
            k[f"bekleme_{m}"] = r1(st.mean(d[m][v][2] for v in ortak))
            k[f"kayip_{m}"] = r1(st.mean(d[m][v][3] for v in ortak))
            k[f"pencere_{m}"] = r1(st.mean(d[m][v][1] for v in pencere)) if pencere else None
            k[f"teleport_{m}"] = teleport(os.path.join(tk, f"stats_{senaryo}_{m}_y{y}_s{s}.xml"))
            r = acil.get(f"{senaryo}_{m}_y{y}_s{s}", [])
            k[f"acil_sure_{m}"] = [x.get("sure") for x in r] if isinstance(r, list) else None
            k[f"acil_teleport_{m}"] = sum(1 for x in r if x.get("teleport")) if isinstance(r, list) else None
        kayit.append(k)
    o = {"seedler": kayit, "seed_sayisi": len(kayit)}
    if not kayit:
        return o
    for m in MODLAR:
        o[f"sure_{m}_ort"] = r1(st.mean(k[f"sure_{m}"] for k in kayit))
        o[f"bekleme_{m}_ort"] = r1(st.mean(k[f"bekleme_{m}"] for k in kayit))
        o[f"kayip_{m}_ort"] = r1(st.mean(k[f"kayip_{m}"] for k in kayit))
        o[f"teleport_{m}_toplam"] = sum(k[f"teleport_{m}"] for k in kayit)
        if kayit[0][f"pencere_{m}"] is not None:
            o[f"pencere_{m}_ort"] = r1(st.mean(k[f"pencere_{m}"] for k in kayit))
        tum = [x for k in kayit for x in (k[f"acil_sure_{m}"] or []) if x is not None]
        o[f"acil_sure_{m}_medyan"] = r1(st.median(tum)) if tum else None
        o[f"acil_sayisi_{m}"] = len(tum)
    for m in ("yerel", "onceden"):
        fark = [k[f"sure_{m}"] - k["sure_yok"] for k in kayit]
        o[f"fark_{m}_ort"] = r1(st.mean(fark))
        o[f"fark_{m}_yuzde"] = r1(100 * st.mean(fark) / o["sure_yok_ort"])
        o[f"fark_{m}_min_maks"] = [r1(min(fark)), r1(max(fark))]
    fark = [k["sure_onceden"] - k["sure_yerel"] for k in kayit]
    o["fark_onceden_vs_yerel_ort"] = r1(st.mean(fark))
    o["fark_onceden_vs_yerel_min_maks"] = [r1(min(fark)), r1(max(fark))]
    return o


# ---- grafikler --------------------------------------------------------------
def lejant3(p, x, y, modlar=MODLAR):
    for i, m in enumerate(modlar):
        xx = x + i * 230
        p.append(f'<rect x="{xx}" y="{y - 10}" width="12" height="12" rx="3" fill="{RENK[m]}"/>')
        p.append(f'<text x="{xx + 18}" y="{y}" {FONT} font-size="13" fill="{INK}">{AD[m]}</text>')


def kutu3(veri, dosya):
    w, h = 1100, 540
    p = svg_bas(w, h, "Acil durum aracının varış süresi: üç mod",
                "Aynı seed, aynı araç, aynı rota · kutu: çeyrekler arası · kalın çizgi ve sayı: medyan · bıyık: en küçük–en büyük")
    lejant3(p, 24, 88)
    x0, x1, ust, alt = 90, w - 20, 115, h - 60
    ust_deger = max(max(s[f"sure_{m}"] for s in g for m in MODLAR) for _, g in veri)
    ust_deger = (int(ust_deger / 100) + 1) * 100
    ys = eksen_y(p, x0, x1, ust, alt, 0, ust_deger, 100, "Süre (sn)")
    gw = (x1 - x0) / len(veri)
    for gi, (ad, gec) in enumerate(veri):
        cx = x0 + gw * (gi + .5)
        p.append(f'<text x="{cx}" y="{alt + 28}" {FONT} font-size="13" fill="{INK}" text-anchor="middle">{ad}</text>')
        for j, m in enumerate(MODLAR):
            vals = [s[f"sure_{m}"] for s in gec]
            mn, q1, md, q3, mx = ceyrek(vals)
            bx = cx + (j - 1) * 66
            bw = 44
            p.append(f'<line x1="{bx}" x2="{bx}" y1="{ys(mx):.1f}" y2="{ys(q3):.1f}" stroke="{RENK[m]}" stroke-width="2"/>')
            p.append(f'<line x1="{bx}" x2="{bx}" y1="{ys(q1):.1f}" y2="{ys(mn):.1f}" stroke="{RENK[m]}" stroke-width="2"/>')
            p.append(f'<rect x="{bx - bw / 2}" y="{ys(q3):.1f}" width="{bw}" height="{max(ys(q1) - ys(q3), 1):.1f}" rx="4" fill="{RENK[m]}" fill-opacity="0.18" stroke="{RENK[m]}" stroke-width="2"/>')
            p.append(f'<line x1="{bx - bw / 2}" x2="{bx + bw / 2}" y1="{ys(md):.1f}" y2="{ys(md):.1f}" stroke="{RENK[m]}" stroke-width="3"/>')
            p.append(f'<text x="{bx}" y="{ys(mx) - 6:.1f}" {FONT} font-size="11" font-weight="600" fill="{INK}" text-anchor="middle">{f"{md:g}".replace(".", ",")}</text>')
    p.append("</svg>")
    open(os.path.join(GRAFIK, dosya), "w", encoding="utf-8").write("\n".join(p))


def tip_grafik(tipler, dosya):
    """tipler: [(senaryo adi, tip_ozet)] -> medyan kazanc (sn) cubuklari"""
    w, h = 1000, 500
    p = svg_bas(w, h, "Araç tipine göre medyan kazanç (koridor kapalıya göre)",
                "Deney başına kazancın medyanı (koridor kapalı − mod) · her tip ve yoğunlukta 15 deney")
    lejant3(p, 24, 88, ("yerel", "onceden"))
    x0, x1, ust, alt = 90, w - 20, 115, h - 70
    ys = eksen_y(p, x0, x1, ust, alt, 0, 120, 20, "Medyan kazanç (sn)")
    gruplar = [(f"{TIPAD[t]}", sen, d) for sen, to in tipler for t, d in to.items()]
    gw = (x1 - x0) / len(gruplar)
    for gi, (tip, sen, d) in enumerate(gruplar):
        cx = x0 + gw * (gi + .5)
        p.append(f'<text x="{cx}" y="{alt + 20}" {FONT} font-size="13" fill="{INK}" text-anchor="middle">{tip}</text>')
        if gi % 3 == 1:
            p.append(f'<text x="{cx}" y="{alt + 40}" {FONT} font-size="12" fill="{INK2}" text-anchor="middle">{sen}</text>')
        for j, m in enumerate(("yerel", "onceden")):
            v = d[f"kazanc_{m}_medyan_s"]
            bx = cx + (j - 1) * 34 + 2
            p.append(f'<rect x="{bx}" y="{ys(max(v, 0)):.1f}" width="30" height="{abs(ys(v) - ys(0)):.1f}" rx="3" fill="{RENK[m]}"/>')
            p.append(f'<text x="{bx + 15}" y="{ys(max(v, 0)) - 5:.1f}" {FONT} font-size="11" fill="{INK}" text-anchor="middle">{v:.0f}</text>')
    p.append("</svg>")
    open(os.path.join(GRAFIK, dosya), "w", encoding="utf-8").write("\n".join(p))


TIPAD = {"ambulans": "Ambulans", "itfaiye": "İtfaiye", "polis": "Polis"}


def main():
    oz = {"senaryolar": {}, "tipler": {}, "tam_saat": {}}
    veri = []
    tipler = []
    for kod, ad, dosya in SENARYOLAR:
        if not os.path.exists(os.path.join(K, dosya)):
            continue
        gec, atl = oku(dosya)
        oz["senaryolar"][kod] = {"ad": ad, **ozet(gec, atl)}
        veri.append((ad, gec))
        if kod.startswith("karma"):
            oz["tipler"][kod] = tip_ozet(gec)
            tipler.append(("normal" if "normal" in kod else "yoğun", oz["tipler"][kod]))
    for sen in ("tek", "coklu"):
        for y in ("1", "1.5"):
            oz["tam_saat"][f"{sen}_y{y}"] = tam(sen, y)
    with open(os.path.join(K, "ozet_v2.json"), "w", encoding="utf-8") as f:
        json.dump(oz, f, ensure_ascii=False, indent=2)
    if veri:
        kutu3(veri, "v2_1_uc_mod_varis_suresi.svg")
    if tipler:
        tip_grafik(tipler, "v2_2_arac_tipine_gore_kazanc.svg")
    print(json.dumps(oz, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
