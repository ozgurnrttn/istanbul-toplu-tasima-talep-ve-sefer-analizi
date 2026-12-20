# -*- coding: utf-8 -*-
"""rapor.html üretimi.  python -P kod/09_rapor.py"""
import json, pathlib

import numpy as np
import pandas as pd

OUT = pathlib.Path("cikti")
J = lambda n: json.load(open(OUT / f"{n}.json", encoding="utf-8"))
IN, HZ, HV, TK = J("inceleme"), J("hazirlik"), J("hava_ozet"), J("takvim_ozet")
AR, KP, MD, G = J("arz"), J("kpi"), J("model"), J("grafik")
CSS = open("kod/stil.css", encoding="utf-8").read()


def tr(x, ond=0):
    return f"{x:,.{ond}f}".replace(",", " ").replace(".", ",")


def yuzde(x, ond=1):
    return "%" + tr(x, ond)


B = []
w = B.append


def tablo(bas, satir, sinif=""):
    h = "".join(f"<th>{x}</th>" for x in bas)
    g = "".join("<tr>" + "".join(f"<td{c[1]}>{c[0]}</td>" if isinstance(c, tuple)
                                 else f"<td>{c}</td>" for c in r) + "</tr>" for r in satir)
    return (f'<div class="tablo"><table class="{sinif}"><thead><tr>{h}</tr></thead>'
            f'<tbody>{g}</tbody></table></div>')


def figur(anah, not_):
    return f'<figure>{G[anah]}<figcaption class="not">{not_}</figcaption></figure>'


# =================================================== rapor içi hesaplar
panel = pd.read_pickle(OUT / "panel.pkl")
takvim = pd.read_pickle(OUT / "takvim.pkl")
hava = pd.read_pickle(OUT / "hava.pkl")

gunluk = panel.groupby("tarih")["yolcu"].sum()
t = takvim.set_index("tarih")
cg = gunluk[(t.calisma_gunu & ~t.secim).reindex(gunluk.index).values]
med_cg = float(cg.median())

# Yağışın zirve saatlerdeki net etkisi — yalnızca olağan çalışma günleri,
# yağışlı saatin aynı saatteki yağışsız ortalamasına göre.
_sa = panel.groupby(["tarih", "saat"])["yolcu"].sum().reset_index()
_sa = (_sa.merge(takvim[takvim.calisma_gunu & ~takvim.secim][["tarih"]], on="tarih")
          .merge(hava[["tarih", "saat", "yagisli"]], on=["tarih", "saat"]))
_o = _sa.groupby(["saat", "yagisli"])["yolcu"].mean().unstack().dropna()
_z = [7, 8, 9, 17, 18, 19]
YAGIS_ZIRVE = float(_o.loc[_z, True].sum() / _o.loc[_z, False].sum() - 1) * 100
YAGIS_SAAT = {s_: float(_o.loc[s_, True] / _o.loc[s_, False] - 1) * 100 for s_ in (8, 12, 19)}

gunluk_yagis = hava.groupby("tarih")["yagis"].sum()
islak = gunluk_yagis[gunluk_yagis > 5].index

ETKI = []
for ad, idx in [
    ("Seçim pazarı", t.index[t.secim]),
    ("Hafta içine denk gelen resmî tatil", t.index[t.resmi_tatil & (t.hafta_gunu < 5)]),
    ("Ramazan çalışma günü", t.index[t.ramazan & t.calisma_gunu & ~t.secim]),
    ("Yağışlı çalışma günü (>5 mm)", t.index[t.calisma_gunu & ~t.secim].intersection(islak)),
]:
    v = gunluk.reindex(idx).dropna()
    if len(v):
        ETKI.append((ad, len(v), float(v.median()), float(v.median() / med_cg - 1) * 100))

tl = panel.groupby("hat")["yolcu"].sum().sort_values(ascending=False)
kum = (tl.cumsum() / tl.sum())
mod = panel.groupby("mod")["yolcu"].sum().sort_values(ascending=False)
mod_pay = mod / mod.sum() * 100

# Pazar gününü çalışma günüyle karşılaştırmak seçim etkisiyle hafta sonu
# etkisini birbirine karıştırır. Seçim etkisini yalıtmak için seçim pazarları
# DİĞER pazarların ortancasıyla karşılaştırılır.
pazarlar = gunluk[(t.hafta_gunu == 6).reindex(gunluk.index).values]
secim_g = t.index[t.secim]
pazar_ref = float(pazarlar.drop(index=secim_g, errors="ignore").median())
SECIM = [(d.strftime("%d %B").replace("May", "Mayıs").replace("April", "Nisan"),
          float(gunluk[d] / pazar_ref - 1) * 100) for d in secim_g]
SECIM_ORT = float(gunluk.reindex(secim_g).median() / pazar_ref - 1) * 100
n23 = pd.Timestamp("2023-04-23")
n23_fark = float(gunluk[n23] / pazarlar.median() - 1) * 100

saatlik = panel.groupby("saat")["yolcu"].sum()
# Zirve karşılaştırması YALNIZCA olağan hafta içi günlerde yapılır. Tüm günler
# toplanırsa hafta sonları oranı şişirir: cumartesi ve pazar sabah zirvesi yok
# denecek kadar küçük, akşam ise dolu. O hesap %17,4 verir ve yanıltıcıdır.
_ol = takvim[(takvim.hafta_gunu < 5) & ~takvim.resmi_tatil & ~takvim.secim
             & ~takvim.yarim_gun][["tarih"]]
