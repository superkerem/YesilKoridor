"""
Yesil Koridor v2 - cok kavsakli ON-TEMIZLEME ve TUM acil durum araclari
(ambulans, itfaiye, polis). yesil_koridor.py'deki fonksiyonlari kullanir,
o dosyayi DEGISTIRMEZ (yedek: yedek_2026-12-09/).

UC MOD (ayni seed, ayni arac, ayni rota):
  yok      : koridor kapali
  yerel    : mevcut sistem (yesil_koridor.py): isiga 150 m kala o isik acilir
  onceden  : yerel + cok kavsakli on-temizleme. Arac yola cikinca rotasi
             (GPS + navigasyon) bilinir. Rotadaki her isik icin varis zamani
             (ETA) hesaplanir; isik, onundeki kuyrugu ETA'dan once bosaltacak
             kadar erken yesile gecer ("yesil dalga"). Arac rotadan sapar ya da
             beklenen zamanda gelmezse (zaman asimi) o isik normale doner.

KULLANIM
  python coklu_koridor.py --deney 30 --yogunluk 1 --senaryo ambulans --cikti sonuclar/v2/amb_y1.csv
  python coklu_koridor.py --deney 45 --yogunluk 1 --senaryo karma    --cikti sonuclar/v2/karma_y1.csv
  python coklu_koridor.py --tam-deney --seedler 0 1 2 3 4 --yogunluk 1 --senaryo tek   --klasor sonuclar/v2/tam
  python coklu_koridor.py --tam-deney --seedler 0 1 2 3 4 --yogunluk 1 --senaryo coklu --klasor sonuclar/v2/tam
  python coklu_koridor.py --sapma-testi        (rotadan sapma -> koridor iptali, islevsel test)
  python coklu_koridor.py --tek --mod onceden --seed 3 --senaryo karma --gui     (izlemek icin)
"""
import argparse
import csv
import json
import math
import os
import random
import subprocess
import sys
import time
from multiprocessing import Pool

import yesil_koridor as yk
from yesil_koridor import traci

yk.SESSIZ = True   # alt sureclerde de yesil_koridor mesajlari kapali

# ---- Ayarlar (varsayimlar raporda) ----------------------------------------
CFG = "osm_duzeltilmis.sumocfg"          # yalnizca duzeltilmis isik plani
HASTANE = "1080138032"
KAYIP = 2.0            # s : kuyrugun kalkis kaybi (ilk aracin harekete gecmesi)
DOYGUN_ARALIK = 2.0    # s : serit basina araclar arasi bosalma araligi (~1800 arac/sa/serit)
EMNIYET_PAYI = 5.0     # s : kuyruk bittikten sonra arac gelene kadar birakilan pay
KUYRUK_BAKIS = 250.0   # m : isigin bu kadar gerisine kadarki araclar "bosaltilacak kuyruk"
MAKS_ONCEDEN = 60.0    # s : ETA bundan buyukse isik henuz uyarilmaz (ufuk)
ZAMAN_ASIMI_CARPAN = 1.5   # isik, beklenen ETA x 1.5 + 20 s icinde arac gelmezse normale doner
ZAMAN_ASIMI_EK = 20.0
SAPMA_SURESI = 5.0     # s : arac bilinen rotanin disinda bu kadar kalirsa koridor iptal
MAKS_SURE = 1200       # s : yesil_koridor.py ile ayni
TIPLER = ("ambulans", "itfaiye", "polis")
ARAC_ID = {"ambulans": yk.AMBULANS_ID, "itfaiye": "itfaiye_1", "polis": "polis_1"}
SESSIZ = True
OLAYLAR = []           # sapma testi icin olay kaydi


def log(t, msg):
    OLAYLAR.append(f"[{t:.0f}s] {msg}")
    if not SESSIZ:
        print(f"[{t:.0f}s] {msg}")


