"""
Hastane girisindeki iki isik kumesinin netconvert planini duzeltir.

SORUN: netconvert, birlestirilmis (joined) kumelerdeki yaya gecidi dugumlerine
(yalnizca duz gecis baglantisi olan dugumler) AYRI fazlar vermis. Ana cadde
(Halil Sezai Erkut) bu yuzden 12 fazli dongude ~%10 yesil aliyor ve normal
yogunlukta bile kilitlenme olusuyor.

DUZELTME (en kucuk mudahale):
  * Yaya gecidine ozel fazlar (ve sarilari) kaldirildi.
  * Ana caddedeki yaya gecidi baglantilari: ana cadde fazlarinda YESIL,
    yan yol fazlarinda KIRMIZI (yayalar ana caddeyi yan yol yesilken gecer).
  * Kalan fazlarin sirasi, sure / minDur / maxDur degerleri ve sari sureleri AYNEN korundu.
  * Ag dosyasi degismez; sonuc isik_duzeltme.add.xml dosyasina yazilir.

Calistirma: python isik_duzeltme_uret.py
"""
import gzip
import copy
import xml.etree.ElementTree as ET

KUMELER = {
    # kume id on eki: (ana cadde yesil faz indeksleri, yan yol yesil faz indeksleri,
    #                  ana cadde yaya gecidi baglantilari, her fazda yesil kalacak baglantilar)
    "joinedS_14453430096_": dict(ana=[8], yan=[10], gecit_ana={0, 1, 2}, hep_yesil={3}),
    "joinedS_14453430210_": dict(ana=[2, 4], yan=[8, 10], gecit_ana={0, 1, 12}, hep_yesil=set()),
}


def sari_uret(simdiki, sonraki):
    return "".join("y" if c in "Gg" and n == "r" else c for c, n in zip(simdiki, sonraki))


def duzelt(tl, ayar):
    fazlar = tl.findall("phase")
    yeni_yesiller = []
    for idx in ayar["ana"] + ayar["yan"]:
        f = copy.deepcopy(fazlar[idx])
        durum = list(f.get("state"))
        ana_mi = idx in ayar["ana"]
        for i in ayar["gecit_ana"]:
            durum[i] = "G" if ana_mi else "r"
        for i in ayar["hep_yesil"]:
            durum[i] = "G"
        f.set("state", "".join(durum))
        sari = copy.deepcopy(fazlar[idx + 1])   # orijinal sari fazi (sure korunur)
        yeni_yesiller.append((idx, f, sari))
    yeni_yesiller.sort(key=lambda x: x[0])      # orijinal faz sirasi
    for p in fazlar:
        tl.remove(p)
    yesil_list = [f for _, f, _ in yeni_yesiller]
    for k, (_, f, sari) in enumerate(yeni_yesiller):
        sonraki = yesil_list[(k + 1) % len(yesil_list)].get("state")
        sari.set("state", sari_uret(f.get("state"), sonraki))
        tl.append(f)
        tl.append(sari)
    tl.set("programID", "duzeltilmis")
    return tl


def main():
    kok = ET.parse(gzip.open("osm.net.xml.gz")).getroot()
    cikti = ET.Element("additional")
    for tl in kok.findall("tlLogic"):
        for onek, ayar in KUMELER.items():
            if tl.get("id").startswith(onek):
                eski = [p.get("state") for p in tl.findall("phase")]
                yeni = duzelt(copy.deepcopy(tl), ayar)
                cikti.append(yeni)
                print(f"\n{tl.get('id')}\n  ESKI ({len(eski)} faz):")
                for p in eski:
                    print("    " + p)
                print(f"  YENI ({len(yeni.findall('phase'))} faz):")
                for p in yeni.findall("phase"):
                    print(f"    {p.get('state')}  sure={p.get('duration')} min={p.get('minDur')} maks={p.get('maxDur')}")
    ET.indent(cikti)
    ET.ElementTree(cikti).write("isik_duzeltme.add.xml", encoding="UTF-8", xml_declaration=True)
    print("\nisik_duzeltme.add.xml yazildi.")


if __name__ == "__main__":
    main()