hi_saat = panel.merge(_ol, on="tarih").groupby("saat")["yolcu"].sum()
ZIRVE = float(hi_saat.loc[17:19].sum() / hi_saat.loc[7:9].sum() - 1) * 100
AY = {a["dosya"][-10:-4]: a for a in IN["aylar"]}

dog = {d["hat"]: d for d in AR["dogrulama"]}
sapan = [d for d in AR["dogrulama"] if d["durum"] != "dogrulandi"]
kar = sorted(KP["hat_karsilastirmasi"], key=lambda r: -r["aksam_sabah_farki_yuzde"])
ek_hes = [(r["hat"], r["aksam_sefer"],
           r["aksam_sefer"] * (r["aksam_sefer_basina"] / r["sabah_sefer_basina"] - 1))
          for r in kar if r["aksam_sabah_farki_yuzde"] > 1]
buyuk = [(h, m, e) for h, m, e in ek_hes if h not in ("TF2", "F1")]
ek_buyuk = sum(e for _, _, e in buyuk) / sum(m for _, m, _ in buyuk) * 100

BOLUM = [
    ("ozet", "Yönetici özeti"), ("kaynak", "Veri kaynağı ve kapsam"),
    ("kalite", "Veri kalitesi ve temizlik"), ("karar", "Ölçüm kararları"),
    ("talep", "Talep: saat, gün, hat"), ("hava", "Hava koşulları"),
    ("takvim", "Takvim etkileri"), ("arz", "Arz verisi: iki kaynak, bir çelişki"),
    ("sefer", "Sefer başına yolcu"), ("oneri", "Sefer sıklığı önerisi"),
    ("model", "Talep tahmin modeli"), ("sinir", "Ölçülemeyenler ve sınırlamalar"),
    ("kaynakca", "Kaynaklar ve yöntem"),
]

# =================================================== KAPAK
w(f'''<header class="kapak"><div class="sar">
<span class="etiket">Ulaşım veri analitiği · vaka çalışması</span>
<h1>İstanbul Toplu Taşımada<br><span>Talep, Arz ve Sefer Planlaması</span></h1>
<p class="ozet-cumle">İBB'nin saatlik toplu taşıma verisinden üç ay: {tr(HZ["okunan_satir"])} kayıt,
{tr(HZ["yolcu_toplam"]/1e6, 1)} milyon yolcu, {HZ["hat"]} hat. Rapor üç soruyu kovalıyor: talep
<em>ne zaman</em> oluşuyor, hava ve takvim bunu <em>ne kadar</em> değiştiriyor, ve mevcut sefer
planı talebin şekline <em>uyuyor mu</em>. Üçüncü soruda açık verinin sınırına çarpıyoruz; o sınır
raporun bulgularından biri olarak yazıldı.</p>
<dl class="kunye">
<div><dt>Veri dönemi</dt><dd>01.03.2023 – 31.05.2023<small>{HZ["gun"]} gün · 2 208 saat · kesintisiz</small></dd></div>
<div><dt>Veri kaynağı</dt><dd><a href="https://data.ibb.gov.tr/">İBB Açık Veri Portalı</a>
<small>Saatlik Toplu Ulaşım Verisi · İBB Açık Veri Lisansı</small></dd></div>
<div><dt>Analiz birimi</dt><dd>Hat × gün × saat<small>{tr(HZ["panel_satir"])} satırlık panel · {HZ["hat"]} hat · {len(HZ["mod"])} mod</small></dd></div>
<div><dt>Ek kaynaklar</dt><dd>GTFS tarifesi, resmî sefer sayıları, ERA5 hava<small>arz verisi yalnızca doğrulanabilen hatlarda kullanıldı</small></dd></div>
</dl></div></header>''')

w('<main class="sar">')
w('<nav class="toc"><h2>İçindekiler</h2><ol>' +
  "".join(f'<li><a href="#{a}">{b}</a></li>' for a, b in BOLUM) + '</ol></nav>')

