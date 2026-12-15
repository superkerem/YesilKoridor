# Yeşil Koridor v2 – Çok kavşaklı ön-temizleme ve tüm acil durum araçları

Etlik Şehir Hastanesi çevresi · SUMO 1.29.0 · 9–10 Aralık 2026 (kavşak içi kilit düzeltmesiyle güncellendi) · yalnızca düzeltilmiş ışık planı (`osm_duzeltilmis.sumocfg`)

Bu rapor `RAPOR.md`'nin devamıdır. Yöntem aynı: aynı seed'ler, medyan raporlanıyor, teleport tespit ediliyor, diğer araçlara etki 5 seed × tam 1 saat ile ölçülüyor. Üç mod karşılaştırıldı:

- **Kapalı:** koridor yok.
- **Yerel öncelik (mevcut sistem):** araç ışığa 150 m kala o ışık açılır (`yesil_koridor.py`; tek değişiklik bölüm 5'teki kilit kurtarma).
- **Çok kavşaklı ön-temizleme (yeni):** araç yola çıkınca rotası (GPS + navigasyon) sisteme bildirilir. Rotadaki her ışık için varış zamanı (ETA) hesaplanır ve ışık, önündeki kuyruğu araç gelmeden boşaltacak kadar erken yeşile geçer. Böylece ışıklar arka arkaya, araçla aynı hızda ilerleyen bir "yeşil dalga" oluşturur. 150 m kala yerel öncelik kuralı aynen devreye girer.

## Başvuru cümlesi

> Acil durum aracının rotası yola çıktığı anda bilindiğinde, rotadaki ışıklar araç gelmeden önce varış zamanına göre sırayla yeşile geçirilerek kuyruklar boşaltıldı. Bu çok kavşaklı ön-temizleme, Etlik Şehir Hastanesi çevresindeki 60 ambulans deneyinde varış süresini medyan **%33 (normal saat)** ve **%42 (yoğun saat)** kısalttı ve tek kavşaklı yerel önceliğe göre deneylerin %82'sinde ek kazanç sağladı. İtfaiye ve polis araçlarını da kapsayan 90 deneyde kazanç medyan %22–28 oldu. Saatte 6 acil aracın geçtiği yoğun trafikte diğer araçların ortalama yolculuk süresi değişmedi (−%0,7).

## 1. Ambulans: üç mod (mevcut 60 deneyin aynısı)

Aynı 30 + 30 deney, aynı seed, aynı rota. Kapalı ve yerel mod koşuları `RAPOR.md`'deki sonuçları **birebir** tekrarladı (60 deneyin 60'ında aynı süre). Yani yeni kod eski ölçümü bozmadı ve fark yalnızca ön-temizlemeden geliyor.

| | Normal saat (yoğunluk 1) | Yoğun saat (yoğunluk 1,5) |
|---|---|---|
| Deney / atlanan | 30 / 0 | 30 / 0 |
| Varış süresi, medyan (kapalı → yerel → ön-temizleme) | 196 → 127 → **117 sn** | 194,5 → 130,5 → **117,5 sn** |
| Kazanç, medyan (yerel / ön-temizleme) | 46 sn (%31) / **53,5 sn (%33)** | 66 sn (%35) / **77 sn (%42)** |
| Ön-temizlemenin yerel önceliğe göre ek kazancı, medyan | **7 sn (%4,7)** | **6 sn (%4,8)** |
| Ek kazanç, en düşük – en yüksek | −5 … +45 sn | −5 … +111 sn |
| Ön-temizleme daha iyi / eşit / daha kötü | 25 / 4 / 1 | 24 / 4 / 2 |
| Ambulans bekleme, ortalama (kapalı → yerel → ön-temizleme) | 60,5 → 3,7 → 2,1 sn | 85,8 → 10,9 → 5,0 sn |
| Koridorun işe yaradığı deney (ön-temizleme) | 30 / 30 | 30 / 30 |

