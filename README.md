# Yeşil Koridor

Acil araçlar için **SUMO + TraCI** tabanlı dinamik sinyal önceliği (*signal preemption*) projesi. Sistem, acil aracın rotasını yola çıktığı anda alır, rotadaki her ışık için varış zamanını (ETA) hesaplar ve ışıkları araç gelmeden önce sırayla yeşile alarak kavşak kuyruklarını boşaltır. Model, Ankara **Etlik Şehir Hastanesi** çevresinin OpenStreetMap ağından üretildi.

> Demo videosu: _[YouTube bağlantısı eklenecek]_

## Sonuçlar

60 ambulans deneyi (30 normal saat + 30 yoğun saat), aynı seed ve aynı rota ile üç modda koşuldu. Değerler medyandır.

| | Normal saat (yoğunluk 1) | Yoğun saat (yoğunluk 1,5) |
|---|---|---|
| Varış süresi: koridor kapalı → yerel öncelik → ön-temizleme | 196 → 127 → **117 sn** | 194,5 → 130,5 → **117,5 sn** |
| Kazanç (ön-temizleme, kapalıya göre) | 53,5 sn — **%33** | 77 sn — **%42** |
| Ambulansın ışıkta ortalama beklemesi | 60,5 → 3,7 → 2,1 sn | 85,8 → 10,9 → 5,0 sn |
| Koridorun işe yaradığı deney | 30 / 30 | 30 / 30 |

- **Tüm acil araçlar** (ambulans, itfaiye, polis; 90 deney): medyan kazanç normal saatte **%22**, yoğun saatte **%28**.
- **Diğer trafiğe etki:** yoğun saatte, saatte 6 acil araç geçerken diğer araçların ortalama yolculuk süresi ön-temizlemede **−%0,7** değişti. Tek kavşaklı yerel öncelikte bu fark +%5,9 idi.

![Üç modda varış süresi](simulasyon/sonuclar/grafikler/v2_1_uc_mod_varis_suresi.png)

Tüm sayılar, yöntem ve varsayımlar: [`RAPOR_v2.md`](simulasyon/raporlar/RAPOR_v2.md) · ilk sürüm: [`RAPOR.md`](simulasyon/raporlar/RAPOR.md)

## Mimari

![Mimari şema](mimari-sema.svg)

## Nasıl çalışır

Üç mod karşılaştırılır:

| Mod | Açıklama |
|---|---|
| `yok` | Koridor kapalı, ışıklar normal programında. |
| `yerel` | Tek kavşaklı öncelik: acil araç ışığa 150 m kala o ışık yeşile alınır. |
| `onceden` | Çok kavşaklı ön-temizleme: rota bilinir, her ışık için ETA hesaplanır. Işık, önündeki kuyruğu ETA'dan önce boşaltacak kadar erken yeşile geçer ("yeşil dalga"). 150 m kala yerel öncelik de devreye girer. |

Güvenlik kuralları:
- **Rotadan sapma:** Araç bilinen rotanın dışında 5 sn kalırsa ön-temizleme iptal edilir.
- **Zaman aşımı:** Araç ETA × 1,5 + 20 sn içinde gelmezse ışık normal programa döner.
- **Kavşak içi kilit kurtarma:** Acil araç ve önündeki kuyruk yeşil ışıkta 10 sn duruyorsa ışık 15 sn normal programa bırakılır.

## Depo yapısı

```
simulasyon/
├── osm_duzeltilmis.sumocfg      SUMO senaryosu (düzeltilmiş ışık planı)
├── osm.net.xml.gz               Etlik yol ağı (OSM'den)
├── osm.passenger.trips.xml      Trafik talebi
├── isik_duzeltme.add.xml        Işık planı düzeltmeleri
├── yesil_koridor.py             Yerel öncelik + kilit kurtarma (v1)
├── coklu_koridor.py             Çok kavşaklı ön-temizleme, tüm acil araçlar (v2)
├── analiz.py, analiz_v2.py      Özet istatistikler ve grafikler
├── istasyonlar.json             Hastane, itfaiye ve polis noktaları (OSM)
├── istasyon_esle.py             İstasyonları ağdaki en yakın yola eşler
├── sonuclar/                    Deney CSV'leri, tam saat koşuları, grafikler
├── kalibrasyon/                 Trafik yoğunluğu kalibrasyonu
└── raporlar/                    RAPOR.md, RAPOR_v2.md
mimari-sema.svg                  Sistem mimarisi
```

