"""
Yesil Koridor - SUMO + TraCI ile acil durum araci onceligi (prototip)

osm.sumocfg ile AYNI klasore koy ve oradan calistir.

TEK KOSU (izlemek icin, sumo-gui acilir):
    python yesil_koridor.py --koridor-yok --yogunluk 4   -> koridor KAPALI
    python yesil_koridor.py --yogunluk 4                 -> koridor ACIK

DENEY MODU (arayuzsuz, otomatik, sonuclar tablo + CSV):
    python yesil_koridor.py --deney 10 --yogunluk 7
    python yesil_koridor.py --deney 10 --yogunluk 7 --hastane YOL_ID
    -> 10 farkli ambulans (farkli zaman, farkli rota) icin koridor kapali/acik
       karsilastirmasi yapar, ortalamayi yazar, deney_sonuclari.csv kaydeder.
"""
import os
import sys
import csv
import random
import statistics
import subprocess
import argparse
import xml.etree.ElementTree as ET

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci  # noqa: E402

# ---- Ayarlar ---------------------------------------------------------------
ALGILAMA_MESAFESI = 150   # m  : ambulans isiga bu kadar yaklasinca koridor acilir
SARI_SURE = 3             # s  : yesili kesilen yonlere once verilen sari suresi
AMBULANS_ID = "ambulans_1"
HASTANE_MIN_MESAFE = 800    # m : hastane rotalari en az bu uzunlukta olsun
HASTANE_MAX_MESAFE = 4000   # m : en fazla bu uzunlukta
MAKS_SURE = 1200            # s : ambulans girdikten sonra en fazla bu kadar beklenir
                            #     (trafik kilitlenirse kosu sonsuza kadar surmesin)
SESSIZ = False            # deney modunda ayrintili mesajlari kapatir


def yaz(msg):
    if not SESSIZ:
        print(msg)


# ---- Yardimci fonksiyonlar -------------------------------------------------
def serit_to_kenar(serit):
    return serit.rsplit("_", 1)[0]   # "12345#0_1" -> "12345#0"


def gelen_kenarlar(tls):
    """Isigin her baglanti indeksi (state string'deki her harf) icin
    (geldigi yol, gittigi yol) ikilisini dondurur."""
    sonuc = []
    for baglantilar in traci.trafficlight.getControlledLinks(tls):
        if baglantilar:
            gelen, giden, _via = baglantilar[0]
            sonuc.append((serit_to_kenar(gelen), serit_to_kenar(giden)))
        else:
            sonuc.append(None)
    return sonuc


def _arac_hareketleri(arac):
    r = traci.vehicle.getRoute(arac)
    i = max(traci.vehicle.getRouteIndex(arac), 0)
    ileri = r[i:i + 6]
    return set(zip(ileri, ileri[1:]))


def _lider_zinciri(v, mesafe, en_fazla=15):
    ciftler = set()
    arac, toplam = v, 0.0
    for _ in range(en_fazla):
        lider = traci.vehicle.getLeader(arac, mesafe)
        if not lider:
            break
        lid, bosluk = lider
        toplam += max(bosluk, 0.0) + traci.vehicle.getLength(lid)
        if toplam > mesafe:
            break
        ciftler |= _arac_hareketleri(lid)
        arac = lid
    return ciftler