# =================================================== 1 OZET
aks = KP["aksami_agir_hat"]
w(f'''<h2 id="ozet">1 · Yönetici özeti</h2>
<p>İstanbul'da üç ayda {tr(HZ["yolcu_toplam"]/1e6, 1)} milyon biniş yapıldı. Bu rapordaki üç
bulgunun ortak noktası şu: <strong>talep hakkında bildiklerimiz, arz hakkında
bildiklerimizden çok daha fazla.</strong></p>

<div class="kpi">
<div><div class="d">{yuzde(ZIRVE)}</div>
<div class="e">Olağan hafta içi günlerde akşam zirvesi (17–19), sabah zirvesinden (07–09)
bu kadar yüksek</div></div>
<div><div class="d c2">{aks} / {len(kar)}</div><div class="e">Sefer başına yolcu yükü akşam
sabahtan ağır olan hat; sefer sayıları ise neredeyse eşit</div></div>
<div><div class="d c3">{yuzde(SECIM_ORT)}</div><div class="e">Seçim pazarlarında talep,
<em>diğer pazarların</em> ortancasına göre</div></div>
<div><div class="d cw">{yuzde(AR["saatlik_kullanilabilir_yolcu_payi"]*100)}</div>
<div class="e">Yolcunun, saatlik arz verisi doğrulanabilen hatlarda taşınan payı</div></div>
</div>

<h3>Üç bulgu</h3>
<p><strong>Bir: akşam zirvesi sabahtan ağır, tarife bunu görmüyor.</strong> Saatlik arzı
doğrulanabilen {len(kar)} hattın {aks}'unda sefer başına düşen yolcu akşam zirvesinde sabah
zirvesinden fazla. Aynı hatlarda sabah ve akşam sefer sayıları neredeyse eşit. M3'te akşam
seferi sabahtan <em>az</em> olmasına rağmen sefer başına yolcu
%{tr([r for r in kar if r["hat"]=="M3"][0]["aksam_sabah_farki_yuzde"], 0)} fazla.</p>

<p><strong>İki: takvim havadan kat kat önemli.</strong> Yağışın zirve saatlerdeki net etkisi
{yuzde(YAGIS_ZIRVE)}, yani pratikte sıfır. Takvim ise değiştiriyor: seçim pazarında talep diğer pazarlara göre {yuzde(SECIM_ORT)},
Ramazan çalışma günü çalışma günü ortancasına göre {yuzde(ETKI[2][3])}. Tahmin modelinde hava değişkenlerini eklemek
test hatasını %{tr(abs(MD["hava_degiskenlerini_eklemenin_etkisi"])*100, 1)}
<em>artırdı</em>; model havasız haliyle kullanıldı.</p>

<p><strong>Üç: arz verisi talep verisi kadar iyi değil.</strong> İBB'nin iki kaynağı —
GTFS tarifesi ve resmî sefer sayıları — {len(AR["dogrulama"])} raylı hattın
{len(sapan)}'sinde birbirini tutmuyor. Metrobüs ve otobüsler GTFS'te hiç yok. Sefer önerisi
bu yüzden yalnızca doğrulanabilen hatlar için yapıldı, kalanı için yapılmadı.</p>

<div class="kutu dikkat"><span class="bas">Bu rapor neyi yapmıyor</span>
Araç içi doluluk hesaplamıyor: veri binişi sayıyor, inişi saymıyor, araç kapasitesi açık
veride yok. Metrobüs ve otobüs hatları için sefer sıklığı önermiyor. Tekil etkinliklerin
(konser, maç, miting) etkisini ölçmüyor; güvenilir açık kaynak bulunamadı. Parasal bir
hesap içermiyor: veride bilet geliri yok.</div>''')

# =================================================== 2 KAYNAK
w(f'''<h2 id="kaynak">2 · Veri kaynağı ve kapsam</h2>
<p>Ana kaynak İBB Açık Veri Portalı'nın <em>Saatlik Toplu Ulaşım Verisi</em> seti. Her satır
bir hat, bir gün, bir saat ve bir bilet türü için toplam biniş sayısını veriyor. Kişi bazlı
veri yok; set zaten toplulaştırılmış geliyor.</p>

{tablo(["Ay", "Satır", "Yolcu", "Hat", "Dosya"], [
    [f"2023-{a[-2:]}", tr(AY[a]["satir"]), tr(panel[panel.tarih.dt.month == int(a[-2:])]["yolcu"].sum()/1e6, 1) + " M",
     len(set(panel[panel.tarih.dt.month == int(a[-2:])].hat)), tr(AY[a]["bayt"]/1e9, 2) + " GB"]
    for a in ["202303", "202304", "202305"]] + [
    [("<strong>Toplam</strong>", ""), ("<strong>" + tr(HZ["okunan_satir"]) + "</strong>", ""),
     ("<strong>" + tr(HZ["yolcu_toplam"]/1e6, 1) + " M</strong>", ""),
     ("<strong>" + str(HZ["hat"]) + "</strong>", ""),
     ("<strong>" + tr(sum(AY[a]["bayt"] for a in AY)/1e9, 2) + " GB</strong>", "")]])}

<h3>Dönem neden Mart–Mayıs 2023</h3>
<p>Set Ocak 2020'den Aralık 2024'e kadar 60 aylık dosya içeriyor, ama hepsi kullanılabilir
değil. İki dosya yalnızca başlık satırından ibaret (187 bayt, sıfır kayıt). Üç dosya
komşularının beşte biri boyutunda. Bir dosya daha aynı şekilde eksik. Seçilen üç ay bu
bozuk dosyaların hiçbirine denk gelmiyor.</p>
<p>İkinci kısıt arz tarafından geldi: GTFS tarifesinin servis takvimi
31.12.2022 – 31.12.2024 arasını kapsıyor. Talep ile tarifenin aynı dönemde olması şart;
bu da pencereyi 2023–2024'e sıkıştırdı. Mart–Mayıs 2023 ayrıca iki resmî tatil, bir
Ramazan Bayramı ve iki seçim turu içerdiği için takvim etkisini ölçmeye elverişli.</p>

<h3>Yan kaynaklar</h3>
<ul>
<li><strong>GTFS tarifesi</strong> (İBB Açık Veri): hat × saat planlanan sefer. {len(AR["dogrulama"])} raylı
hat için kullanıldı, çapraz doğrulamadan geçenlerde.</li>
<li><strong>Raylı sistemler hat bazlı sefer sayıları</strong> (İBB Açık Veri, XLSX): 2023 için hat
başına günlük ortalama sefer. GTFS'in doğrulama ölçütü.</li>
<li><strong>Open-Meteo ERA5</strong> (CC BY 4.0): {HV["saat_sayisi"]} saat sıcaklık, yağış, rüzgâr, nem.
İstanbul'un üç noktasından alındı; sıcaklık ortalandı, yağışta <em>en yüksek</em> değer
kullanıldı — şehrin bir yerinde yağmur varsa yolculuk etkilenir.</li>
<li><strong>Takvim</strong>: resmî tatiller, Ramazan, okul tatilleri ve iki seçim turu elle
kodlandı, tarihleri kaynaktan doğrulandı.</li>
</ul>''')