Ön-temizlemenin katkısı küçük ama tutarlı: deneylerin %80'inde ambulans yerel önceliğe göre daha erken vardı, en kötü durumda 5 sn geç kaldı. Büyük ek kazançlar (45 ve 111 sn) ambulansın yerel önceliğe rağmen bir kavşak kuyruğuna takıldığı deneylerde. Ön-temizleme o kuyruğu araç gelmeden boşalttı.

## 2. Tüm acil durum araçları (ambulans, itfaiye, polis)

Her yoğunlukta 45 deney (her tipten 15). Tüm araçlar SUMO'da `vClass=emergency`.

**Çıkış ve varış noktaları (OpenStreetMap, 9 Aralık 2026 Overpass sorgusu, `istasyonlar.json`):**

| Tip | Çıkış | Varış |
|---|---|---|
| Ambulans | Olay yeri → hastane girişi (8 deney) ve hastane → olay yeri (7 deney) | Hastane girişi `1080138032` ya da rastgele olay yeri |
| İtfaiye | Ankara BB İtfaiye Dairesi Başkanlığı (merkez, OSM way 423649197) | Rastgele olay yeri |
| Polis | Etlik Karakolu (way 227701921) ve Yenimahalle İlçe Emniyet Müdürlüğü (node 12775698442) | Rastgele olay yeri |

Olay yerleri ağdaki rastgele yollar. Rota uzunluğu, mevcut deneylerdeki gibi 800–4000 m.

| | Normal saat | Yoğun saat |
|---|---|---|
| Deney / atlanan | 45 / 0 | 45 / 0 |
| Varış süresi, medyan (kapalı → yerel → ön-temizleme) | 221 → 172 → **158 sn** | 241 → 188 → **172 sn** |
| Kazanç, medyan (yerel / ön-temizleme) | 41 sn (%19) / **39 sn (%22)** | 52 sn (%22) / **58 sn (%28)** |
| Ek kazanç (ön-temizleme − yerel), medyan | 1 sn | 6 sn |
| Ön-temizleme daha iyi / eşit / daha kötü | 31 / 10 / 4 | 37 / 5 / 3 |
| Koridorun işe yaradığı deney (ön-temizleme) | 38 / 45 | 43 / 45 |
| Bekleme, ortalama (kapalı → yerel → ön-temizleme) | 42,3 → 3,4 → 2,8 sn | 70,7 → 8,4 → 4,3 sn |
| En kötü deney (kapalıya göre kazanç), yerel / ön-temizleme | −7 / −6 sn | −15 / −1 sn |

Not: normal saatte medyan kazanç saniye olarak 41 → 39 sn görünürken yüzde olarak %19 → %22 artıyor. İki medyan farklı deneylerden geliyor. Deney başına eşleştirilmiş karşılaştırma (45 deneyin 31'inde ön-temizleme daha iyi, 4'ünde daha kötü) daha güvenilir ölçü.

**Araç tipine göre medyan kazanç** (kapalıya göre, yerel / ön-temizleme):

| | Normal saat | Yoğun saat |
|---|---|---|
| Ambulans | 49 / **57 sn** (%29 / %33) | 80 / **101 sn** (%39 / %43) |
| İtfaiye | 21 / **30 sn** (%10 / %14) | 21 / **29 sn** (%10 / %10) |
| Polis | 33 / **39 sn** (%18 / %20) | 56 / **64 sn** (%23 / %28) |

İtfaiyede kazanç düşük. Bunun iki nedeni var: ağda kullanılabilir tek itfaiye istasyonu var ve ağın güney ucunda. Rotalarının çoğu az ışıktan geçiyor (çoğunda 2 ışıklı yaklaşım). Ayrıca itfaiye aracı uzun (10 m) ve yavaş hızlanıyor (varsayım).

## 3. Ön-temizlemenin çalışma bilgileri

| | Ambulans normal | Ambulans yoğun | Karma normal | Karma yoğun |
|---|---|---|---|---|
| Yolculuk başına önceden açılan ışık, ortalama | 3,4 | 3,4 | 3,0 | 3,0 |
| Işığın araçtan önce açılma süresi, ortalama | 17,7 sn | 20,9 sn | 20,5 sn | 23,4 sn |
| ETA hatası, ortalama (gerçek − tahmin) | +8,1 sn | +9,9 sn | +10,1 sn | +11,3 sn |
| Zaman aşımı ile kapanan ışık | 1 | 6 | 4 | 13 |