def onundeki_araclarin_hareketleri(v, mesafe=ALGILAMA_MESAFESI):
    """[DUZELTME 2026-12-09] Ambulansin yolunu tikayabilecek araclarin
    gidecegi hareketler ("kuyruk bosaltma"). Eski mantik yalnizca ambulansin
    ROTASINDAKI yollardan gelen hareketlere yesil veriyordu. Iki kilitlenme
    turu gozlendi:
      1) Ondeki arac ambulansin rotasindan ayriliyor (orn. U donusu) -> kirmizida
         kaliyor, ambulans arkasinda bekliyor.
      2) Ambulansin gececegi kavsagin ICINDE kalmis bir arac, gidecegi dolu
         yolun ilerisindeki kirmizi yuzunden cikamiyor -> kavsak tikali.
    Bu araclarin (ve onlerindeki kuyrugun) hareketlerine 'g' (yol vermeli
    yesil) verilir; 'g' ambulansin 'G' hareketine yol verir."""
    ciftler = _lider_zinciri(v, mesafe)
    # ambulansin mesafe icinde gececegi kavsaklar
    rota = traci.vehicle.getRoute(v)
    idx = max(traci.vehicle.getRouteIndex(v), 0)
    kalan = mesafe + traci.vehicle.getLanePosition(v)
    dugumler = set()
    for e in rota[idx:]:
        dugumler.add(traci.edge.getToJunction(e))
        kalan -= traci.lane.getLength(f"{e}_0")
        if kalan <= 0:
            break
    for arac in traci.vehicle.getIDList():
        if arac == v:
            continue
        yol = traci.vehicle.getRoadID(arac)
        if yol.startswith(":") and yol[1:].rsplit("_", 1)[0] in dugumler:
            ciftler |= _arac_hareketleri(arac) | _lider_zinciri(arac, mesafe)
    return ciftler


def koridor_durumu(v, harita, uzunluk):
    """Ambulansin bu isiktan gececegi TUM hareketlere yesil verir.
    'joinedS_...' isiklar birden fazla kavsagi tek kumandayla yonetir;
    sadece ilk giris yonune yesil verirsek ambulans ikinci kavsakta takilir."""
    rota = traci.vehicle.getRoute(v)
    idx = max(traci.vehicle.getRouteIndex(v), 0)
    ileri = rota[idx:idx + 20]
    rota_ciftleri = set(zip(ileri, ileri[1:]))
    rota_kenarlari = set(ileri)
    ondekiler = onundeki_araclarin_hareketleri(v)
    durum = []
    for i in range(uzunluk):
        b = harita[i] if i < len(harita) else None
        if b and b in rota_ciftleri:
            durum.append("G")      # ambulansin gidecegi hareket
        elif b and (b[0] in rota_kenarlari or b in ondekiler):
            durum.append("g")      # ambulansin onundeki araclar da bosalabilsin
        else:
            durum.append("r")
    return "".join(durum)


def sari_gecis(simdiki, hedef):
    """Yesilken kirmiziya donecek baglantilara once sari ver."""
    out = []
    for c, h in zip(simdiki, hedef):
        if c in "Gg" and h == "r":
            out.append("y")
        elif c in "Gg":
            out.append(c)
        elif c in "yY":
            out.append("y")
        else:
            out.append("r")
    return "".join(out)


def ambulans_tipi_hazirla():
    if "ambulans" not in traci.vehicletype.getIDList():
        traci.vehicletype.copy("DEFAULT_VEHTYPE", "ambulans")
        traci.vehicletype.setVehicleClass("ambulans", "emergency")
        traci.vehicletype.setShapeClass("ambulans", "emergency")
        traci.vehicletype.setColor("ambulans", (255, 0, 0, 255))


def ambulans_girebilir(kenar):
    """Yolun en az bir seridi acil durum araclarina acik mi?"""
    for i in range(traci.edge.getLaneNumber(kenar)):
        serit = f"{kenar}_{i}"
        izinli = traci.lane.getAllowed(serit)
        if (izinli and "emergency" in izinli) or (
                not izinli and "emergency" not in traci.lane.getDisallowed(serit)):
            return True
    return False


def hastane_rotasi(hastane, yon, seed):
    """Hastaneye gelen (yon='gelis') ya da hastaneden cikan (yon='cikis')
    rastgele ama tekrarlanabilir bir rota bulur (MIN-MAX mesafe arasi)."""
    rng = random.Random(seed)
    kenarlar = [e for e in traci.edge.getIDList()
                if not e.startswith(":") and e != hastane and ambulans_girebilir(e)]
    rng.shuffle(kenarlar)
    for e in kenarlar[:800]:
        bas, son = (e, hastane) if yon == "gelis" else (hastane, e)
        try:
            r = traci.simulation.findRoute(bas, son, vType="ambulans")
        except traci.TraCIException:
            continue
        if r.edges and HASTANE_MIN_MESAFE <= r.length <= HASTANE_MAX_MESAFE:
            return list(r.edges)
    return None