# =================================================== 3 KALITE
w(f'''<h2 id="kalite">3 · Veri kalitesi ve temizlik</h2>
<p>{tr(HZ["okunan_satir"])} satır okundu, {tr(HZ["panel_satir"])} satırlık panele indirildi.
Beklenmedik biçimde temiz bir set: negatif ya da sıfır yolcu yok, geçiş sayısının yolcu
sayısından küçük olduğu tek satır yok, {HZ["gun"]} günün hepsi eksiksiz.</p>

{tablo(["Durum", "Satır", "Karar"], [
    ["Sayım dışı işlem türü (denetim, giriş-çıkış, kullanılmayan grup)",
     tr(HZ["sayim_disi_satir"]), "Toplamlardan çıkarıldı"],
    ["Boş bilet türü", tr(HZ["bos_bilet_satir"]), "<code>BİLİNMİYOR</code> olarak kodlandı, satır tutuldu"],
    ["Boş ilçe", tr(HZ["bos_ilce_satir"]), "Yalnızca ilçe panelinden düşüldü"],
    ["Boş durak bilgisi", tr(HZ["durak_bos_satir"]), "Sütun tamamen bırakıldı (%61 boş)"],
])}

<div class="kutu"><span class="bas">Boş alanı silmek yerine kodlamak</span>
Boş bilet türü {tr(HZ["bos_bilet_satir"])} satırda görünüyor. Bu satırları atmak yolcu
toplamını düşürürdü; bilet türü bilinmiyor olsa da yolculuk gerçekleşti. Satırlar
<code>BİLİNMİYOR</code> etiketiyle tutuldu ve yalnızca bilet türü kırılımında ayrı
gösterildi. Aynı mantık ilçe için de geçerli: ilçe bilinmiyorsa satır ilçe panelinden
düşer, hat panelinde kalır.</div>

{figur("bilet", "Yolcu ağırlıklı paylar. Satır ağırlıklı hesapla aynı veriden farklı sayılar çıkıyor.")}

<div class="kutu uyari"><span class="bas">Aynı veri, iki doğru cevap</span>
Ücretsiz geçişin payı satır sayısına göre %26, yolcu sayısına göre {yuzde(HZ["ucretsiz_pay"]*100)}.
Aktarma için %18,4 ve {yuzde(HZ["aktarma_pay"]*100)}. İkisi de doğru hesap; farkı yaratan
paydanın ne olduğu. Ücretsiz geçiş kayıtları küçük hatlarda ve düşük yoğunluklu saatlerde
yoğunlaştığı için satır sayısında ağırlığı büyük, yolcu sayısında küçük. Bu rapor boyunca
<strong>yolcu ağırlıklı</strong> pay kullanıldı; sorulan soru &ldquo;kaç kişi&rdquo;,
&ldquo;kaç kayıt&rdquo; değil.</div>''')

# =================================================== 4 KARAR
w(f'''<h2 id="karar">4 · Ölçüm kararları</h2>
<p>Birkaç karar sonuçları doğrudan etkiliyor; hepsi burada açık yazıldı.</p>
{tablo(["Karar", "Seçim", "Gerekçe"], [
    ["Yolcu mu, geçiş mi", "<code>number_of_passenger</code>",
     "Geçiş sayısı da taşındı ama ana ölçü yolcu; soru kaç kişi taşındığı"],
    ["Aktarmalar", "Ayrı sütunda tutuldu, toplamdan düşülmedi",
     "Aktarma da bir biniştir ve araç kapasitesini kullanır"],
    ["Sayım dışı işlemler", "Toplamlardan çıkarıldı",
     "Denetim ve giriş-çıkış kayıtları yolculuk değil"],
    ["Yağışın şehir geneli ölçüsü", "Üç noktanın <em>en yükseği</em>",
     "Şehrin bir yerindeki yağmur o hattaki yolculuğu etkiler; ortalama bunu söndürür"],
    ["Sıcaklığın ölçüsü", "Üç noktanın ortalaması",
     f"Noktalar arası fark ortalama {tr(HV['noktalar_arasi_sicaklik_farki_ort'], 2)} °C; ortalama temsil ediyor"],
    ["Sefer başına yolcu", "Hat içi saat karşılaştırması",
     "Araç kapasitesi açık veride yok; hatlar birbiriyle karşılaştırılamaz"],
])}''')