ETA serbest akış hızıyla hesaplanıyor. Araçlar kavşaklarda yavaşladığı için tahminden ortalama 8–11 sn geç geliyor. Yani ışıklar gerekenden yaklaşık 10 sn erken yeşile geçiyor. Bu, ambulans için güvenli tarafta ama yan yoldaki araçlar biraz daha fazla bekliyor. Sahada ETA, aracın son hız ölçümleriyle düzeltilebilir.

**İşlevsel testler** (`sonuclar/v2/sapma_testi_log.txt`):
- **Rotadan sapma:** ambulans yola çıktıktan 40 sn sonra sisteme bildirilmeden başka bir hedefe yönlendirildi. Araç bilinen rotadan çıktıktan 5 sn sonra ön-temizleme iptal edildi ve önceden açılan ışık normal programa döndü.
- **Zaman aşımı:** ambulans 120 sn durduruldu (arıza ya da olay). Önceden açılan ışık, beklenen varıştan sonra 20 sn + ETA'nın yarısı kadar bekledi ve normal programa döndü.

## 4. Diğer araçlara etkisi

Tam 1 saatlik simülasyon, her durum için 5 seed (0–4), üç mod.

**a) Tek ambulans** (mevcut Adım D'nin aynısı: 120. sn'de hastaneye gelen ambulans). Kapalı ve yerel modlar `RAPOR.md`'deki sayıları birebir tekrarladı.

| | Normal saat | Yoğun saat |
|---|---|---|
| Ort. yolculuk süresi (kapalı → yerel → ön-temizleme) | 199,7 → 200,7 → 199,5 sn | 224,2 → 229,9 → 219,0 sn |
| Fark (kapalıya göre), yerel / ön-temizleme | +%0,5 / −%0,1 | +%2,5 / −%2,3 |
| Seed başına fark aralığı, ön-temizleme | −4,3 … +2,3 sn | −19,8 … +10,7 sn |
| Ambulansla aynı anda yoldaki araçlar (0–700 sn), ort. süre | 196,3 → 197,2 → 196,0 sn | 204,5 → 203,2 → 206,3 sn |
| Teleport (5 seed toplamı, kapalı / yerel / ön-temizleme) | 3 / 1 / 1 | 25 / 37 / 9 |

**b) Saatte 6 acil araç** (7,5 dakikada bir: 2 ambulans, 2 itfaiye, 2 polis). Her modda 5 seed × 6 = 30 acil araç yolculuğu. Bu, tek ambulanstan daha gerçekçi bir yük testi.

| | Normal saat | Yoğun saat |
|---|---|---|
| Diğer araçların ort. yolculuk süresi (kapalı → yerel → ön-temizleme) | 199,5 → 198,1 → 198,7 sn | 217,9 → 230,7 → 216,5 sn |
| Fark (kapalıya göre), yerel / ön-temizleme | −%0,7 / −%0,4 | **+%5,9 / −%0,7** |
| Seed başına fark aralığı, yerel | −2,6 … −0,1 sn | −2,1 … +30,9 sn |
| Seed başına fark aralığı, ön-temizleme | −2,6 … +2,1 sn | −4,8 … +4,9 sn |
| Ön-temizleme − yerel, seed başına | −1,4 … +3,0 sn | −31,9 … −2,7 sn (5 seed'in 5'inde ön-temizleme daha iyi) |
| Teleport (5 seed toplamı, kapalı / yerel / ön-temizleme) | 0 / 0 / 1 | 3 / 32 / 4 |
| Acil araç varış süresi, medyan (30 yolculuk) | 232 → 180,5 → 175,5 sn | 253 → 211 → 179,5 sn |
| 400 sn'yi aşan acil araç yolculuğu | 1 / 0 / 0 | 2 / 1 / 0 |