def hastane_cozumle(h):
    """--hastane bir yol ID'si ya da 'enlem,boylam' olabilir.
    Koordinat verilirse ambulansin girebilecegi en yakin yolu bulur."""
    if not h or "," not in h:
        return h
    try:
        enlem, boylam = (float(x) for x in h.split(","))
    except ValueError:
        return h
    yol, _poz, _serit = traci.simulation.convertRoad(boylam, enlem, isGeo=True,
                                                     vClass="emergency")
    yaz(f"Hastane konumu ({enlem}, {boylam}) -> en yakin yol: {yol}")
    return yol


def yol_kontrol(cfg, kenar):
    """Bir yolun ambulans hedefi olarak kullanilip kullanilamayacagini kontrol eder."""
    traci.start(["sumo", "-c", cfg, "--no-step-log", "true", "--no-warnings", "true",
                 "--duration-log.disable", "true"], stdout=subprocess.DEVNULL)
    traci.simulationStep()
    ambulans_tipi_hazirla()
    kenarlar = [e for e in traci.edge.getIDList() if not e.startswith(":")]
    print(f"\nYOL KONTROLU: {kenar}")
    if kenar not in kenarlar:
        print("  [X] Bu ID haritada YOK. Kopyalarken basinda/sonunda fazlalik olabilir.")
        traci.close()
        return
    for i in range(traci.edge.getLaneNumber(kenar)):
        serit = f"{kenar}_{i}"
        izinli = traci.lane.getAllowed(serit)
        yasak = traci.lane.getDisallowed(serit)
        print(f"  Serit {i}: uzunluk {traci.lane.getLength(serit):.0f} m, "
              f"izinli: {', '.join(izinli) if izinli else 'herkes'}, "
              f"yasak: {', '.join(yasak) if yasak else 'yok'}")
    print(f"  Ambulans girebilir mi : {'EVET' if ambulans_girebilir(kenar) else 'HAYIR'}")
    rng = random.Random(0)
    digerleri = [e for e in kenarlar if e != kenar and ambulans_girebilir(e)]
    rng.shuffle(digerleri)
    gelis = cikis = 0
    for e in digerleri[:100]:
        for bas, son in ((e, kenar), (kenar, e)):
            try:
                if traci.simulation.findRoute(bas, son, vType="ambulans").edges:
                    if son == kenar:
                        gelis += 1
                    else:
                        cikis += 1
            except traci.TraCIException:
                pass
    print(f"  Rastgele 100 yoldan BU YOLA ulasilabilen : {gelis}")
    print(f"  BU YOLDAN rastgele 100 yola ulasilabilen : {cikis}")
    if gelis > 50 and cikis > 50:
        print("  SONUC: Bu yol hedef olarak KULLANILABILIR.")
    elif gelis == 0 and cikis == 0:
        print("  SONUC: Bu yol haritanin geri kalanina BAGLI DEGIL. Baska bir yol sec.")
    else:
        print("  SONUC: Baglanti zayif (tek yonlu ya da kismen kapali). Baska bir yol daha iyi olur.")
    traci.close()


