# İstanbul Toplu Taşımada Talep, Arz ve Sefer Planlaması

İBB'nin saatlik toplu taşıma verisinden **üç ay, 47 175 598 kayıt, 596,3 milyon yolcu,
901 hat** inceleyen vaka çalışması. Ana çıktı tek dosyalık, çevrimdışı çalışan
**[`rapor.html`](rapor.html)**.

| | |
|---|---|
| **Veri** | [İBB Açık Veri Portalı](https://data.ibb.gov.tr/) — Saatlik Toplu Ulaşım Verisi · GTFS · Raylı Sistemler Sefer Sayıları · [Open-Meteo](https://open-meteo.com/) ERA5 (CC BY 4.0) |
| **Kapsam** | 01.03.2023 – 31.05.2023 · 92 gün · 2 208 saat · 901 hat · 3 mod |
| **Çıktı** | `rapor.html` — ~103 KB, 13 bölüm, 11 gömülü SVG, 7 tablo, Türkçe, mobil uyumlu |
| **Araçlar** | Python · pandas · numpy · scikit-learn · elle yazılmış SVG |

<!-- ozet -->
## Özet

| | |
|---|---|
| **Sorun** | Toplu taşımada sefer sıklığını talebe göre ayarlamak; bunun için talebin saatlik şeklini çıkarmak, hava ve takvimin etkisini ölçmek ve mevcut tarifenin talebe uyup uymadığını sınamak. |
| **Yaklaşım** | 901 hatta 92 gün boyunca saatlik 47,2 milyon kaydı hat × gün × saat paneline indirdim; üzerine ERA5 hava verisi ve elle doğrulanmış bir takvim katmanı ekledim. Arz tarafını GTFS tarifesinden çıkarıp İBB'nin kendi resmî sefer sayılarıyla çapraz doğruladım, yalnızca tutan hatlarda kullandım. |
| **Bulgu** | Saatlik arzı doğrulanabilen 10 hattın 9'unda sefer başına yolcu akşam zirvesinde sabahtan ağır, ama sefer sayıları neredeyse eşit; M3'te akşam seferi sabahtan az. Takvim havadan kat kat önemli; hava değişkenleri tahmin hatasını %8,4 artırdığı için modelden çıkarıldı. İBB'nin iki arz kaynağı 17 raylı hattın 7'sinde çelişiyor. |
| **Önerilen aksiyon** | Akşam zirvesindeki sefer sayısını metro ve tramvay hatlarında yaklaşık üçte bir artırmak (M2 +58, M3 +31, M1 +31, M6 +27) ve M3'ü önceliklendirmek. Öneri yalnızca arzı doğrulanan 10 raylı hattı (yolcunun %20,4'ü) kapsıyor; otobüs ve metrobüs için döneme uygun tarife verisi yok. |

