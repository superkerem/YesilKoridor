"""
Sunum icin sumo-gui ekran goruntusu: koridor ACIKKEN ambulansin isikli kavsaktan gecisi.
Calistirma: python ekran_goruntusu.py [K]   -> sonuclar/ekran/*.png
  K = rotadaki kacinci isikli kavsagin karesi alinsin (varsayilan 1)
(Deney 1 ile ayni kosul: duzeltilmis isik plani, yogunluk 1, seed 0, ambulans 120 s'de hastaneye gelis.)
"""
import os
import sys
import yesil_koridor as yk
import traci

CIKTI = os.path.join("sonuclar", "ekran")
os.makedirs(CIKTI, exist_ok=True)
VIEW = "View #0"
HEDEF_KARE = int(sys.argv[1]) if len(sys.argv) > 1 else 1

yk.SESSIZ = True
traci.start(["sumo-gui", "-c", "osm_duzeltilmis.sumocfg", "--scale", "1", "--seed", "0",
             "--start", "--quit-on-end", "--delay", "0", "--no-step-log", "true",
             "--no-warnings", "true", "--window-size", "1600,1000",
             "--gui-settings-file", "sunum.view.xml"])
tls_listesi = traci.trafficlight.getIDList()
orj = {t: traci.trafficlight.getProgram(t) for t in tls_listesi}
harita = {t: yk.gelen_kenarlar(t) for t in tls_listesi}
aktif = {}
eklendi = False
cekilen = set()
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    t = traci.simulation.getTime()
    if not eklendi and t >= 120:
        yk.ambulans_ekle(harita, "1080138032", "gelis", 0)
        eklendi = True
    yk.koridor_guncelle(t, orj, aktif, harita)
    if eklendi and yk.AMBULANS_ID in traci.vehicle.getIDList():
        nt = traci.vehicle.getNextTLS(yk.AMBULANS_ID)
        if nt:
            tls, _i, mesafe, durum = nt[0]
            # ambulans isiga 15-35 m kala, koridor yesilken: her isik icin bir kare
            if tls in aktif and durum in "Gg" and 15 <= mesafe <= 35 and tls not in cekilen:
                cekilen.add(tls)
                if len(cekilen) != HEDEF_KARE:   # her calistirmada tek kare (GUI ikinci karede takiliyor)
                    continue
                # gorunumu ambulans ile isik arasina ortala
                ax, ay = traci.vehicle.getPosition(yk.AMBULANS_ID)
                aci = traci.vehicle.getAngle(yk.AMBULANS_ID)
                import math
                ileri = mesafe / 2
                traci.gui.setOffset(VIEW, ax + ileri * math.sin(math.radians(aci)),
                                    ay + ileri * math.cos(math.radians(aci)))
                traci.gui.setZoom(VIEW, 2200)
                dosya = os.path.abspath(os.path.join(CIKTI, f"koridor_{len(cekilen)}_{int(t)}s.png"))
                traci.gui.screenshot(VIEW, dosya)
                print(f"[{t:.0f}s] {tls[:40]} ({mesafe:.0f} m) -> {dosya}")
                traci.simulationStep()   # ekran goruntusu bu adimin sonunda yazilir
                break
    if eklendi and yk.AMBULANS_ID in traci.simulation.getArrivedIDList():
        traci.simulationStep()   # son ekran goruntusu yazilsin
        break
traci.close()