def ambulans_ekle(gelen_kenar_haritasi, hastane=None, yon="gelis", seed=0):
    """Ambulansi ekler.
    - hastane verilmisse: hastaneye gelen / hastaneden cikan bir rota kullanir
    - verilmemisse: sahnedeki araclarin en cok isikli kavsaktan gecen rotasini kullanir
    Basarili olursa rotadaki isikli yaklasim sayisini, olmazsa None dondurur."""
    ambulans_tipi_hazirla()
    isikli_kenarlar = {b[0] for liste in gelen_kenar_haritasi.values() for b in liste if b}

    if hastane:
        rota = hastane_rotasi(hastane, yon, seed)
        if rota is None:
            print("UYARI: Hastane icin uygun rota bulunamadi. Hastane yol ID'sini kontrol et.")
            return None
    else:
        adaylar = traci.vehicle.getIDList()
        if not adaylar:
            return None

        def puan(v):
            r = traci.vehicle.getRoute(v)
            return (sum(1 for e in r if e in isikli_kenarlar), len(r))

        rota = traci.vehicle.getRoute(max(adaylar, key=puan))

    traci.route.add("ambulans_rota", rota)
    traci.vehicle.add(AMBULANS_ID, "ambulans_rota", typeID="ambulans", depart="now",
                      departLane="best")
    isikli = sum(1 for e in rota if e in isikli_kenarlar)
    ne = "hastaneye GELIS" if hastane and yon == "gelis" else (
        "hastaneden CIKIS" if hastane else "rastgele rota")
    yaz(f"[{traci.simulation.getTime():.0f}s] Ambulans eklendi ({ne}). Rota {len(rota)} yol, "
        f"{isikli} isikli yaklasim iceriyor.")
    return isikli


KURTARMA_ACIK = True     # [DUZELTME 2026-12-10, kullanici onayiyla] False = eski davranis
KURTARMA_BEKLEME = 10    # s : acil arac, isigi kendisine yesilken bu kadar durursa kilit sayilir
KURTARMA_SURE = 15       # s : kilitte isik bu kadar sure normal programina birakilir
_kurtarma = {}           # tls -> {"bitis": t, "sonraki": t}  (her kosu basinda sifirlanir)
KURTARMA_SAYISI = [0]


def kurtarma_sifirla():
    _kurtarma.clear()
    KURTARMA_SAYISI[0] = 0


def kurtarma_uygula(t, istenen, bekleyen):
    """[DUZELTME 2026-12-10] Kavsak ici kilit kurtarma.
    Yogun trafikte 'joinedS' kavsak kumelerinde, koridor oncesi kavsaga girmis
    araclar koridor kirmizilari yuzunden kavsak icinde birbirine yol verip
    kilitleniyor; acil arac kendi isigi yesilken onundeki kuyrukta 250 s'ye kadar
    bekliyordu. Isigi normal programina birakmak kilidi birkac saniyede cozuyor.
    Kural: acil arac isigin 150 m icinde, isigi kendisine yesil ('G'/'g') iken
    KURTARMA_BEKLEME s'den uzun duruyorsa isik KURTARMA_SURE s normal programa
    birakilir, sonra koridor yeniden acilir. Ayni isik icin yeni kurtarma en erken
    KURTARMA_BEKLEME s sonra."""
    for tls in list(istenen):
        k = _kurtarma.get(tls)
        if k and t < k["bitis"]:
            del istenen[tls]           # kurtarma suruyor: isik normal programda
            continue
        v = bekleyen.get(tls)
        if v is None or (k and t < k["sonraki"]):
            continue
        if traci.vehicle.getSpeed(v) >= 0.1 or traci.vehicle.getWaitingTime(v) < KURTARMA_BEKLEME:
            continue
        # onundeki kuyrugun TAMAMI duruyor ve kuyruk basi da KURTARMA_BEKLEME s'dir
        # duruyor olmali; kuyruk bosaliyorsa (bas arac hareketliyse) kilit degil.
        # Onunde arac yoksa (acil arac kavsak icinde, yesilde duruyorsa) da kilit.
        arac, kilit = v, True
        for _ in range(20):
            lider = traci.vehicle.getLeader(arac, 100)
            if not lider:
                break
            arac = lider[0]
            if traci.vehicle.getSpeed(arac) >= 0.1:
                kilit = False
                break
        if not kilit or traci.vehicle.getWaitingTime(arac) < KURTARMA_BEKLEME:
            continue
        sonraki = traci.vehicle.getNextTLS(v)
        if not sonraki or sonraki[0][0] != tls or sonraki[0][3] not in "Gg":
            continue                   # arac kirmizida bekliyor: kilit degil
        _kurtarma[tls] = {"bitis": t + KURTARMA_SURE,
                          "sonraki": t + KURTARMA_SURE + KURTARMA_BEKLEME}
        KURTARMA_SAYISI[0] += 1
        yaz(f"[{t:.0f}s] {tls}: KILIT - {v} yesilde {KURTARMA_BEKLEME} s durdu, "
            f"isik {KURTARMA_SURE} s normal programa birakildi")
        del istenen[tls]