# ---- Arac tipleri -----------------------------------------------------------
def tipleri_hazirla():
    """Hepsi vClass=emergency. Ambulans yesil_koridor.py ile birebir ayni
    (DEFAULT_VEHTYPE kopyasi). Itfaiye/polis: boy ve ivme farkli (varsayim)."""
    yk.ambulans_tipi_hazirla()
    mevcut = traci.vehicletype.getIDList()
    if "itfaiye" not in mevcut:
        traci.vehicletype.copy("DEFAULT_VEHTYPE", "itfaiye")
        traci.vehicletype.setVehicleClass("itfaiye", "emergency")
        traci.vehicletype.setShapeClass("itfaiye", "firebrigade")
        traci.vehicletype.setColor("itfaiye", (200, 30, 30, 255))
        traci.vehicletype.setLength("itfaiye", 10.0)
        traci.vehicletype.setAccel("itfaiye", 1.5)
        traci.vehicletype.setDecel("itfaiye", 4.0)
        traci.vehicletype.setMaxSpeed("itfaiye", 25.0)
    if "polis" not in mevcut:
        traci.vehicletype.copy("DEFAULT_VEHTYPE", "polis")
        traci.vehicletype.setVehicleClass("polis", "emergency")
        traci.vehicletype.setShapeClass("polis", "police")
        traci.vehicletype.setColor("polis", (30, 60, 230, 255))
        traci.vehicletype.setLength("polis", 4.8)
        traci.vehicletype.setAccel("polis", 3.0)


def istasyonlar():
    with open("istasyonlar.json", encoding="utf-8") as f:
        liste = [s for s in json.load(f) if s["kullan"]]
    d = {}
    for s in liste:
        d.setdefault(s["tip"], []).append(s)
    return d


def istasyon_rotasi(bas, tip, seed):
    """Istasyondan rastgele ama tekrarlanabilir bir olay yerine (800-4000 m)."""
    rng = random.Random(seed)
    kenarlar = [e for e in traci.edge.getIDList()
                if not e.startswith(":") and e != bas and yk.ambulans_girebilir(e)]
    rng.shuffle(kenarlar)
    for e in kenarlar[:800]:
        try:
            r = traci.simulation.findRoute(bas, e, vType=tip)
        except traci.TraCIException:
            continue
        if r.edges and yk.HASTANE_MIN_MESAFE <= r.length <= yk.HASTANE_MAX_MESAFE:
            return list(r.edges)
    return None


def gorev_rotasi(g):
    """g['tur']: hastane_gelis / hastane_cikis / istasyon"""
    if g["tur"] == "hastane_gelis":
        return yk.hastane_rotasi(HASTANE, "gelis", g["rseed"])
    if g["tur"] == "hastane_cikis":
        return yk.hastane_rotasi(HASTANE, "cikis", g["rseed"])
    return istasyon_rotasi(g["kenar"], g["tip"], g["rseed"])