# =================================================== 5 TALEP
w(f'''<h2 id="talep">5 · Talep: saat, gün, hat</h2>
{figur("saat", "Gün tipine göre saatlik ortalama. Resmî tatil ve seçim günleri dışarıda bırakıldı.")}
<p>Hafta içi iki zirve var ve <strong>akşam zirvesi sabahtan yüksek</strong>: 17–19 toplamı
07–09 toplamının {yuzde(ZIRVE)} üzerinde. Bu, sabah
zirvesinin daha sivri olduğu klasik işe gidiş-geliş örüntüsünün tersi. Sebebi muhtemelen
dağılma: sabah işe gidiş dar bir saat aralığına sıkışıyor ama akşam dönüş alışveriş,
sosyalleşme ve farklı mesai bitişleriyle birleşiyor. Veri bu yorumu doğrulayamaz, yalnızca
örüntüyü gösterir.</p>

{figur("yogunlasma", "Hatlar yolcu sayısına göre sıralandı, birikimli pay çizildi.")}
<p>İlk 10 hat yolcunun {yuzde(kum.iloc[9]*100)}'ini taşıyor; ilk 50 hat {yuzde(kum.iloc[49]*100)}'ini.
Geri kalan {HZ["hat"]-50} hat üçte birden azını. Sefer planlamasında bu iyi haber: az sayıda
hatta yapılacak doğru müdahale sistemin büyük kısmını etkiler.</p>

{tablo(["Mod", "Yolcu", "Pay"], [[m, tr(mod[m]/1e6, 1) + " M", yuzde(mod_pay[m])] for m in mod.index])}
<p>Otoyol (otobüs ve metrobüs) hâlâ en büyük mod. Raylı sistem ikinci sırada ama arz verisi
yalnızca orada mevcut — raporun arz bölümündeki kısıt buradan geliyor.</p>''')

# =================================================== 6 HAVA
w(f'''<h2 id="hava">6 · Hava koşulları</h2>
{figur("yagis", "Yağışlı saatin aynı saatteki yağışsız ortalamaya göre farkı.")}
<p>Beklenti yağışın talebi düşürmesiydi. Ölçüm daha ilginç bir şey söylüyor: <strong>yağış
saate göre ters yönde çalışıyor.</strong> Sabah zirvesinde talep artıyor — işe gitmek zorunlu,
yürüyen ya da özel araç kullanan toplu taşımaya geçiyor. Gündüz ve akşam ise düşüyor; o
saatlerdeki yolculukların bir kısmı ertelenebilir.</p>
<p>Zirve saatlerin tamamında net etki {yuzde(YAGIS_ZIRVE)} düzeyinde, yani pratikte sıfır.
Sabahtaki artış ({yuzde(YAGIS_SAAT[8])} saat 08'de) ile akşamdaki düşüş
({yuzde(YAGIS_SAAT[19])} saat 19'da) birbirini büyük ölçüde götürüyor. Kuvvetli yağışta
bile tablo değişmiyor. Üç aylık pencerede {HV["yagisli_saat"]} yağışlı saat var
({yuzde(HV["yagisli_saat_pay"]*100)}), {HV["kuvvetli_yagisli_saat"]} tanesi kuvvetli; örneklem
sabah/akşam ayrımı için yeterli, daha ince kırılımlar için değil.</p>
<div class="kutu"><span class="bas">Bu bir nedensellik iddiası değil</span>
Yağışlı saatler rastgele dağılmıyor: mevsim, haftanın günü ve saat ile birlikte hareket
ediyorlar. Buradaki sayılar koşullu ortalama farkıdır. Yağışın nedensel etkisini ölçmek
için daha uzun bir pencere ve mevsim kontrolü gerekir.</div>''')

# =================================================== 7 TAKVIM
w(f'''<h2 id="takvim">7 · Takvim etkileri</h2>
{figur("gunluk", "Günlük toplam. Gölgeli bölge Ramazan; işaretli günler tatil ve seçim.")}
{tablo(["Gün tipi", "Gün", "Ortanca yolcu", "Çalışma günü ortancasına göre"], [
    [ad, n, tr(v/1e6, 2) + " M", ("%+" if f >= 0 else "%") + tr(f, 1)] for ad, n, v, f in ETKI])}
<p>Takvim etkisi havanın bir ve iki basamak üstünde. Tablodaki karşılaştırma tabanı çalışma
günü ortancası; seçim pazarları için bu taban iki etkiyi birbirine karıştırır, çünkü pazar
olmanın kendisi talebi zaten düşürüyor. Seçim etkisini yalıtmak için seçim günleri
<em>diğer pazarlarla</em> karşılaştırıldı:
{", ".join(f"{a} {yuzde(f)}" for a, f in SECIM)}. Etki yalnızca
&ldquo;pazar olması&rdquo;ndan gelmiyor.</p>
<p>Ters yönde en büyük sapma 23 Nisan'da: Ramazan Bayramı'nın üçüncü günü ile Ulusal Egemenlik
ve Çocuk Bayramı aynı güne denk geldi ve talep pazar ortancasının
%{tr(n23_fark, 1)} üzerine çıktı. Tatil her zaman talebi düşürmüyor; <em>hangi</em> tatil
olduğu önemli.</p>
<div class="kutu uyari"><span class="bas">Günlük örneklem küçük</span>
Bu tablodaki karşılaştırmalar gün düzeyinde yapılıyor ve {HZ["gun"]} günlük bir pencerede
seçim günü sayısı 2, hafta içine denk gelen resmî tatil 3. Saatlik karşılaştırmalar (yağış
bölümü) binlerce gözleme dayanıyor; buradaki günlük rakamlar çok daha oynak. Yön güvenilir,
büyüklük değil.</div>''')