def koridor_guncelle(t, orijinal_program, aktif, gelen_kenar_haritasi):
    """Her adimda: hangi isiga ambulans yaklasiyor -> ambulansin yoluna yesil."""
    istenen = {}  # tls -> hedef durum string'i
    bekleyen = {}  # tls -> bu isiga yaklasan acil arac
    for v in traci.vehicle.getIDList():
        if traci.vehicle.getVehicleClass(v) != "emergency":
            continue
        for tls, _indeks, mesafe, _durum in traci.vehicle.getNextTLS(v):
            if mesafe <= ALGILAMA_MESAFESI:
                uzunluk = len(traci.trafficlight.getRedYellowGreenState(tls))
                istenen[tls] = koridor_durumu(v, gelen_kenar_haritasi[tls], uzunluk)
                bekleyen[tls] = v
            break  # sadece en yakin isik
    if KURTARMA_ACIK:
        kurtarma_uygula(t, istenen, bekleyen)

    # Ambulans gecti -> isigi normal programina geri dondur
    for tls in list(aktif):
        if tls not in istenen:
            traci.trafficlight.setProgram(tls, orijinal_program[tls])
            del aktif[tls]
            yaz(f"[{t:.0f}s] {tls}: koridor kapandi, normal programa donuldu")

    # Yeni ya da devam eden koridorlar
    for tls, hedef in istenen.items():
        kayit = aktif.get(tls)
        if kayit is None or kayit["hedef"] != hedef:
            simdiki = traci.trafficlight.getRedYellowGreenState(tls)
            gecis = sari_gecis(simdiki, hedef)
            if "y" in gecis:
                traci.trafficlight.setRedYellowGreenState(tls, gecis)
                aktif[tls] = {"hedef": hedef, "baslangic": t, "asama": "sari"}
            else:
                traci.trafficlight.setRedYellowGreenState(tls, hedef)
                aktif[tls] = {"hedef": hedef, "baslangic": t, "asama": "yesil"}
            if kayit is None:
                yaz(f"[{t:.0f}s] {tls}: koridor acildi")
        elif kayit["asama"] == "sari" and t - kayit["baslangic"] >= SARI_SURE:
            traci.trafficlight.setRedYellowGreenState(tls, kayit["hedef"])
            kayit["asama"] = "yesil"


def rapor(dosya):
    """tripinfo ciktisindan ozet metrikler."""
    try:
        kok = ET.parse(dosya).getroot()
    except (OSError, ET.ParseError):
        print("tripinfo okunamadi.")
        return
    araclar = kok.findall("tripinfo")
    if not araclar:
        return
    n = len(araclar)
    ort = lambda alan: sum(float(a.get(alan)) for a in araclar) / n  # noqa: E731
    print(f"\n--- Rapor: {dosya} ---")
    print(f"Tamamlanan yolculuk     : {n}")
    print(f"Ort. yolculuk suresi    : {ort('duration'):.1f} s")
    print(f"Ort. bekleme suresi     : {ort('waitingTime'):.1f} s")
    print(f"Ort. zaman kaybi        : {ort('timeLoss'):.1f} s")
    for a in araclar:
        if a.get("id") == AMBULANS_ID:
            print(f"AMBULANS yolculuk       : {float(a.get('duration')):.1f} s "
                  f"(bekleme {float(a.get('waitingTime')):.1f} s, "
                  f"kayip {float(a.get('timeLoss')):.1f} s)")