# ---- On-temizleme kontrolcusu ----------------------------------------------
class OncedenKoridor:
    def __init__(self, orijinal_program, harita):
        self.orj = orijinal_program
        self.harita = harita
        self.cift_tls = {}
        for tls, h in harita.items():
            for b in h:
                if b:
                    self.cift_tls.setdefault(b, tls)
        self.tls_dugum = {tls: {traci.edge.getToJunction(b[0]) for b in h if b}
                          for tls, h in harita.items()}
        self.aktif = {}      # tls -> isik gecis durumu (yesil_koridor ile ayni yapi)
        self.plan = {}       # arac -> bilinen rota ve isik durumlari

    # -- arac yola cikinca: GPS + navigasyon rotasi sisteme bildirilir
    def kaydet(self, v, t):
        R = list(traci.vehicle.getRoute(v))
        L = [traci.lane.getLength(f"{e}_0") for e in R]
        V = [max(traci.lane.getMaxSpeed(f"{e}_0"), 1.0) for e in R]
        C = [0.0]
        for li, vi in zip(L, V):
            C.append(C[-1] + li / vi)
        yak = {}
        for k in range(len(R) - 1):
            tls = self.cift_tls.get((R[k], R[k + 1]))
            if tls:
                yak.setdefault(tls, []).append(k)
        self.plan[v] = {"R": R, "L": L, "V": V, "C": C, "yak": yak, "idx": 0, "pos": 0.0,
                        "sapma_bas": None, "iptal": False, "durum": {}, "t0": {}, "eta0": {},
                        "onceden": 0, "zaman_asimi": 0, "eta_hata": [], "on_sure": []}
        log(t, f"{v}: rota bildirildi, {len(yak)} isik")

    def _konum(self, v, p, t):
        yol = traci.vehicle.getRoadID(v)
        if yol.startswith(":") or not yol:
            p["pos"] = p["L"][p["idx"]]
            return
        R = p["R"]
        if yol in R[p["idx"]:]:
            p["idx"] = R.index(yol, p["idx"])
            p["pos"] = traci.vehicle.getLanePosition(v)
            p["sapma_bas"] = None
            return
        if p["sapma_bas"] is None:
            p["sapma_bas"] = t
            log(t, f"{v}: bilinen rotanin disinda ({yol})")
        elif t - p["sapma_bas"] >= SAPMA_SURESI and not p["iptal"]:
            p["iptal"] = True
            for tls, d in p["durum"].items():
                if d == "onceden":
                    p["durum"][tls] = "iptal"
            log(t, f"{v}: {SAPMA_SURESI:.0f} s rota disi -> on-temizleme IPTAL")

    def _eta(self, p, k):
        i = p["idx"]
        return max(p["C"][k + 1] - (p["C"][i] + p["pos"] / p["V"][i]), 0.0)

    def _temizleme(self, v, p, k):
        """Aracin onunde, isigin KUYRUK_BAKIS m gerisine kadar rotadaki arac sayisi
        -> serit basina kuyruk -> bosalma suresi."""
        n, kalan, j = 0, KUYRUK_BAKIS, k
        while j >= p["idx"] and kalan > 0:
            e = p["R"][j]
            if j == p["idx"]:
                n += sum(1 for a in traci.edge.getLastStepVehicleIDs(e)
                         if a != v and traci.vehicle.getLanePosition(a) > p["pos"])
            else:
                n += traci.edge.getLastStepVehicleNumber(e)
            kalan -= p["L"][j]
            j -= 1
        if n == 0:
            return 0.0
        serit = max(traci.edge.getLaneNumber(p["R"][k]), 1)
        return KAYIP + DOYGUN_ARALIK * math.ceil(n / serit)

    def _durum(self, p, tls):
        ileri = p["R"][p["idx"]:]
        ciftler = set(zip(ileri, ileri[1:]))
        kenarlar = set(ileri)
        ic = set()
        dugum = self.tls_dugum[tls]
        for a in traci.vehicle.getIDList():
            yol = traci.vehicle.getRoadID(a)
            if yol.startswith(":") and yol[1:].rsplit("_", 1)[0] in dugum:
                ic |= yk._arac_hareketleri(a)
        h = self.harita[tls]
        uzunluk = len(traci.trafficlight.getRedYellowGreenState(tls))
        out = []
        for i in range(uzunluk):
            b = h[i] if i < len(h) else None
            if b and b in ciftler:
                out.append("G")
            elif b and (b[0] in kenarlar or b in ic):
                out.append("g")
            else:
                out.append("r")
        return "".join(out)

    def guncelle(self, t):
        istenen = {}    # tls -> (oncelik, mesafe/eta, durum)
        bekleyen = {}   # tls -> 150 m icindeki acil arac (kilit kurtarma icin)
        idler = set(traci.vehicle.getIDList())
        # 1) yerel oncelik: yesil_koridor.py ile birebir ayni kural
        for v in self.plan:
            if v not in idler:
                continue
            for tls, _i, mesafe, _d in traci.vehicle.getNextTLS(v):
                if mesafe <= yk.ALGILAMA_MESAFESI:
                    uz = len(traci.trafficlight.getRedYellowGreenState(tls))
                    if tls not in istenen or istenen[tls][1] > mesafe:
                        istenen[tls] = (0, mesafe, yk.koridor_durumu(v, self.harita[tls], uz))
                        bekleyen[tls] = v
                break
        # 2) on-temizleme
        for v, p in self.plan.items():
            if v not in idler:
                continue
            self._konum(v, p, t)
            for tls, ks in p["yak"].items():
                d = p["durum"].get(tls, "bekliyor")
                if p["idx"] > ks[-1]:
                    if d == "onceden":
                        p["eta_hata"].append((t - p["t0"][tls]) - p["eta0"][tls])
                        p["on_sure"].append(t - p["t0"][tls])
                    if d != "gecti":
                        p["durum"][tls] = "gecti"
                    continue
                if p["iptal"] or d in ("gecti", "zaman_asimi", "iptal"):
                    continue
                eta = self._eta(p, ks[0])
                if d == "bekliyor":
                    if eta > MAKS_ONCEDEN:
                        continue
                    gerek = self._temizleme(v, p, ks[0]) + yk.SARI_SURE + EMNIYET_PAYI
                    if eta > gerek:
                        continue
                    p["durum"][tls] = "onceden"
                    p["t0"][tls], p["eta0"][tls] = t, eta
                    p["onceden"] += 1
                    log(t, f"{v}: {tls[:30]} on-temizleme basladi (ETA {eta:.0f} s, gereken {gerek:.0f} s)")
                if t - p["t0"][tls] > ZAMAN_ASIMI_CARPAN * p["eta0"][tls] + ZAMAN_ASIMI_EK:
                    p["durum"][tls] = "zaman_asimi"
                    p["zaman_asimi"] += 1
                    log(t, f"{v}: {tls[:30]} ZAMAN ASIMI -> normal programa donuyor")
                    continue
                if tls not in istenen or (istenen[tls][0] == 1 and istenen[tls][1] > eta):
                    istenen[tls] = (1, eta, self._durum(p, tls))
        if yk.KURTARMA_ACIK:
            yk.kurtarma_uygula(t, istenen, bekleyen)
        # 3) isiklara uygula (yesil_koridor.koridor_guncelle ile ayni gecis mantigi)
        for tls in list(self.aktif):
            if tls not in istenen:
                traci.trafficlight.setProgram(tls, self.orj[tls])
                del self.aktif[tls]
                if not SESSIZ:
                    log(t, f"{tls[:30]}: koridor kapandi, normal programa donuldu")
        for tls, (_o, _m, hedef) in istenen.items():
            kayit = self.aktif.get(tls)
            if kayit is None or kayit["hedef"] != hedef:
                simdiki = traci.trafficlight.getRedYellowGreenState(tls)
                gecis = yk.sari_gecis(simdiki, hedef)
                if "y" in gecis:
                    traci.trafficlight.setRedYellowGreenState(tls, gecis)
                    self.aktif[tls] = {"hedef": hedef, "baslangic": t, "asama": "sari"}
                else:
                    traci.trafficlight.setRedYellowGreenState(tls, hedef)
                    self.aktif[tls] = {"hedef": hedef, "baslangic": t, "asama": "yesil"}
            elif kayit["asama"] == "sari" and t - kayit["baslangic"] >= yk.SARI_SURE:
                traci.trafficlight.setRedYellowGreenState(tls, kayit["hedef"])
                kayit["asama"] = "yesil"