# =================================================== 8 ARZ
w(f'''<h2 id="arz">8 · Arz verisi: iki kaynak, bir çelişki</h2>
<p>Sefer sıklığı önerebilmek için planlanan sefer sayısı gerekiyor. İBB bunu iki ayrı yerde
yayımlıyor ve iki kaynak birbirini tutmuyor.</p>
{figur("arz", "Her hat için GTFS'ten sayılan hafta içi sefer, resmî günlük ortalamaya bölündü.")}
<p>{len(AR["dogrulama"])} raylı hattın {len(AR["saatlik_kullanilabilir_hat"])}'i ±%25 bandında;
bunlar yolcunun {yuzde(AR["saatlik_kullanilabilir_yolcu_payi"]*100)}'ini taşıyor. Kalan
{len(sapan)} hatta fark ciddi: T1'de GTFS gerçek seferin yarısını, M8'de iki buçuk katını
gösteriyor. T5 ve F4 GTFS'te hiç yok.</p>
<p>Metrobüs ve otobüs hatları bu GTFS'te bulunmuyor. İETT'nin ayrı bir GTFS'i var ve otobüsleri
kapsıyor, ama servis takvimi Mart 2026 tarihli — talep verisinden üç yıl sonrası. 2023
talebini 2026 tarifesiyle bölmek yanıltıcı bir sayı üretirdi; bu yüzden nicel hesaba
katılmadı.</p>

<div class="kutu dikkat"><span class="bas">Bu analizde yapılan iki hata ve nasıl yakalandıkları</span>
İlk hesapta M7 günde 2 sefer göründü. Sebep GTFS'in frekans tabanlı tanımı: bazı hatlar tek
tek sefer yerine &ldquo;şu saatler arasında şu sıklıkta&rdquo; biçiminde yazılıyor ve bu
şablon kayıtların açılması gerekiyor. Açılınca M7 364 sefere çıktı.<br><br>
İkinci hata şube hatlarında. M1'in A ve B şubeleri resmî tabloda birlikte sayılıyor, ama M2A
ve M3A sayılmıyor. Hepsini birleştirmek M2'yi %35, M3'ü %164 şişirmişti. Her iki hatayı da
resmî sefer sayılarıyla çapraz doğrulama yakaladı; tek kaynakla çalışılsa ikisi de fark
edilmeden rapora girerdi.</div>

<div class="kutu"><span class="bas">Şube birleştirmesinde döngüsellik var</span>
M1 ancak şubeleri toplanınca resmî sayıyla uyuşuyor (1,03), M2 ve M3 ise şubesiz uyuşuyor
(0,94 ve 1,10). Resmî tablonun şubeleri nasıl saydığı belgelenmiş değil, dolayısıyla burada
&ldquo;tutan&rdquo; varyant seçilmiş oluyor. Bu kısmen döngüsel bir seçimdir. İki varyantın
oranı da <code>cikti/arz.json</code> içinde saklandı.</div>''')

# =================================================== 9 SEFER
w(f'''<h2 id="sefer">9 · Sefer başına yolcu</h2>
<p>Arz ile talebin buluştuğu tek metrik: bir hattın belirli bir saatindeki ortalama biniş
sayısının, aynı saatte planlanan sefer sayısına bölümü.</p>
{figur("m3", "M3 hattı, hafta içi. Sütunlar planlanan sefer, çizgi sefer başına yolcu.")}
<p>Grafik raporun özeti gibi. Sefer sayısı gün boyu 15 ile 23 arasında, pratikte düz. Sefer
başına yolcu ise 134 ile 690 arasında, beş kattan fazla oynuyor. Arz talebin şeklini takip
etmiyor.</p>
{figur("zirve", "Doğrulanmış 10 hat, hafta içi. Sağda sabah ve akşam sefer sayıları.")}
<div class="kutu"><span class="bas">Neden hat düzeyindeki fark sistem toplamından büyük</span>
Sistem genelinde akşam zirvesi sabahtan {yuzde(ZIRVE)} yüksek, ama tek tek hatlarda sefer
başına fark %13 ile %66 arasında. İki sebebi var. Birincisi, buradaki ölçü sefere bölünüyor;
akşam sefer sayısı sabahtan az olan hatlarda bölme farkı büyütüyor. İkincisi, bu 10 hat
sistemin tamamı değil: {aks} tanesi akşam ağırlıklı, ama sabah ağırlıklı hatlar
(M9, metrobüs 34A) sistem toplamında bunu dengeliyor.</div>
<p>{aks} hatta akşam yükü sabahtan ağır. Sefer sayılarına bakıldığında tarifenin iki zirveyi
simetrik kabul ettiği görülüyor. M3'te durum daha belirgin: akşam sefer sayısı sabahtan
<em>az</em>, sefer başına yolcu %59 fazla.</p>
<div class="kutu uyari"><span class="bas">Bu bir doluluk ölçüsü değil</span>
Pay biniş sayısıdır. Bir yolcu bindiği yerde sayılır, indiği yerde sayılmaz; yol boyunca
araçta kaç kişi olduğu bilinmiyor. Araç kapasiteleri (tren boyu, vagon sayısı) da açık veride
yok. Bu yüzden hatlar birbiriyle karşılaştırılmadı; her hat yalnızca kendi saatleriyle
karşılaştırıldı. Sabah ile akşam karşılaştırması bu kurala uyuyor, çünkü aynı hatta aynı
araçlar çalışıyor.</div>''')