# ---- Tek simulasyon kosusu -------------------------------------------------
def kos(cfg, koridor_acik, yogunluk, gui, ambulans_zamani,
        seed=None, tripinfo=None, ambulans_varinca_dur=False,
        hastane=None, yon="gelis", istatistik=None):
    """Bir simulasyon kosar. Ambulans sonucunu sozluk olarak dondurur."""
    cmd = ["sumo-gui" if gui else "sumo", "-c", cfg,
           "--scale", str(yogunluk), "--no-step-log", "true",
           "--no-warnings", "true",
           "--duration-log.disable", "true", "--duration-log.statistics", "false"]
    if tripinfo:
        cmd += ["--tripinfo-output", tripinfo]
    if istatistik:
        cmd += ["--statistic-output", istatistik]
    if seed is not None:
        cmd += ["--seed", str(seed)]
    if gui:
        cmd += ["--start", "--delay", "100"]
    if SESSIZ:
        traci.start(cmd, stdout=subprocess.DEVNULL)   # SUMO'nun kendi mesajlarini gizle
    else:
        traci.start(cmd)

    hastane = hastane_cozumle(hastane)
    tls_listesi = traci.trafficlight.getIDList()
    yaz(f"Agdaki trafik isigi sayisi: {len(tls_listesi)}")
    if not tls_listesi:
        yaz("UYARI: Agda hic trafik isigi yok! netconvert ile isik ekle.")

    kurtarma_sifirla()
    orijinal_program = {t: traci.trafficlight.getProgram(t) for t in tls_listesi}
    gelen_kenar_haritasi = {t: gelen_kenarlar(t) for t in tls_listesi}
    aktif = {}
    isikli = None
    eklendi = False
    cikis = varis = None
    bekleme = 0.0
    teleport = False   # [DUZELTME 2026-12-09] ambulans isinlandi mi (sure gecersiz olur)
    dt = traci.simulation.getDeltaT()

    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        t = traci.simulation.getTime()

        if ambulans_varinca_dur and t > ambulans_zamani + MAKS_SURE:
            print(f"  [!] {MAKS_SURE} s icinde ambulans varamadi, kosu durduruldu "
                  f"(trafik kilitlenmis olabilir; --yogunluk degerini dusur).")
            break
        if SESSIZ and int(t) % 300 == 0:
            print(f"  ...simulasyon saati {int(t)} s, ag'da {traci.vehicle.getIDCount()} arac",
                  end="\r", flush=True)

        if not eklendi and t >= ambulans_zamani:
            isikli = ambulans_ekle(gelen_kenar_haritasi, hastane, yon,
                                   seed if seed is not None else 0)
            eklendi = isikli is not None or hastane is not None
            if hastane and isikli is None:
                break   # rota yok: beklemenin anlami yok

        if AMBULANS_ID in traci.simulation.getDepartedIDList():
            cikis = t
            if gui:
                try:
                    traci.gui.trackVehicle("View #0", AMBULANS_ID)
                except traci.TraCIException:
                    pass

        if cikis is not None and varis is None:
            if AMBULANS_ID in traci.simulation.getStartingTeleportIDList():
                teleport = True
                yaz(f"  [!] [{t:.0f}s] ambulans SUMO tarafindan isinlandi (teleport)")
            if AMBULANS_ID in traci.simulation.getArrivedIDList():
                varis = t
                if ambulans_varinca_dur:
                    break
            elif (AMBULANS_ID in traci.vehicle.getIDList()
                  and traci.vehicle.getSpeed(AMBULANS_ID) < 0.1):
                bekleme += dt

        if koridor_acik:
            koridor_guncelle(t, orijinal_program, aktif, gelen_kenar_haritasi)

    traci.close()
    sure = (varis - cikis) if (varis is not None and cikis is not None) else None
    return {"sure": sure, "bekleme": bekleme, "isikli": isikli, "teleport": teleport}