# ---- Tek simulasyon ---------------------------------------------------------
def kos(mod, yogunluk, seed, gorevler, tam=False, tripinfo=None, istatistik=None,
        sapma_testi=False, gui=False):
    """gorevler: [{"tip","zaman","tur","kenar","rseed","id"}]. Her gorev icin sonuc doner."""
    cmd = ["sumo-gui" if gui else "sumo", "-c", CFG, "--scale", str(yogunluk),
           "--no-step-log", "true", "--no-warnings", "true",
           "--duration-log.disable", "true", "--duration-log.statistics", "false",
           "--seed", str(seed)]
    if tripinfo:
        cmd += ["--tripinfo-output", tripinfo]
    if istatistik:
        cmd += ["--statistic-output", istatistik]
    if gui:
        cmd += ["--start", "--delay", "50"]
    traci.start(cmd, stdout=None if gui else subprocess.DEVNULL)
    tls_listesi = traci.trafficlight.getIDList()
    yk.kurtarma_sifirla()
    orijinal = {t: traci.trafficlight.getProgram(t) for t in tls_listesi}
    harita = {t: yk.gelen_kenarlar(t) for t in tls_listesi}
    aktif = {}
    oc = OncedenKoridor(orijinal, harita) if mod == "onceden" else None
    dt = traci.simulation.getDeltaT()
    for g in gorevler:
        g.update({"eklendi": False, "cikis": None, "varis": None, "bekleme": 0.0,
                  "teleport": False, "isikli": None, "rota_m": None, "sapildi": False})
    son_zaman = max(g["zaman"] for g in gorevler)

    while traci.simulation.getMinExpectedNumber() > 0 or any(not g["eklendi"] for g in gorevler):
        traci.simulationStep()
        t = traci.simulation.getTime()
        if not tam and t > son_zaman + MAKS_SURE:
            break
        for g in gorevler:
            if not g["eklendi"] and t >= g["zaman"]:
                g["eklendi"] = True
                tipleri_hazirla()
                rota = gorev_rotasi(g)
                if rota is None:
                    g["rota_yok"] = True
                    continue
                rid = f"rota_{g['id']}"
                traci.route.add(rid, rota)
                traci.vehicle.add(g["id"], rid, typeID=g["tip"], depart="now", departLane="best")
                isikli_k = {b[0] for liste in harita.values() for b in liste if b}
                g["isikli"] = sum(1 for e in rota if e in isikli_k)
                g["rota_m"] = round(sum(traci.lane.getLength(f"{e}_0") for e in rota))
        kalkan = set(traci.simulation.getDepartedIDList())
        tele = set(traci.simulation.getStartingTeleportIDList())
        varan = set(traci.simulation.getArrivedIDList())
        idler = None
        for g in gorevler:
            v = g["id"]
            if v in kalkan:
                g["cikis"] = t
                if oc:
                    oc.kaydet(v, t)
                if gui:
                    try:
                        traci.gui.trackVehicle("View #0", v)
                    except traci.TraCIException:
                        pass
            if g["cikis"] is not None and g["varis"] is None:
                if v in tele:
                    g["teleport"] = True
                if v in varan:
                    g["varis"] = t
                else:
                    if idler is None:
                        idler = set(traci.vehicle.getIDList())
                    if v in idler and traci.vehicle.getSpeed(v) < 0.1:
                        g["bekleme"] += dt
                    if (sapma_testi and not g["sapildi"] and v in idler
                            and t >= g["cikis"] + 40):
                        if sapma_testi == "durma":
                            traci.vehicle.setSpeed(v, 0)
                            log(t, f"{v}: ZAMAN ASIMI TESTI - arac 120 s durduruldu (ariza/olay)")
                        else:
                            _sapma_uygula(v, t)
                        g["sapildi"] = True
                    if (sapma_testi == "durma" and g["sapildi"] and v in idler
                            and t == g["cikis"] + 160):
                        traci.vehicle.setSpeed(v, -1)
                        log(t, f"{v}: arac yeniden hareket ediyor")
        if mod == "yerel":
            yk.koridor_guncelle(t, orijinal, aktif, harita)
        elif mod == "onceden":
            oc.guncelle(t)
        if not tam and all(g["varis"] is not None or g.get("rota_yok") for g in gorevler) \
                and all(g["eklendi"] for g in gorevler):
            break
    traci.close()
    sonuc = []
    for g in gorevler:
        p = oc.plan.get(g["id"]) if oc else None
        sonuc.append({
            "id": g["id"], "tip": g["tip"], "tur": g["tur"], "zaman": g["zaman"],
            "sure": (g["varis"] - g["cikis"]) if g["varis"] is not None and g["cikis"] is not None else None,
            "bekleme": g["bekleme"], "teleport": g["teleport"], "isikli": g["isikli"],
            "rota_m": g["rota_m"],
            "onceden_isik": p["onceden"] if p else 0,
            "zaman_asimi": p["zaman_asimi"] if p else 0,
            "iptal": p["iptal"] if p else False,
            "eta_hata_ort": round(sum(p["eta_hata"]) / len(p["eta_hata"]), 1) if p and p["eta_hata"] else None,
            "on_sure_ort": round(sum(p["on_sure"]) / len(p["on_sure"]), 1) if p and p["on_sure"] else None,
            "kurtarma": yk.KURTARMA_SAYISI[0],
        })
    return sonuc