## Kurulum

- [SUMO](https://eclipse.dev/sumo/) (deneyler 1.29.0 ile yapıldı)
- Python 3

`SUMO_HOME` ortam değişkeni SUMO kurulum klasörünü göstermeli. TraCI buradan yüklenir, başka bir Python kütüphanesi gerekmez.

```bash
# macOS / Linux
export SUMO_HOME=/path/to/sumo
# Windows (PowerShell)
$env:SUMO_HOME = "C:\Program Files (x86)\Eclipse\Sumo"
```

Tüm komutlar `simulasyon/` klasöründen çalıştırılır:

```bash
cd simulasyon
```

## Çalıştırma

**Tek ambulansı izlemek (sumo-gui açılır).** Aynı ambulansı önce koridorsuz, sonra koridorla izlemek için:

```bash
python coklu_koridor.py --tek --mod yok     --seed 3 --senaryo ambulans --gui
python coklu_koridor.py --tek --mod onceden --seed 3 --senaryo ambulans --gui
```

**Deneyleri yeniden üretmek.** Her satır aynı deneyi üç modda koşar:

```bash
python coklu_koridor.py --deney 30 --yogunluk 1   --senaryo ambulans --cikti sonuclar/v2/amb_normal_y1.csv
python coklu_koridor.py --deney 30 --yogunluk 1.5 --senaryo ambulans --cikti sonuclar/v2/amb_yogun_y1.5.csv
python coklu_koridor.py --deney 45 --yogunluk 1   --senaryo karma    --cikti sonuclar/v2/karma_normal_y1.csv
python coklu_koridor.py --deney 45 --yogunluk 1.5 --senaryo karma    --cikti sonuclar/v2/karma_yogun_y1.5.csv
```

**Diğer trafiğe etki (tam 1 saat, 5 seed):**

```bash
python coklu_koridor.py --tam-deney --seedler 0 1 2 3 4 --yogunluk 1.5 --senaryo coklu --klasor sonuclar/v2/tam
```

**Rotadan sapma ve zaman aşımı testi:**

```bash
python coklu_koridor.py --sapma-testi
```

**Özet ve grafikler** (`sonuclar/v2/ozet_v2.json` ve `sonuclar/grafikler/` üretilir):

```bash
python analiz_v2.py
```

Deneyler paralel koşar. İşlemci sayısını `--is-sayisi` ile ayarlayabilirsin (varsayılan 10).

## Varsayımlar ve kısıtlar

- **Rota ve konum:** Acil aracın rotası yola çıktığı anda biliniyor (GPS + navigasyon), konumu her saniye güncelleniyor.
- **ETA:** Serbest akış hızıyla hesaplanıyor. Araçlar tahminden ortalama 8–11 sn geç geliyor, yani ışıklar biraz erken açılıyor.
- **Sürücü davranışı:** Diğer sürücüler kenara çekilmiyor, acil araç kırmızıda geçmiyor.
- **Trafik talebi:** OSM Web Wizard'ın rastgele otomobil yolculukları.
- **Araç özellikleri:** İtfaiye ve polis araçlarının boyut ve ivme değerleri tipik değerlerden alındı, sahadan ölçülmedi.

## Veri

Yol ağı ve istasyon konumları © OpenStreetMap katkıcıları ([ODbL](https://opendatacommons.org/licenses/odbl/)). Depoda gerçek 112 çağrı verisi, siren kaydı, şifre veya API anahtarı yoktur. Tüm acil araç yolculukları simülasyonda üretilmiştir.
