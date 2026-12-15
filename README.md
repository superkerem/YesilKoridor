# Yeşil Koridor

Ambulansların kavşaklardan beklemeden geçebilmesi için trafik ışıklarını önceden yeşile çeviren bir **yeşil koridor** sistemi. Sistem, Ankara **Etlik** bölgesinin OpenStreetMap verisinden üretilmiş bir **SUMO** trafik modeli üzerinde, Python (**TraCI**) ile denendi.

> Demo videosu: _[YouTube bağlantısı eklenecek]_

## Sonuçlar

| Senaryo | Koridorsuz | Koridorlu | İyileşme |
|---|---|---|---|
| Normal trafik | _…_ | _…_ | **%33** |
| Yoğun trafik | _…_ | _…_ | **%42** |

Ayrıntılar: [`raporlar/RAPOR_v2.md`](raporlar/RAPOR_v2.md), [`raporlar/RAPOR_v3.md`](raporlar/RAPOR_v3.md)

## Mimari

![Mimari şema](mimari-sema.svg)

## Depo yapısı

```
model/          Etlik SUMO modeli (ağ, rotalar, sumocfg, ışık düzeltmeleri)
simulasyon/     Koridor kodu ve deney betikleri (simulasyon-v3)
sonuclar/       Grafikler ve özet sonuç dosyaları
raporlar/       RAPOR_v2.md, RAPOR_v3.md
docs/           Mimari şema
```

## Nasıl çalıştırılır

### 1. Gereksinimler

- [SUMO](https://eclipse.dev/sumo/) 1.20 veya üstü (`sumo` ve `sumo-gui` PATH'te olmalı)
- Python 3.10+

```bash
pip install -r requirements.txt
```

`SUMO_HOME` ortam değişkeninin SUMO kurulum klasörünü gösterdiğinden emin ol:

```bash
# macOS / Linux
export SUMO_HOME=/path/to/sumo
# Windows (PowerShell)
$env:SUMO_HOME = "C:\Program Files (x86)\Eclipse\Sumo"
```

### 2. Modeli açmak

```bash
cd simulasyon
sumo-gui -c osm_duzeltilmis.sumocfg
```

### 3. Koridor deneyini çalıştırmak

```bash
cd simulasyon
python yesil_koridor.py          # tek ambulans, koridorlu / koridorsuz karşılaştırma
python coklu_koridor.py          # birden çok ambulans
python analiz_v2.py              # sonuçları özetler ve grafikleri üretir
```

## Veri ve gizlilik

Bu depoda **gerçek 112 çağrı verisi, siren kayıtları, şifre veya API anahtarı yoktur.** Deneylerdeki ambulans çağrıları simülasyonda üretilmiştir. `.gitignore` bu tür dosyaların yanlışlıkla eklenmesini engeller.

## Lisans

_[Takımca karar verilecek]_