def _sapma_uygula(v, t):
    """Sapma testi: araca rotasi disinda yeni bir hedef ver (olay yeri degisti)."""
    R = traci.vehicle.getRoute(v)
    i = traci.vehicle.getRouteIndex(v)
    simdi = R[i]
    adaylar = [e for e in traci.edge.getIDList()
               if not e.startswith(":") and e not in R and yk.ambulans_girebilir(e)]
    random.Random(1).shuffle(adaylar)
    for e in adaylar[:300]:
        try:
            r = traci.simulation.findRoute(simdi, e, vType=traci.vehicle.getTypeID(v))
        except traci.TraCIException:
            continue
        kalan = set(R[i + 1:])
        if r.edges and r.length > 600 and len(kalan - set(r.edges)) >= 5:
            traci.vehicle.setRoute(v, list(r.edges))
            log(t, f"{v}: SAPMA TESTI - arac yeni hedefe yonlendirildi ({e}); sistem bunu bilmiyor")
            return
    log(t, f"{v}: sapma icin uygun hedef bulunamadi")


# ---- Deney tanimlari --------------------------------------------------------
def deney_gorevi(senaryo, i, ist):
    zaman = 120 + (i * 150) % 3000          # yesil_koridor.py deney modu ile ayni
    if senaryo == "ambulans":               # mevcut deneylerin birebir tekrari
        tur = "hastane_gelis" if i % 2 == 0 else "hastane_cikis"
        return {"tip": "ambulans", "zaman": zaman, "tur": tur, "kenar": None, "rseed": i,
                "id": ARAC_ID["ambulans"]}
    tip = TIPLER[i % 3]
    j = i // 3
    if tip == "ambulans":
        tur = "hastane_gelis" if j % 2 == 0 else "hastane_cikis"
        return {"tip": tip, "zaman": zaman, "tur": tur, "kenar": None, "rseed": i, "id": ARAC_ID[tip]}
    s = ist[tip][j % len(ist[tip])]
    return {"tip": tip, "zaman": zaman, "tur": "istasyon", "kenar": s["kenar"], "istasyon": s["ad"],
            "rseed": i, "id": ARAC_ID[tip]}