Ayrıntılı anlatım: [ozgurnurettinozturk.com/projeler/istanbul-toplu-tasima-talep-ve-sefer-analizi](https://ozgurnurettinozturk.com/projeler/istanbul-toplu-tasima-talep-ve-sefer-analizi)
<!-- /ozet -->

## Rapor ne yapıyor

Üç soruyu sırayla kovalıyor:

1. **Talep ne zaman oluşuyor?** Saat, gün tipi, hat ve mod kırılımları; 901 hattın yolcu
   yoğunlaşması.
2. **Hava ve takvim bunu ne kadar değiştiriyor?** Saatlik yağış etkisi, resmî tatiller,
   Ramazan, okul takvimi ve iki seçim turu.
3. **Mevcut sefer planı talebin şekline uyuyor mu?** Sefer başına yolcu metriği ve ona
   dayanan bir sefer sıklığı önerisi.

Üçüncü soruda açık verinin sınırına çarpılıyor. Bu sınır gizlenmedi; raporun kendi
bölümü olarak yazıldı.

## Öne çıkan bulgular

- **Akşam zirvesi sabahtan ağır, tarife bunu görmüyor.** Saatlik arzı doğrulanabilen
  10 hattın **9'unda** sefer başına yolcu akşam zirvesinde (17–19) sabah zirvesinden
  (07–09) fazla: M6 %+66, M3 %+59, M2 %+46. Aynı hatlarda sabah ve akşam sefer sayıları
  neredeyse eşit (M2'de 127'ye 124, M4'te 77'ye 78). **M3'te akşam seferi sabahtan az**
  (60'a 53) olmasına rağmen sefer başına yolcu %59 fazla — tek hatta arz talebin ters
  yönünde hareket ediyor.
- **M3'ün günü arzın talebi takip etmediğini tek başına gösteriyor.** Sefer sayısı gün
  boyu 15 ile 23 arasında, pratikte düz. Sefer başına yolcu 134 ile **690** arasında,
  beş kattan fazla oynuyor.
- **Yağış, beklenenin tersine, saate göre yön değiştiriyor.** Sabah zirvesinde talebi
  **artırıyor** (08:00'de %+3,1) — işe gitmek zorunlu, yürüyen ve özel araç kullanan
  toplu taşımaya geçiyor. Gündüz ve akşam düşürüyor (19:00'da %−11,5). Zirve saatlerin
  tamamında net etki **%−1,1**: sabahtaki artış akşamdaki düşüşü büyük ölçüde götürüyor.
- **Takvim havadan kat kat önemli.** Seçim pazarlarında talep *diğer pazarlara* göre
  %−31,0 (14 Mayıs %−35,4, 28 Mayıs %−26,7). Ters yönde en büyük sapma 23 Nisan'da:
  Ramazan Bayramı'nın üçüncü günü ile Ulusal Egemenlik ve Çocuk Bayramı aynı güne geldi
  ve talep pazar ortancasının **%36,4 üzerine** çıktı. Tatil her zaman talebi düşürmüyor.
- **Hava verisi tahmin modelini bozdu.** Sıcaklık, yağış ve rüzgârı eklemek Mayıs ayı
  test hatasını **%8,4 artırdı**. Yağışlı saatlerde bile havasız model daha iyi (%9,64'e
  karşı %11,08). Seçilen model hava değişkenleri olmayan modeldir; diğeri de raporda
  bırakıldı.
- **Örneği olmayan değişken zarar veriyor.** Eğitim döneminde (1 Mart – 30 Nisan) hiç
  seçim günü yok. Model `secim` değişkenini bir kez bile 1 olarak görmedi ve test
  setindeki iki seçim gününde basit ortalama tabanından **belirgin kötü** çıktı: %65,7'ye
  karşı %51,3. Bir değişkeni modele koymak, modelin onu kullanmayı öğrendiği anlamına
  gelmiyor.
- **İBB'nin iki kaynağı birbirini tutmuyor.** GTFS tarifesi ile resmî sefer sayıları
  17 raylı hattın **7'sinde** çelişiyor: T1'de GTFS gerçek seferin yarısını, M8'de iki
  buçuk katını gösteriyor; T5 ve F4 GTFS'te hiç yok. Doğrulanabilen 10 hat yolcunun
  yalnızca **%20,4'ünü** taşıyor. Metrobüs ve otobüsler bu GTFS'te bulunmuyor.
- **Aynı veri, iki doğru cevap.** Ücretsiz geçişin payı satır sayısına göre %26, yolcu
  sayısına göre %14,5. Aktarma için %18,4 ve %9,2. İkisi de doğru hesap; farkı yaratan
  paydanın ne olduğu. Rapor boyunca yolcu ağırlıklı pay kullanıldı.

## Analizde yapılan iki hata ve nasıl yakalandıkları

Her ikisi de tek kaynakla çalışılsaydı fark edilmeden rapora girerdi.

1. **Frekans tabanlı seferler açılmamıştı.** İlk hesapta M7 günde 2 sefer göründü. GTFS'te
   bazı hatlar tek tek sefer yerine &ldquo;şu saatler arasında şu sıklıkta&rdquo; biçiminde
   tanımlanıyor; bu şablon kayıtların açılması gerekiyor. Açılınca M7 364 sefere çıktı.
2. **Şube hatları körlemesine birleştirilmişti.** M1'in A ve B şubeleri resmî tabloda
   birlikte sayılıyor, M2A ve M3A sayılmıyor. Hepsini birleştirmek M2'yi %35, M3'ü %164
   şişirmişti.

Her iki hatayı da İBB'nin resmî sefer sayılarıyla çapraz doğrulama yakaladı.

## Ölçülemeyenler

- Araç içi doluluk: veri binişi sayıyor, inişi saymıyor.
- Araç kapasitesi (tren boyu, vagon sayısı) açık veride yok — hatlar birbiriyle
  karşılaştırılmadı, yalnızca her hat kendi saatleriyle.
- Otobüs ve metrobüs için sefer önerisi: dönemle uyumlu tarife verisi yok. Metrobüs 34
  tek başına 56,4 milyon yolcuyla en büyük hat; önerinin dışında kalması bu çalışmanın
  en büyük boşluğu.
- Tekil etkinlikler (konser, maç, miting): güvenilir, makine okunabilir açık kaynak
  bulunamadı.
- Parasal hesap: veride bilet geliri ve işletme maliyeti yok.

## Dizin

| Yol | İçerik |
|---|---|
| `kod/01_incele.py` | Ham aylık CSV'lerin parçalı profillemesi |
| `kod/02_hazirla.py` | Hat × gün × saat paneli ve ilçe paneli |
| `kod/03_hava.py` | Open-Meteo ERA5 saatlik hava katmanı (üç nokta) |
| `kod/04_takvim.py` | 92 günlük takvim: tatil, Ramazan, okul, seçim |
| `kod/05_arz.py` | GTFS arzı ve resmî sefer sayılarıyla çapraz doğrulama |
| `kod/06_kpi.py` | Sefer başına yolcu metriği |
| `kod/07_model.py` | Saatlik talep tahmini ve karşılaştırma tabanları |
| `kod/08_grafik.py` | Elle yazılmış gömülü SVG grafikler |
| `kod/09_rapor.py` | `rapor.html` üretimi |
| `kod/stil.css` | Rapor stil dosyası |
| `cikti/` | Ara sonuçlar. `.json` özetler depoda; `.pkl` panel dosyaları (108 MB) sürümlenmiyor |
| `veri/` | Ham veri. Depoda **yok**; aşağıdaki adımlarla indirilir |
| `requirements.txt` | Bağımlılıklar |
| `rapor.html` | Tek dosyalık nihai rapor |

## Çalıştırma

```bash
pip install -r requirements.txt

python -P kod/01_incele.py veri
python -P kod/02_hazirla.py veri
python -P kod/03_hava.py veri
python -P kod/04_takvim.py
python -P kod/05_arz.py veri
python -P kod/06_kpi.py
python -P kod/07_model.py
python -P kod/08_grafik.py
python -P kod/09_rapor.py
```

Ham veri `veri/` altına indirilmeli: İBB Açık Veri Portalı'ndan 2023-03, 2023-04 ve
2023-05 aylık saatlik toplu ulaşım dosyaları (toplam ~4,6 GB), GTFS paketi `veri/gtfs/`
altına, raylı sistem sefer sayıları XLSX'i `veri/rayli_sefer.xlsx` olarak. Hava verisi
ilk çalıştırmada indirilip `veri/` içinde önbelleklenir.

## Veri ve gizlilik

Kaynak veri zaten toplulaştırılmış yayımlanıyor, kişi bazlı kayıt içermiyor. Ham dosyalar
bu depoda yeniden yayımlanmamıştır; yalnızca toplulaştırılmış sonuçlar yer alır.