# ---- Deney modu ------------------------------------------------------------
def deney(args):
    global SESSIZ
    SESSIZ = True
    satirlar = []
    atlananlar = []
    print(f"{args.deney} deney x 2 kosu yapilacak (yogunluk {args.yogunluk}). "
          f"Biraz surebilir...\n")
    if args.hastane:
        print(f"Hastane: {args.hastane}")
    print(f"{'No':>3} | {'Yon':>5} | {'Giris':>6} | {'Isik':>4} | {'Kapali':>7} | {'Acik':>7} | "
          f"{'Kazanc':>7} | {'Bekleme kapali->acik':>20}")
    print("-" * 82)
    for i in range(args.deney):
        zaman = 120 + (i * args.aralik) % 3000   # 30+ deneyde de 1 saatlik simulasyonun icinde kal
        if args.yon == "ikisi":
            yon = "gelis" if i % 2 == 0 else "cikis"
        else:
            yon = args.yon
        etiket = yon if args.hastane else "-"
        k = kos(args.cfg, False, args.yogunluk, False, zaman, seed=i,
                ambulans_varinca_dur=True, hastane=args.hastane, yon=yon)
        if k["sure"] is None:   # koridorsuz kosu basarisizsa acik kosuya gerek yok
            a = {"sure": None}
        else:
            a = kos(args.cfg, True, args.yogunluk, False, zaman, seed=i,
                    ambulans_varinca_dur=True, hastane=args.hastane, yon=yon)
        print(" " * 80, end="\r")
        neden = None
        if k["sure"] is None or a["sure"] is None:
            neden = "varamadi_kapali" if k["sure"] is None else "varamadi_acik"
        elif k.get("teleport") or a.get("teleport"):
            neden = "teleport_kapali" if k.get("teleport") else "teleport_acik"
        if neden:
            print(f"{i + 1:>3} | {etiket:>5} | {zaman:>5}s | atlandi ({neden})")
            atlananlar.append({"deney": i + 1, "yon": etiket, "ambulans_giris_s": zaman,
                               "neden": neden})
            continue
        kazanc = k["sure"] - a["sure"]
        print(f"{i + 1:>3} | {etiket:>5} | {zaman:>5}s | {k['isikli']:>4} | {k['sure']:>6.0f}s | "
              f"{a['sure']:>6.0f}s | {kazanc:>6.0f}s | "
              f"{k['bekleme']:>8.0f}s -> {a['bekleme']:.0f}s")
        satirlar.append({"deney": i + 1, "yon": etiket, "ambulans_giris_s": zaman,
                         "isikli_yaklasim": k["isikli"],
                         "sure_kapali_s": k["sure"], "sure_acik_s": a["sure"],
                         "bekleme_kapali_s": k["bekleme"], "bekleme_acik_s": a["bekleme"],
                         "kazanc_s": kazanc, "neden": ""})

    if not satirlar:
        print("\nHic gecerli sonuc yok.")
        satirlar_csv = []
    else:
        satirlar_csv = satirlar
    alanlar = ["deney", "yon", "ambulans_giris_s", "isikli_yaklasim", "sure_kapali_s",
               "sure_acik_s", "bekleme_kapali_s", "bekleme_acik_s", "kazanc_s", "neden"]
    with open(args.cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=alanlar)
        w.writeheader()
        w.writerows(sorted(satirlar_csv + atlananlar, key=lambda s: s["deney"]))
    print(f"\nSonuclar {args.cikti} dosyasina kaydedildi "
          f"({len(satirlar)} gecerli, {len(atlananlar)} atlanan).")
    if not satirlar:
        return
    n = len(satirlar)
    ort = lambda alan: sum(s[alan] for s in satirlar) / n  # noqa: E731
    ort_k, ort_a = ort("sure_kapali_s"), ort("sure_acik_s")
    print("-" * 82)
    print(f"\nORTALAMA ({n} deney)")
    print(f"  Ambulans yolculuk, koridor kapali : {ort_k:.1f} s")
    print(f"  Ambulans yolculuk, koridor acik   : {ort_a:.1f} s")
    print(f"  Kazanc                            : {ort_k - ort_a:.1f} s "
          f"(%{100 * (ort_k - ort_a) / ort_k:.1f} daha hizli)")
    print(f"  Ambulans bekleme                  : {ort('bekleme_kapali_s'):.1f} s -> "
          f"{ort('bekleme_acik_s'):.1f} s")
    print(f"  Medyan kazanc                     : {statistics.median(s['kazanc_s'] for s in satirlar):.1f} s"
          f"   (asiri uc degerlerden etkilenmez)")
    iyi = sum(1 for s in satirlar if s["kazanc_s"] > 0)
    print(f"  Koridorun ise yaradigi deney      : {iyi} / {n}")
    print(f"  Medyan sure kapali -> acik        : "
          f"{statistics.median(s['sure_kapali_s'] for s in satirlar):.1f} s -> "
          f"{statistics.median(s['sure_acik_s'] for s in satirlar):.1f} s")
    if atlananlar:
        print(f"  Atlanan deney                     : {len(atlananlar)} "
              f"({', '.join(a['neden'] for a in atlananlar)})")


