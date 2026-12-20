# -*- coding: utf-8 -*-
"""Arz katmanı: hat başına sefer sayısı ve saatlik dağılımı.

Kullanım:  python -P kod/05_arz.py veri
Çıktı:     cikti/arz.pkl        hat × gün tipi × saat -> sefer sayısı (yalnız GTFS)
           cikti/arz.json       hat sınıflaması, çapraz doğrulama tablosu

İKİ KAYNAK, TEK DOĞRULAMA
  A) İBB "Raylı Sistemler Hat Bazlı Sefer Sayıları" (XLSX): 2023 için hat
     başına GÜNLÜK ortalama sefer. Yetkili ve dönemle aynı, ama saatlik değil.
  B) İBB "Public Transport GTFS Data": saatlik dağılımı verir. Takvimi
     2022-12-31 – 2024-12-31, yani dönemle uyumlu.

  B'nin hafta içi sefer sayısı A ile karşılaştırılır. Yalnızca ±%25 içinde
  kalan hatlarda GTFS'in SAATLİK dağılımı kullanılır; diğerlerinde saatlik
  arz "bilinmiyor" olarak işaretlenir ve rapora böyle girer.

  Bu eşik keyfidir ve rapora böyle yazılır: %25, sefer başına yolcu
  hesabında dörtte birlik hatayı kabul etmek demektir.

NEDEN SERVİS TAKVİMİNE GÖRE FİLTRELİYORUZ
  GTFS'te bir hattın seferleri hafta içi / cumartesi / pazar olarak ayrı
  service_id'lerde durur. Hepsini toplamak günlük sefer sayısını 2-3 katına
  çıkarır. Her gün tipi için yalnızca o gün çalışan servisler sayılır.

FREKANS TABANLI SEFERLER
  frequencies.txt'teki kayıtlar tek bir şablon trip'i tekrar eden seferlere
  açar: (bitiş - başlangıç) / headway. Bu seferler saatlere dağıtılır.
"""
import sys, json, pathlib

import pandas as pd

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"

GECERLILIK = 20230501          # dönem ortası; servis geçerliliği bu güne göre
TOLERANS = 0.25                # resmî sayıdan izin verilen sapma
GUN_SUTUN = {"hafta ici": "monday", "cumartesi": "saturday", "pazar": "sunday"}

# GTFS hat adı -> talep verisindeki hat kodu
#
# ŞUBE HATLARI BELİRSİZ, İKİ OKUMA DA DENENDİ
#   GTFS'te M1A/M1B, M2/M2A, M3/M3A ayrı kayıtlar; resmî tabloda yalnızca
#   M1, M2, M3 var. Resmî tablonun şubeleri nasıl saydığı belgelenmemiş.
#   Ölçüm: M1 ancak A+B toplanınca tutuyor (677 / 658 = 1,03); M2 ve M3 ise
#   şubesiz tutuyor (585/620 = 0,94 ve 282/257 = 1,10), şube eklenince
#   1,35 ve 2,64'e çıkıyor. Yani resmî tablo M1'in şubelerini topluyor,
#   M2A ve M3A'yı ise ya ayrı sayıyor ya hiç saymıyor.
#
#   Bu seçim kısmen döngüseldir: tutan varyantı seçmiş oluyoruz. Bu yüzden
#   iki varyantın oranı da arz.json içinde "sube_varyanti" altında saklanır
#   ve rapora böyle girer.
BIRLESTIR = {"M1A": "M1", "M1B": "M1",
             "MARMARAY1": "MARMARAY", "MARMARAY2": "MARMARAY"}

# Şube eklenince ne olduğunu da raporlamak için
SUBE_ALTERNATIFI = {"M2": ["M2", "M2A"], "M3": ["M3", "M3A"]}


def oku(gtfs: pathlib.Path):
    k = dict(dtype=str, encoding="utf-8", encoding_errors="replace")
    r = pd.read_csv(gtfs / "routes.csv", **k)
    t = pd.read_csv(gtfs / "trips.csv", **k)
    c = pd.read_csv(gtfs / "calendar.csv", **k)
    f = pd.read_csv(gtfs / "frequencies.csv", **k)
    st = pd.read_csv(gtfs / "stop_times.csv", **k)
    return r, t, c, f, st