# =================================================== 10 ONERI
w(f'''<h2 id="oneri">10 · Sefer sıklığı önerisi</h2>
{figur("oneri", "Akşam zirvesindeki sefer başına yükü sabah zirvesi düzeyine indirmek için gereken ek sefer.")}
{tablo(["Hat", "Mevcut 17–19 seferi", "Gereken ek", "Değişim"], [
    [h, int(m), "+" + str(int(round(e))), "%+" + tr(e/m*100, 0)] for h, m, e in ek_hes])}
<p>Metro ve tramvay hatlarıyla sınırlandığında ek sefer ihtiyacı
<strong>%{tr(ek_buyuk, 1)}</strong>. TF2 ve F1 küçük hatlar olduğu için yüzdeleri büyük
görünüyor; tek bir toplam rakam vermek yanıltıcı olurdu, bu yüzden ayrı gösterildi.</p>
<p>Öncelik sırası sefer sayısıyla ek ihtiyacın çarpımına göre: <strong>M2</strong> (+58 sefer),
<strong>M3</strong> (+31), <strong>M1</strong> (+31), <strong>M6</strong> (+27). M3 listenin
başında olmasa da en acil olanı, çünkü tek hat orada arz talebin ters yönünde hareket
ediyor.</p>
<div class="kutu"><span class="bas">Hedef normatif bir seçim</span>
&ldquo;Akşam yükünü sabah düzeyine indirmek&rdquo; bir karar, veriden çıkan bir zorunluluk
değil. Sabah zirvesinin kendisi de rahat olmayabilir; o durumda bu hesap yetersiz kalır.
Gerçek planlama araç kapasitesi, konfor standardı, araç ve personel kısıtı ile yapılır.
Buradaki rakam &ldquo;şu kadar sefer ekleyin&rdquo; değil, &ldquo;iki zirve arasındaki
dengesizlik şu büyüklükte&rdquo; olarak okunmalı.</div>''')

# =================================================== 11 MODEL
oz = MD["ozel_gunler"]
w(f'''<h2 id="model">11 · Talep tahmin modeli</h2>
<p>Hedef: hat × gün × saat düzeyinde biniş sayısı. Eğitim 1 Mart – 30 Nisan
({MD["egitim_gun"]} gün), test 1 – 31 Mayıs ({MD["test_gun"]} gün). Rastgele ayrım değil,
takvime göre ayrım; amaç geleceği tahmin etmek.</p>
<p>Modelin gördüğü her değişken tahmin anında gerçekten bilinebilir: saat ve gün takvimden,
tatil ve Ramazan yıl başından, seçim tarihi haftalar öncesinden, hava ise 1–3 günlük
tahminden. Gecikmeli değişken <em>yok</em>: ay boyu tahmin yapılırken dünün gerçekleşen
değeri elde olmaz.</p>

{figur("model", "Mayıs ayı için ağırlıklı mutlak yüzde hata (WAPE).")}

<div class="kutu uyari"><span class="bas">Hava verisi modeli bozdu</span>
Sıcaklık, yağış ve rüzgârı eklemek test hatasını
%{tr(abs(MD["hava_degiskenlerini_eklemenin_etkisi"])*100, 1)} <strong>artırdı</strong>.
Yağışlı saatlerde bile havasız model daha iyi: %{tr(oz["yagisli saat"]["WAPE_model_sade"]*100, 2)}'e
karşı %{tr(oz["yagisli saat"]["WAPE_model_havali"]*100, 2)}. Bu tutarlı bir sonuç: yağışın zirve
saatlerdeki etkisi zaten sıfıra yakındı. Model iki aylık eğitim verisinde bu zayıf ilişkiyi
gerçek bir örüntü sanıp öğrendi, Mayıs'ta işe yaramadı. Seçilen model hava değişkenleri
olmayan modeldir; diğeri de raporda bırakıldı.</div>

{figur("kesit", "Kesitlere göre hata. Model = havasız model.")}
<p>Kazanç zirve saatlerde en yüksek — sefer planlaması açısından tam istenen yer. Ama seçim
günlerinde model tabandan belirgin kötü:
%{tr(oz["secim gunu"]["WAPE_model_sade"]*100, 1)}'e karşı %{tr(oz["secim gunu"]["WAPE_taban1"]*100, 1)}.</p>
<div class="kutu dikkat"><span class="bas">Örneği olmayan değişken zarar verir</span>
Eğitim döneminde (1 Mart – 30 Nisan) hiç seçim günü yok. Model <code>secim</code>
değişkenini bir kez bile 1 olarak görmedi; test setindeki iki seçim gününde bu değişken ona
yardım edemedi, ağacın yanlış dalına yönlendirdi. Basit ortalama tabanı bu durumda daha
dayanıklı çıktı. Ders şu: bir değişkeni modele koymak, modelin onu kullanmayı öğrendiği
anlamına gelmiyor.</div>

{tablo(["Hat", "Test ayı yolcu", "Model", "Taban"], [
    [r["hat"], tr(r["yolcu"]/1e6, 1) + " M", yuzde(r["WAPE_model_sade"]*100, 2),
     yuzde(r["WAPE_taban1"]*100, 2)] for r in MD["hat_bazinda"][:10]])}
<p>Kazanç büyük hatlarda yoğunlaşıyor; tahminin işe yarayacağı yer orası. Toplamda model
tabanı %{tr(MD["secilen_modelin_taban1_uzerine_kazanci"]*100, 1)} geçiyor. Mütevazı bir rakam ve
öyle sunuluyor: saat, gün ve takvim talebin büyük kısmını zaten açıklıyor; makine öğrenmesi
geri kalan dilimi iyileştiriyor.</p>''')