Yorum: Normal saatte üç modda da diğer araçlara ölçülebilir bir etki yok. Yoğun saatte ve sık acil araç geçişinde yerel öncelik diğer araçların süresini %5,9 artırdı ve teleport sayısını 3'ten 32'ye çıkardı. Ön-temizlemede ise fark yok (−%0,7, 4 teleport) ve ön-temizleme 5 seed'in hepsinde diğer araçlar için yerel öncelikten daha iyi. Olası açıklama: acil araç kavşaklardan daha hızlı geçtiği için yan yolların toplam kesinti süresi kısalıyor. Bu bir yorum, ayrıca ölçülmedi. 400 sn'yi aşan tek yerel öncelik yolculuğu (yoğun, seed 3) kapalı modda da aynı uzunlukta (519 sn); koridordan değil, ağdaki genel sıkışmadan.

## 5. Bulunan sorunlar ve riskler

1. **Kavşak içi kilit: DÜZELTİLDİ (10 Aralık, kullanıcı onayıyla).** Yoğun saatte, birden çok kavşağı tek ışıkla yöneten `joinedS` kümelerinde (hastane girişi `joinedS_14453430210…` ve `joinedS_2610272751…`), koridor açılmadan önce kümeye girmiş araçlar koridorun kırmızıları yüzünden küme içinde birbirini bekleyip kilitleniyordu. Acil araç kendi ışığı yeşilken 250 sn'ye kadar bekliyordu. Örnekler: karma yoğun 11. deney (itfaiye) 283 → 509 sn (yerel) ve 492 sn (ön-temizleme); saatte 6 acil araçlı koşularda 524 ve 492 sn.
   - **Düzeltme (`yesil_koridor.py`, `kurtarma_uygula`):** acil araç ışığa 150 m'den yakın ve ışık ona yeşilken araç **ve** önündeki kuyruğun tamamı 10 sn'dir duruyorsa (ya da araç kuyruğun başındaysa), ışık 15 sn normal programına bırakılır, sonra koridor yeniden açılır. Aynı ışık için yeni kurtarma en erken 25 sn sonra yapılır. Normal program kümedeki kilitli akımlara sıra verdiği için kilit birkaç saniyede çözülüyor. Kuyruk boşalıyorsa (baştaki araç hareket ediyorsa) kural tetiklenmez. İlk denemede bu koşul olmadan normal kuyruk boşalmasında da tetiklenip 4 deneyi 3–24 sn yavaşlattığı için bu koşul eklendi.
   - **Sonuç:** kilitli 3 vaka 509 → 283, 492 → 254 ve 524 → 257 sn oldu. Diğer tüm deneyler değişmedi: 60 ambulans deneyi ve normal saatteki 45 karma deney birebir aynı. Kapalı ve yerel mod hâlâ `RAPOR.md`'deki sayıları birebir tekrarlıyor. Yoğun karma deneylerde en kötü durum −226 sn'den −15 sn'ye (yerel) ve −209 sn'den −1 sn'ye (ön-temizleme) indi. 400 sn'yi aşan ön-temizleme yolculuğu kalmadı.
   - Kapatmak için `KURTARMA_ACIK = False`. Düzeltme öncesi sonuçlar `sonuclar/v2_kurtarmasiz/` klasöründe.
2. **Yerel öncelikte ayrı bir zaman aşımı yok.** Düzeltme öncesi zaman aşımı testinde araç ışığa 150 m'den yakın durduğunda ışık, araç hareket edene kadar (100 sn) yeşilde kaldı. Kilit kurtarma eklendikten sonra aynı testte ışık her 25 sn'de 15 sn normal programa dönüyor (log: sonuclar/v2/sapma_testi_log.txt), yani yan yollar artık süresiz beklemiyor. Yine de duran acil araç için açık bir zaman aşımı kuralı yerel önceliğe de eklenebilir.
3. **Doyuma yakın trafik.** `RAPOR.md`'deki uyarı geçerli: yoğun saatte seed'ler arası dalgalanma, modlar arası farktan büyük.

## Varsayımlar (açıkça raporlanması gerekenler)

