# Yeşil Koridor – SUMO Simülasyon Sonuçları

Etlik Şehir Hastanesi çevresi · SUMO 1.29.0 · 9 Aralık 2026

## Başvuru cümlesi

> Etlik Şehir Hastanesi çevresinde 60 simülasyon deneyinde (30 normal saat + 30 yoğun saat), ambulansın ışıklarda ve kuyrukta ortalama bekleme süresi normal saatte **60,5 sn'den 3,7 sn'ye**, yoğun saatte **85,8 sn'den 10,9 sn'ye** indi. Hastane girişine varış süresi deney başına medyan **46 sn (%31)** ve **66 sn (%35)** kısaldı; 60 deneyin hepsinde koridor ambulansı hızlandırdı. Diğer araçların ortalama yolculuk süresi normal saatte değişmedi (+%0,5). Yoğun saatte ortalama +%2,5 fark ölçüldü, ancak bu fark tekrarlar arasında −%5 ile +%11 arasında dalgalandığından anlamlı bir etki olarak gösterilemez.

## Ana sonuçlar (düzeltilmiş ışık planı)

| | Normal saat (yoğunluk 1) | Yoğun saat (yoğunluk 1,5) |
|---|---|---|
| Deney / atlanan | 30 / 0 | 30 / 0 |
| Varış süresi, medyan (kapalı → açık) | 196 → 127 sn | 194,5 → 130,5 sn |
| Varış süresi, ortalama (kapalı → açık) | 198,4 → 126,7 sn | 230,4 → 140,1 sn |
| **Kazanç, medyan** (deney başına) | **46 sn (%31)** | **66 sn (%35,3)** |
| Kazanç, ortalama | 71,7 sn (%32,6) | 90,3 sn (%35,8) |
| Kazanç, en düşük – en yüksek | 4 – 252 sn | 7 – 295 sn |
| Ambulans bekleme, ortalama (kapalı → açık) | 60,5 → 3,7 sn | 85,8 → 10,9 sn |
| Ambulans bekleme, medyan (kapalı → açık) | 39 → 1 sn | 71,5 → 1 sn |
| Koridorun işe yaradığı deney | 30 / 30 | 30 / 30 |

Her deneyde ambulans farklı bir zamanda ve farklı bir rotayla yola çıkıyor (yarısı hastaneye geliyor, yarısı hastaneden çıkıyor; rota uzunluğu 800–4000 m). Aynı deneyin "kapalı" ve "açık" koşuları aynı rastgele tohumu (seed) kullanıyor, yani arka plandaki trafik ambulans gelene kadar birebir aynı.

Uç değerler: kazancı 200 sn'yi aşan deneylerin (normal 2, 24; yoğun 2, 6, 22, 24) hepsinde koridor kapalıyken ambulans uzun bir kuyruğa takılıyor. Bu yüzden ana sonuç olarak **medyan** veriliyor.

## Diğer araçlara etkisi (Adım D)

Tam 1 saatlik simülasyon, her durum için 5 farklı seed, koridor kapalı ve açık.