# =================================================== 12 SINIR
w(f'''<h2 id="sinir">12 · Ölçülemeyenler ve sınırlamalar</h2>
<ul>
<li><strong>Araç içi doluluk ölçülemedi.</strong> Veri binişi sayıyor, inişi saymıyor. Hangi
durakta kaç kişinin indiği bilinmediği için hat boyunca doluluk profili çıkarılamıyor.</li>
<li><strong>Araç kapasitesi yok.</strong> Tren boyu, vagon sayısı, otobüs tipi açık veride
bulunmuyor. Bu yüzden hatlar birbiriyle karşılaştırılmadı.</li>
<li><strong>Otobüs ve metrobüs için sefer önerisi yapılamadı.</strong> Dönemle uyumlu tarife
verisi yok. Metrobüs 34 tek başına {tr(float(tl.get("34", 0))/1e6, 1)} milyon yolcuyla en
büyük hat; önerinin dışında kalması bu raporun en büyük boşluğu.</li>
<li><strong>Tekil etkinlikler kapsanmadı.</strong> Konser, maç ve miting tarihleri için
güvenilir, makine okunabilir bir açık kaynak bulunamadı. Model bu günleri olağan gün sanıyor.</li>
<li><strong>Seçim etkisi genellenemez.</strong> Pencerede iki seçim günü var. Yön açık,
büyüklük tek bir seçime dayanıyor.</li>
<li><strong>Üç ay mevsimsellik için kısa.</strong> Yaz ve kış dönemleri yok; okul takviminin
tam etkisi, tatil sezonu ve kış koşulları ölçülemedi.</li>
<li><strong>Nedensellik iddiası yok.</strong> Tüm sayılar koşullu ortalama farkıdır.</li>
<li><strong>Parasal hesap yok.</strong> Veride bilet geliri ve işletme maliyeti bulunmuyor;
ek seferlerin maliyeti hesaplanmadı.</li>
</ul>

<h3>Veri yayımcısına öneri</h3>
<p>Bu raporun arz tarafındaki boşluğu üç yayınla kapanır: GTFS'in <em>tüm</em> hatları
kapsaması (otobüs ve metrobüs dahil), geçmiş tarihli GTFS anlık görüntülerinin arşivlenmesi,
ve hat bazlı araç kapasitesi bilgisi. Üçü de tarife sistemlerinde zaten mevcut; yayımlanması
yeni veri toplamayı gerektirmiyor.</p>''')

# =================================================== 13 KAYNAKCA
w(f'''<h2 id="kaynakca">13 · Kaynaklar ve yöntem</h2>
<ul>
<li>İBB Açık Veri Portalı — Saatlik Toplu Ulaşım Verisi (İBB Açık Veri Lisansı)</li>
<li>İBB Açık Veri Portalı — Public Transport GTFS Data</li>
<li>İBB Açık Veri Portalı — Raylı Sistemler Günlük/Aylık/Yıllık Hat Bazlı Sefer Sayıları</li>
<li>Open-Meteo Historical Weather API (ERA5), CC BY 4.0</li>
</ul>
<p><strong>Yöntem:</strong> Python, pandas, numpy, scikit-learn. Panel hat × gün × saat
düzeyinde kuruldu. Tahmin modeli <code>HistGradientBoostingRegressor</code>, 400 iterasyon,
öğrenme hızı 0,08, hat kategorik değişken olarak. Hata ölçüsü WAPE; gece saatlerinde yolcu
tek haneye indiği ve MAPE orada patladığı için MAPE kullanılmadı.</p>
<p><strong>Veri gizliliği:</strong> Kaynak veri zaten toplulaştırılmış yayımlanıyor, kişi
bazlı kayıt içermiyor. Ham dosyalar bu raporda yeniden yayımlanmamıştır; yalnızca
toplulaştırılmış sonuçlar yer alır.</p>
<p>Grafikler elle yazılmış SVG'dir; rapor çevrimdışı çalışır, hiçbir dış kaynağa bağlanmaz.</p>''')

w('</main>')
w(f'''<footer class="ayrac"><div class="sar">
<p>Veri dönemi 01.03.2023 – 31.05.2023 · {tr(HZ["okunan_satir"])} kayıt ·
{tr(HZ["yolcu_toplam"]/1e6, 1)} milyon yolcu · {HZ["hat"]} hat</p>
</div></footer>''')

stil = CSS if CSS.lstrip().startswith("<style>") else "<style>" + CSS + "</style>"
if "</style>" not in stil:
    stil += "</style>"

html = f'''<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>İstanbul Toplu Taşımada Talep, Arz ve Sefer Planlaması</title>
<meta name="description" content="İBB saatlik toplu taşıma verisiyle talep örüntüleri, hava ve takvim etkileri, sefer başına yolcu analizi ve saatlik talep tahmin modeli.">
{stil}
</head><body>
{"".join(B)}
</body></html>'''

pathlib.Path("rapor.html").write_text(html, encoding="utf-8")
print("tamam", len(html), "karakter ·", html.count("<svg"), "SVG ·",
      html.count("<table"), "tablo")