- **Rota bilgisi:** aracın tüm rotası yola çıktığı anda biliniyor (GPS + navigasyon ya da komuta merkezi). Konum her saniye güncelleniyor.
- **ETA:** kalan yol uzunluğu / yolun hız sınırı (serbest akış).
- **Kuyruk boşalma süresi:** 2 sn kalkış kaybı + şerit başına araç başına 2 sn (≈ 1800 araç/sa/şerit, ders kitabı doygun akış değeri). Kuyruk: ışığın 250 m gerisine kadar rotada, aracın önündeki tüm araçlar. Işık, ETA ≤ boşalma süresi + 3 sn sarı + 5 sn pay olduğunda yeşile geçer. ETA 60 sn'den büyükse ışık uyarılmaz.
- **Zaman aşımı:** önceden açılan ışık, ETA × 1,5 + 20 sn içinde araç geçmezse normal programa döner. Araç bilinen rotanın dışında 5 sn kalırsa o aracın ön-temizlemesi iptal edilir.
- **Araç tipleri:** hepsi `vClass=emergency`. Ambulans mevcut deneylerle birebir aynı (SUMO varsayılan aracı kopyası). İtfaiye: 10 m, ivme 1,5 m/s², azami 90 km/sa. Polis: 4,8 m, ivme 3 m/s². Bu değerler sahadan değil, tipik araç özelliklerinden.
- **İstasyonlar:** OSM'deki konum ağdaki en yakın yola eşlendi (227, 338 ve 113 m). Altınpark itfaiye istasyonu (2,3 km), Şentepe Polis Merkezi (1,2 km) ve 112 Acil Sağlık istasyonu (0,7 km) ağın dışında kaldığı için kullanılmadı. Ambulans çıkışları bu yüzden hastane ve olay yerleri.
- `RAPOR.md`'deki kısıtlar aynen geçerli: diğer sürücüler kenara çekilmiyor, acil araç kırmızıda geçmiyor, talep OSM Web Wizard'ın rastgele otomobil yolculukları.

## Dosyalar

- `coklu_koridor.py`: üç modlu deney, tam saat koşuları, sapma/zaman aşımı testi (`yesil_koridor.py` değiştirilmedi, içeri aktarılıyor)
- `istasyon_esle.py`, `istasyonlar.json`, `istasyonlar_osm_ham.json`: istasyonlar (OSM, ODbL)
- `analiz_v2.py`: özet ve grafikler
- `sonuclar/v2/amb_*.csv`, `sonuclar/v2/karma_*.csv`: deneyler (her satırda üç modun süresi)
- `sonuclar/v2/tam/`: tam saat tripinfo ve istatistikleri (5 seed × 3 mod × 2 yoğunluk × 2 senaryo)
- `sonuclar/v2/ozet_v2.json`: tüm özet sayılar
- `sonuclar/grafikler/v2_1_uc_mod_varis_suresi.png`, `v2_2_arac_tipine_gore_kazanc.png`
- `yedek_2026-12-09/`: değişiklik öncesi script ve rapor yedekleri
- `sonuclar/v2_kurtarmasiz/`: kilit düzeltmesinden önceki v2 sonuçları ve raporu

## Yeniden üretme
```
python istasyon_esle.py
python coklu_koridor.py --deney 30 --yogunluk 1   --senaryo ambulans --cikti sonuclar/v2/amb_normal_y1.csv
python coklu_koridor.py --deney 30 --yogunluk 1.5 --senaryo ambulans --cikti sonuclar/v2/amb_yogun_y1.5.csv
python coklu_koridor.py --deney 45 --yogunluk 1   --senaryo karma    --cikti sonuclar/v2/karma_normal_y1.csv
python coklu_koridor.py --deney 45 --yogunluk 1.5 --senaryo karma    --cikti sonuclar/v2/karma_yogun_y1.5.csv
python coklu_koridor.py --tam-deney --seedler 0 1 2 3 4 --yogunluk Y --senaryo tek|coklu --klasor sonuclar/v2/tam
python coklu_koridor.py --sapma-testi --seed 1
python analiz_v2.py
powershell -ExecutionPolicy Bypass -File svg2png.ps1
```