# ---- Ana program -----------------------------------------------------------
def main():
    p = argparse.ArgumentParser()
    p.add_argument("-c", "--cfg", default="osm.sumocfg")
    p.add_argument("--nogui", action="store_true")
    p.add_argument("--koridor-yok", action="store_true")
    p.add_argument("--yogunluk", type=float, default=1.0,
                   help="trafik carpani: 2 = iki kat arac")
    p.add_argument("--ambulans-zamani", type=int, default=120,
                   help="tek kosuda ambulansin girecegi saniye")
    p.add_argument("--deney", type=int, default=0,
                   help="deney modu: kac farkli ambulans denensin")
    p.add_argument("--aralik", type=int, default=150,
                   help="deney modunda ambulans giris zamanlari arasi saniye")
    p.add_argument("--hastane", default=None,
                   help="acil girisinin yol ID'si YA DA \"enlem,boylam\" (Google Maps'ten)")
    p.add_argument("--yon", default="ikisi", choices=["gelis", "cikis", "ikisi"],
                   help="ambulans hastaneye mi gelsin, hastaneden mi ciksin")
    p.add_argument("--kontrol", default=None,
                   help="bir yol ID'sinin hastane hedefi olarak uygun olup olmadigini kontrol et")
    p.add_argument("--tam", action="store_true",
                   help="tek kosuda ambulans varinca durma, simulasyonu sonuna kadar kos")
    p.add_argument("--cikti", default="deney_sonuclari.csv",
                   help="deney modunda sonuclarin yazilacagi CSV dosyasi")
    p.add_argument("--seed", type=int, default=None,
                   help="tek kosuda SUMO rastgele tohum degeri (tam kosu tekrarlari icin)")
    args = p.parse_args()

    if args.kontrol:
        yol_kontrol(args.cfg, args.kontrol)
        return

    if args.deney > 0:
        deney(args)
        return

    etiket = "normal" if args.koridor_yok else "koridor"
    ek = f"_s{args.seed}" if args.seed is not None else ""
    tripinfo = f"tripinfo_{etiket}_y{args.yogunluk:g}{ek}.xml"
    istatistik = f"stats_{etiket}_y{args.yogunluk:g}{ek}.xml" if args.tam else None
    sonuc = kos(args.cfg, not args.koridor_yok, args.yogunluk, not args.nogui,
                args.ambulans_zamani, seed=args.seed, tripinfo=tripinfo, hastane=args.hastane,
                yon="cikis" if args.yon == "cikis" else "gelis",
                ambulans_varinca_dur=not args.tam, istatistik=istatistik)
    if sonuc.get("teleport"):
        print("UYARI: ambulans isinlandi (teleport); yolculuk suresi gecerli degil.")
    if args.tam:
        rapor(tripinfo)
        try:
            tel = ET.parse(istatistik).getroot().find("teleports")
            print(f"Isinlanan (teleport) arac : {tel.get('total')} "
                  f"(sikisma {tel.get('jam')}, kilit {tel.get('yield')}, yanlis serit {tel.get('wrongLane')})")
        except (OSError, ET.ParseError, AttributeError):
            pass
    elif sonuc["sure"] is not None:
        print(f"\nAmbulans vardi. Yolculuk: {sonuc['sure']:.0f} s, "
              f"bekleme: {sonuc['bekleme']:.0f} s (simulasyon durduruldu)")
    else:
        print("\nAmbulans varamadi.")


if __name__ == "__main__":
    main()