def _is(arg):
    mod, y, i, gorev = arg
    for deneme in range(3):
        try:
            return mod, i, kos(mod, y, i, [dict(gorev)])[0]
        except Exception as e:  # noqa: BLE001  (port cakismasi vb. -> tekrar dene)
            try:
                traci.close()
            except Exception:  # noqa: BLE001
                pass
            hata = repr(e)
            time.sleep(1 + deneme)
    return mod, i, {"hata": hata}


MODLAR = ("yok", "yerel", "onceden")


def deney(args):
    ist = istasyonlar()
    gorevler = {i: deney_gorevi(args.senaryo, i, ist) for i in range(args.deney)}
    isler = [(m, args.yogunluk, i, gorevler[i]) for i in range(args.deney) for m in MODLAR]
    t0 = time.time()
    sonuc = {}
    with Pool(args.is_sayisi) as pool:
        for k, (m, i, r) in enumerate(pool.imap_unordered(_is, isler), 1):
            sonuc[(i, m)] = r
            print(f"  {k}/{len(isler)} tamam ({time.time() - t0:.0f} s)", end="\r", flush=True)
    print()
    alanlar = ["deney", "tip", "tur", "istasyon", "zaman", "isikli", "rota_m"]
    for m in MODLAR:
        alanlar += [f"sure_{m}", f"bekleme_{m}", f"teleport_{m}"]
    alanlar += ["onceden_isik", "zaman_asimi", "iptal", "eta_hata_ort", "on_sure_ort", "neden"]
    satirlar = []
    for i in range(args.deney):
        g = gorevler[i]
        s = {"deney": i + 1, "tip": g["tip"], "tur": g["tur"], "istasyon": g.get("istasyon", ""),
             "zaman": g["zaman"]}
        neden = ""
        for m in MODLAR:
            r = sonuc[(i, m)]
            if "hata" in r:
                neden = neden or f"hata_{m}"
                continue
            s[f"sure_{m}"] = r["sure"]
            s[f"bekleme_{m}"] = r["bekleme"]
            s[f"teleport_{m}"] = int(r["teleport"])
            s["isikli"], s["rota_m"] = r["isikli"], r["rota_m"]
            if r["sure"] is None:
                neden = neden or f"varamadi_{m}"
            elif r["teleport"]:
                neden = neden or f"teleport_{m}"
            if m == "onceden":
                for a in ("onceden_isik", "zaman_asimi", "iptal", "eta_hata_ort", "on_sure_ort"):
                    s[a] = r[a]
        s["neden"] = neden
        satirlar.append(s)
    os.makedirs(os.path.dirname(args.cikti) or ".", exist_ok=True)
    with open(args.cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=alanlar)
        w.writeheader()
        w.writerows(satirlar)
    gec = [s for s in satirlar if not s["neden"]]
    print(f"{args.cikti}: {len(gec)} gecerli, {len(satirlar) - len(gec)} atlanan "
          f"({', '.join(s['neden'] for s in satirlar if s['neden'])})")


