"""
Acil durum istasyonlarini (OSM) SUMO agindaki en yakin uygun yola esler.
Calistirma: python istasyon_esle.py   ->  istasyonlar.json

Kaynak: OpenStreetMap (Overpass, 9 Aralik 2026; ham yanit istasyonlar_osm_ham.json, ODbL).
Agin icinde ya da agin hemen disinda kalan istasyonlar secildi. Agin disindaki
istasyon icin en yakin ag yolu kullanilir (varsayim: arac aga en yakin noktadan girer).
En yakin ag yolu 400 m'den uzaksa istasyon kullanilmaz (kullan=false).
"""
import json
import os
import sys

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib  # noqa: E402
import traci  # noqa: E402

ISTASYONLAR = [
    # tip, OSM, ad, enlem, boylam
    ("itfaiye", "way/423649197", "Ankara BB İtfaiye Dairesi Başkanlığı (merkez)", 39.9536937, 32.8370687),
    ("itfaiye", "way/420891433", "Ankara BB İtfaiye Altınpark İstasyonu", 39.9655626, 32.8748023),
    ("polis", "way/227701921", "Etlik Karakolu", 39.9782340, 32.8368001),
    ("polis", "node/12775698442", "Yenimahalle İlçe Emniyet Müdürlüğü", 39.9628585, 32.8071047),
    ("polis", "way/1212820815", "Şentepe Polis Merkezi Amirliği", 39.9826747, 32.8034436),
    ("ambulans", "way/1384311668", "112 Acil Sağlık Hizmetleri İstasyonu", 39.9769675, 32.8570681),
]


MAKS_UZAKLIK = 400   # m: istasyona bundan uzak ag yolu varsa istasyon kullanilmaz


def acile_acik(edge):
    return any(l.allows("emergency") for l in edge.getLanes())


def main():
    net = sumolib.net.readNet("osm.net.xml.gz", withInternal=False)
    # pyproj yok: koordinat donusumunu SUMO yapsin
    traci.start(["sumo", "-n", "osm.net.xml.gz", "--no-step-log", "true"])
    sonuc = []
    for tip, osm, ad, lat, lon in ISTASYONLAR:
        x, y = traci.simulation.convertGeo(lon, lat, fromGeo=True)
        bulunan = None
        for r in (50, 100, 200, 400, 800, 1600, 3200):
            adaylar = [(e, d) for e, d in net.getNeighboringEdges(x, y, r)
                       if acile_acik(e) and e.getFunction() == ""
                       and len(e.getOutgoing()) > 0 and len(e.getIncoming()) > 0]
            if adaylar:
                bulunan = min(adaylar, key=lambda t: t[1])
                break
        e, d = bulunan
        icinde = net.getBBoxXY()[0][0] <= x <= net.getBBoxXY()[1][0] and \
            net.getBBoxXY()[0][1] <= y <= net.getBBoxXY()[1][1]
        sonuc.append({"tip": tip, "osm": osm, "ad": ad, "enlem": lat, "boylam": lon,
                      "kenar": e.getID(), "yol_adi": e.getName(), "uzaklik_m": round(d),
                      "ag_icinde": icinde, "kullan": d <= MAKS_UZAKLIK})
        print(f"{tip:9} {ad[:45]:45} -> {e.getID():22} {e.getName()[:25]:25} {d:6.0f} m  "
              f"{'ag icinde' if icinde else 'AG DISINDA'}")
    traci.close()
    with open("istasyonlar.json", "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