| | Normal saat | Yoğun saat |
|---|---|---|
| Ort. yolculuk süresi (kapalı → açık) | 199,7 → 200,7 sn (**+%0,5**) | 224,2 → 229,9 sn (**+%2,5**) |
| Seed başına fark aralığı | −0,7 … +4,0 sn | −12,1 … +26,8 sn |
| Ort. bekleme (kapalı → açık) | 33,0 → 33,7 sn | 50,0 → 54,6 sn |
| Ort. zaman kaybı (kapalı → açık) | 77,9 → 78,9 sn | 102,0 → 107,2 sn |
| Ambulansla aynı anda yoldaki araçlar (0–700 sn'de yola çıkan, sırasıyla 374 ve 562 araç) | 196,3 → 197,2 sn (+%0,5) | 204,5 → 203,2 sn (−%0,6) |
| Teleport (5 seed toplamı, kapalı / açık) | 3 / 1 | 25 / 37 |

Yorum: Normal saatte etki ölçülemeyecek kadar küçük. Yoğun saatte ağ doygunluğa yakın ve küçük bir değişiklik bile sonraki trafiği rastgele farklılaştırıyor. Fark seed'e göre işaret değiştiriyor ve ambulansla aynı anda yoldaki araçlarda fark yok. Yine de bir seed'de (s1) koridordan sonra teleport sayısı 8'den 17'ye çıktı. Doyuma yakın trafikte koridorun bir tıkanıklık zincirini tetikleyebileceği bir **risk** olarak not edilmeli.

## Bu çalışmada yapılan değişiklikler (açıkça raporlanması gerekenler)

### 1. Hastane hedefi
`1080138032`: Halil Sezai Erkut Caddesi'nde, OSM'deki **"Ambulans Yolu"nun** (way 1497710855, `service=emergency_access`) caddeye bağlandığı düğümün (39.96874, 32.83205) hemen önündeki kenar. Acil binasının yaklaşık 350 m kuzeyinde. Kullanıcı tarafından doğrulandı. `--kontrol` sonucu: KULLANILABILIR (rastgele yolların %89'undan gelinebiliyor, %88'ine gidilebiliyor).

### 2. Koridor mantığında hata düzeltmesi (`yesil_koridor.py`)
Eski mantık yalnızca **ambulansın rotasındaki** yollardan gelen hareketlere yeşil veriyordu. İki tür kilitlenme gözlendi:
- **Ondeki araç rotadan ayrılıyor.** Örneğin bölünmüş yolda U dönüşü yapan araç kırmızıda kalıyor, ambulans da arkasında 270 sn bekliyor.
- **Kavşağın içinde kalan araç.** Ambulansın geçeceği kavşakta duran bir araç, gideceği yolun ilerisindeki kırmızı yüzünden çıkamıyor ve kavşak tıkanıyor.

Düzeltme: ambulansın 150 m önündeki araçların ve geçeceği kavşakların içinde kalmış araçların hareketlerine `g` (yol vermeli yeşil) veriliyor. `g`, ambulansın `G` hareketine her zaman yol verir. Bu, gerçek öncelik sistemlerindeki "kuyruk boşaltma" adımının karşılığı. Fonksiyonun adı `onundeki_araclarin_hareketleri`. Koridorun geri kalan mantığı (algılama 150 m, sarı 3 sn, geçince normal programa dönüş) değişmedi.

### 3. Ölçüm düzeltmeleri (`yesil_koridor.py`)
- **Teleport tespiti:** SUMO 300 sn takılan aracı ileri "ışınlar". Ambulans ışınlanırsa süresi geçersiz sayılır ve deney "atlandı (teleport)" olarak kaydedilir.
- Atlanan deneyler CSV'ye nedeniyle birlikte yazılıyor.
- Yeni seçenekler: `--cikti` (CSV adı) ve `--seed` (tam koşu tekrarı için). Tam koşuda teleport sayısı da raporlanıyor.
- Orijinal script yedeği: `yesil_koridor_orijinal_2026-12-08.py`.

### 4. Işık planı düzeltmesi (kullanıcı onayıyla, varsayım)
Hastane girişindeki iki ışık kümesinin (Halil Sezai Erkut × Afra Cd. ve Halil Sezai Erkut × Ayvalı Cd.) netconvert planı gerçek dışıydı. Yaya geçidi düğümlerine ayrı fazlar verildiği için ana cadde 12 fazlı döngüde **~%10 yeşil** alıyordu. Bunun sonucu, normal yoğunlukta bile kilitlenmeydi (7–9 teleport).
- Düzeltme: yaya geçidine özel fazlar kaldırıldı. O bağlantılar ana cadde fazlarında yeşil, yan yol fazlarında kırmızı oldu. Kalan fazların sırası, süreleri (min/maks) ve sarı süreleri **aynen** korundu.
- Ağ dosyası değişmedi. Düzeltme `isik_duzeltme.add.xml` dosyasında ve `osm_duzeltilmis.sumocfg` ile yükleniyor. Üretim script'i: `isik_duzeltme_uret.py`.
- Sonuç: yoğunluk 1 ve 1,5'te kilitlenme 7 ve 16'dan **0'a** indi.
- **Sınır:** Yeni plan sahada ölçülmüş değil. Gerçek döngü ve yeşil süreleri ölçülürse plan güncellenmeli.

### 5. Yoğunluk kalibrasyonu
Görev tanımındaki kural ("atlanan çıkmayan en yüksek yoğunluk") 2,5'i seçerdi. Ancak 2 ve üstünde ağın kendisi Etlik Caddesi'nde kilitleniyor (24–96 teleport). Bu yüzden daha sıkı bir ölçüt kullanıldı: **ağda kilitlenme olmayan en yüksek yoğunluk = 1,5 (yoğun saat)**. Not: 1,5 varsayılan seed'de 0 teleport veriyor, başka seed'lerde 0–8 teleport görülüyor. Yani bu yoğunluk doygunluğun sınırında.

## Ek: orijinal (düzeltilmemiş) ışık planıyla sonuçlar

| | Yoğunluk 1 | Yoğunluk 1,5 |
|---|---|---|
| Geçerli / atlanan | 21 / 9 | 20 / 10 |
| Varış medyan (kapalı → açık) | 227 → 110 sn | 414,5 → 164 sn |
| Kazanç medyan | 91 sn (%43) | 184,5 sn (%51,5) |
| Bekleme ort. (kapalı → açık) | 150,5 → 3,0 sn | 255,6 → 33,9 sn |

Atlananların hepsi "koridor kapalıyken 1200 sn'de varamadı" (1 tanesi teleport). Bu plan kazancı şişirdiği için **başvuruda kullanılmamalı**.

## Kısıtlar
- Talep OSM Web Wizard'ın rastgele otomobil yolculukları. Gerçek sayım verisi değil, otobüs, kamyon ve yaya yok.
- SUMO'da diğer sürücüler ambulansa yol vermek için kenara çekilmiyor (iki durumda da aynı). Gerçek kazanç bu yüzden farklı olabilir.
- Kampüs içi (Ambulans Yolu → acil kapısı) modelde yok. Ölçülen süre hastane girişine kadar.
- Ambulansın kendisi de kuyruktaki bir araç gibi davranıyor. Kırmızıda geçme ya da karşı şeride geçme modellenmedi.

## Dosyalar
- `sonuclar/sonuc_normal_y1.csv`, `sonuclar/sonuc_yogun_y1.5.csv`: ana deneyler
- `sonuclar/ek_orijinal_isik_*.csv`: ek deneyler
- `sonuclar/tam_seed/`: Adım D tripinfo ve istatistikleri (5 seed × 2 × 2)
- `sonuclar/ozet.json`: tüm özet sayılar
- `sonuclar/grafikler/1_ambulans_suresi_kutu.png`, `2_deney_basina_kazanc.png`, `3_ambulans_bekleme.png`
- `sonuclar/ekran/koridor_*.png`: sumo-gui kareleri (4. kare hastane giriş kavşağı)

## Yeniden üretme
```
python isik_duzeltme_uret.py
python yesil_koridor.py -c osm_duzeltilmis.sumocfg --deney 30 --yogunluk 1   --hastane 1080138032 --cikti sonuclar\sonuc_normal_y1.csv
python yesil_koridor.py -c osm_duzeltilmis.sumocfg --deney 30 --yogunluk 1.5 --hastane 1080138032 --cikti sonuclar\sonuc_yogun_y1.5.csv
python yesil_koridor.py -c osm_duzeltilmis.sumocfg --hastane 1080138032 --yogunluk Y --nogui --tam --seed S [--koridor-yok]
python analiz.py
powershell -ExecutionPolicy Bypass -File svg2png.ps1
python ekran_goruntusu.py 4
```