# ---- Tam saat kosulari (diger araclara etki) --------------------------------
COKLU_ZAMANLAR = (300, 750, 1200, 1650, 2100, 2550)   # her 7,5 dk'da bir acil arac


def tam_gorevleri(senaryo, seed, ist):
    if senaryo == "tek":   # mevcut Adim D ile ayni: 120 s'de hastaneye gelen tek ambulans
        return [{"tip": "ambulans", "zaman": 120, "tur": "hastane_gelis", "kenar": None,
                 "rseed": seed, "id": yk.AMBULANS_ID}]
    out = []
    for j, z in enumerate(COKLU_ZAMANLAR):
        tip = TIPLER[j % 3]
        g = {"tip": tip, "zaman": z, "rseed": seed * 100 + j, "id": f"{tip}_{j}", "kenar": None}
        if tip == "ambulans":
            g["tur"] = "hastane_gelis" if (j // 3) % 2 == 0 else "hastane_cikis"
        else:
            s = ist[tip][(seed + j // 3) % len(ist[tip])]
            g["tur"], g["kenar"], g["istasyon"] = "istasyon", s["kenar"], s["ad"]
        out.append(g)
    return out


def _tam_is(arg):
    mod, y, seed, senaryo, klasor = arg
    ist = istasyonlar()
    ad = f"{senaryo}_{mod}_y{y:g}_s{seed}"
    trip = os.path.join(klasor, f"tripinfo_{ad}.xml")
    stat = os.path.join(klasor, f"stats_{ad}.xml")
    for deneme in range(3):
        try:
            r = kos(mod, y, seed, tam_gorevleri(senaryo, seed, ist), tam=True,
                    tripinfo=trip, istatistik=stat)
            return ad, r
        except Exception as e:  # noqa: BLE001
            try:
                traci.close()
            except Exception:  # noqa: BLE001
                pass
            hata = repr(e)
            time.sleep(1 + deneme)
    return ad, {"hata": hata}


def tam_deney(args):
    os.makedirs(args.klasor, exist_ok=True)
    isler = [(m, args.yogunluk, s, args.senaryo, args.klasor) for s in args.seedler for m in MODLAR]
    t0 = time.time()
    out = {}
    with Pool(args.is_sayisi) as pool:
        for k, (ad, r) in enumerate(pool.imap_unordered(_tam_is, isler), 1):
            out[ad] = r
            print(f"  {k}/{len(isler)} tamam ({time.time() - t0:.0f} s)", end="\r", flush=True)
    print()
    yol = os.path.join(args.klasor, f"acil_araclar_{args.senaryo}_y{args.yogunluk:g}.json")
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{yol} yazildi")


# ---- Sapma testi ------------------------------------------------------------
def sapma_testi(args):
    global SESSIZ
    SESSIZ = False
    g = {"tip": "ambulans", "zaman": 120, "tur": "hastane_gelis", "kenar": None,
         "rseed": args.seed if args.seed is not None else 0, "id": yk.AMBULANS_ID}
    metin = []
    for tur, ad in (("sapma", "ROTADAN SAPMA"), ("durma", "ZAMAN ASIMI (arac duruyor)")):
        OLAYLAR.clear()
        print(f"\n=== {ad} TESTI ===")
        r = kos("onceden", args.yogunluk, g["rseed"], [dict(g)], sapma_testi=tur)
        print(json.dumps(r, ensure_ascii=False))
        metin += [f"=== {ad} TESTI (seed {g['rseed']}, yogunluk {args.yogunluk:g}) ==="] + OLAYLAR + \
            [json.dumps(r, ensure_ascii=False), ""]
    with open(os.path.join("sonuclar", "v2", "sapma_testi_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(metin))


def main():
    global SESSIZ
    p = argparse.ArgumentParser()
    p.add_argument("--deney", type=int, default=0)
    p.add_argument("--tam-deney", action="store_true")
    p.add_argument("--sapma-testi", action="store_true")
    p.add_argument("--tek", action="store_true")
    p.add_argument("--gui", action="store_true")
    p.add_argument("--mod", default="onceden", choices=MODLAR)
    p.add_argument("--yogunluk", type=float, default=1.0)
    p.add_argument("--senaryo", default="ambulans", choices=["ambulans", "karma", "tek", "coklu"])
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--seedler", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    p.add_argument("--cikti", default="sonuclar/v2/deney.csv")
    p.add_argument("--klasor", default="sonuclar/v2/tam")
    p.add_argument("--is-sayisi", type=int, default=10)
    args = p.parse_args()
    yk.SESSIZ = True
    os.makedirs(os.path.join("sonuclar", "v2"), exist_ok=True)
    if args.sapma_testi:
        sapma_testi(args)
    elif args.tam_deney:
        tam_deney(args)
    elif args.deney:
        deney(args)
    elif args.tek:
        SESSIZ = False
        i = args.seed or 0
        g = deney_gorevi("karma" if args.senaryo == "karma" else "ambulans", i, istasyonlar())
        print(kos(args.mod, args.yogunluk, i, [g], gui=args.gui))
        print("\n".join(OLAYLAR))


if __name__ == "__main__":
    main()