def saat(hhmmss: str):
    """GTFS saati 24'ü aşabilir (gece seferi); 24 modunda döndürülür."""
    try:
        return int(str(hhmmss).split(":")[0]) % 24
    except (ValueError, AttributeError):
        return None


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("kullanim: python -P kod/05_arz.py <veri_klasoru>")
    veri = pathlib.Path(sys.argv[1]).resolve()
    r, t, c, f, st = oku(veri / "gtfs")

    r["ad"] = r.route_short_name.fillna("").str.strip().str.upper()
    r["hat"] = r.ad.replace(BIRLESTIR)

    c[["start_date", "end_date"]] = c[["start_date", "end_date"]].astype(int)
    c = c[(c.start_date <= GECERLILIK) & (c.end_date >= GECERLILIK)]

    # her trip'in ilk kalkis saati
    st["sira"] = pd.to_numeric(st.stop_sequence, errors="coerce")
    ilk = (st.sort_values("sira").groupby("trip_id", as_index=False).first()
             [["trip_id", "departure_time"]])
    ilk["saat"] = ilk.departure_time.map(saat)

    tr = (t.merge(r[["route_id", "hat"]], on="route_id")
            .merge(c[["service_id"] + list(GUN_SUTUN.values())], on="service_id")
            .merge(ilk[["trip_id", "saat"]], on="trip_id", how="left"))

    # frekans tabanli seferleri ac
    f["bas"] = f.start_time.map(saat)
    f["bit"] = f.end_time.map(saat)
    f["headway_secs"] = pd.to_numeric(f.headway_secs, errors="coerce")
    satirlar = []
    for _, s in f.iterrows():
        if not s.headway_secs or pd.isna(s.bas) or pd.isna(s.bit):
            continue
        sure = ((s.bit - s.bas) % 24) * 3600 or 3600
        adet = max(int(sure // s.headway_secs), 1)
        for i in range(adet):
            satirlar.append((s.trip_id, int((s.bas + (i * s.headway_secs) // 3600) % 24)))
    frek = pd.DataFrame(satirlar, columns=["trip_id", "saat_f"])

    frekansli = set(frek.trip_id)
    sabit = tr[~tr.trip_id.isin(frekansli)].copy()
    acilan = (tr[tr.trip_id.isin(frekansli)].drop(columns=["saat"])
                .merge(frek, on="trip_id").rename(columns={"saat_f": "saat"}))
    tum = pd.concat([sabit, acilan], ignore_index=True)
    tum = tum[tum.saat.notna()]
    tum["saat"] = tum.saat.astype(int)

    # hat x gun tipi x saat -> sefer
    parcalar = []
    for gun, sut in GUN_SUTUN.items():
        g = tum[tum[sut] == "1"]
        a = g.groupby(["hat", "saat"]).size().rename("sefer").reset_index()
        a["gun_tipi"] = gun
        parcalar.append(a)
    arz = pd.concat(parcalar, ignore_index=True)

    # resmi kaynakla capraz dogrulama (yalnizca hafta ici)
    resmi_t = pd.read_excel(veri / "rayli_sefer.xlsx")
    resmi_t = resmi_t[(resmi_t["Periyot"] == "Günlük") & (resmi_t["Yıl"] == 2023)].iloc[0]
    gunluk_gtfs = (arz[arz.gun_tipi == "hafta ici"].groupby("hat")["sefer"].sum())

    dogrulama, kullanilabilir = [], []
    for hat in [x for x in resmi_t.index if x not in ("Yıl", "Periyot")]:
        if pd.isna(resmi_t[hat]):
            continue
        g = int(gunluk_gtfs.get(hat, 0))
        resmi = float(resmi_t[hat])
        oran = g / resmi if resmi else None
        if oran is not None and abs(oran - 1) <= TOLERANS:
            durum = "dogrulandi"; kullanilabilir.append(hat)
        elif g <= 5:
            durum = "gtfs_bos"
        else:
            durum = "sapma"
        kayit = {"hat": hat, "resmi_gunluk": round(resmi, 1),
                 "gtfs_hafta_ici": g,
                 "oran": round(oran, 3) if oran is not None else None,
                 "durum": durum}
        if hat in SUBE_ALTERNATIFI:
            alt = int(sum(gunluk_gtfs.get(a, 0) for a in SUBE_ALTERNATIFI[hat]))
            kayit["sube_varyanti"] = {
                "hatlar": SUBE_ALTERNATIFI[hat], "gtfs_hafta_ici": alt,
                "oran": round(alt / resmi, 3) if resmi else None}
        dogrulama.append(kayit)

    arz["saatlik_guvenilir"] = arz.hat.isin(kullanilabilir)

    CIKTI.mkdir(exist_ok=True)
    arz.to_pickle(CIKTI / "arz.pkl")

    p = pd.read_pickle(CIKTI / "panel.pkl")
    tal = p.groupby("hat")["yolcu"].sum()
    pay = tal[[h for h in kullanilabilir if h in tal.index]].sum() / tal.sum()
    resmi_hatlar = [d["hat"] for d in dogrulama]
    pay_resmi = tal[[h for h in resmi_hatlar if h in tal.index]].sum() / tal.sum()

    ozet = {
        "gtfs_gecerlilik_gunu": GECERLILIK, "tolerans": TOLERANS,
        "dogrulama": dogrulama,
        "saatlik_kullanilabilir_hat": kullanilabilir,
        "saatlik_kullanilabilir_yolcu_payi": round(float(pay), 4),
        "resmi_gunluk_kapsanan_hat": resmi_hatlar,
        "resmi_gunluk_kapsanan_yolcu_payi": round(float(pay_resmi), 4),
        "not": "Metrobüs ve otobüs hatları bu GTFS'te yok; İETT GTFS'i "
               "Mart 2026 tarihli olduğu için dönemle eşleşmiyor ve "
               "nicel arz hesabına katılmadı.",
    }
    (CIKTI / "arz.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2),
                                    encoding="utf-8")

    print(f"{'hat':9s} {'resmi':>7} {'gtfs':>7} {'oran':>6}  durum")
    for d in dogrulama:
        print(f"{d['hat']:9s} {d['resmi_gunluk']:7.0f} {d['gtfs_hafta_ici']:7d} "
              f"{(d['oran'] if d['oran'] is not None else 0):6.2f}  {d['durum']}")
    print(f"\nsaatlik arzi guvenilir hat : {kullanilabilir}")
    print(f"  -> yolcu payi            : %{pay*100:.1f}")
    print(f"resmi gunluk arzi olan hat : {len(resmi_hatlar)} -> yolcu payi %{pay_resmi*100:.1f}")


if __name__ == "__main__":
    main()
