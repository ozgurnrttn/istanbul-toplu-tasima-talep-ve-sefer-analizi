# -*- coding: utf-8 -*-
"""Saatlik hava durumu katmanı (Open-Meteo geçmiş veri arşivi).

Kullanım:  python -P kod/03_hava.py veri
Çıktı:     veri/hava_openmeteo_<nokta>.json   ham yanıtlar (yeniden indirilmez)
           cikti/hava.pkl                     saat bazlı birleşik tablo
           cikti/hava_ozet.json               kapsam, eksik saat, nokta farkı

Kaynak : Open-Meteo Historical Weather API (ERA5 yeniden analizi), CC BY 4.0.
         https://open-meteo.com/en/docs/historical-weather-api

NEDEN ÜÇ NOKTA
  İstanbul tek bir hava istasyonuyla temsil edilemez: kuzey ormanlık kesimle
  sahil arasında sıcaklık ve yağış belirgin biçimde ayrışır. Üç noktanın
  ortalaması alınır; yağışta ise ortalama DEĞİL en yüksek değer kullanılır,
  çünkü yolculuk kararını şehrin herhangi bir yerindeki yağmur etkiler.
  Noktalar arası fark `hava_ozet.json` içinde raporlanır.
"""
import sys, json, pathlib, urllib.request, urllib.parse

import pandas as pd

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"

BASLANGIC, BITIS = "2023-03-01", "2023-05-31"

NOKTALAR = {
    "avrupa_merkez": (41.04, 28.98),   # Şişli / Beyoğlu hattı
    "avrupa_bati":   (41.00, 28.80),   # Bakırköy / Küçükçekmece
    "anadolu":       (40.99, 29.09),   # Kadıköy / Üsküdar
}

ALANLAR = ["temperature_2m", "precipitation", "rain", "snowfall",
           "wind_speed_10m", "relative_humidity_2m", "weather_code"]


def indir(ad: str, enlem: float, boylam: float, veri: pathlib.Path) -> dict:
    hedef = veri / f"hava_openmeteo_{ad}.json"
    if hedef.exists():
        print(f"[hava] {ad}: yerelde var, atlandi")
        return json.loads(hedef.read_text(encoding="utf-8"))

    sorgu = urllib.parse.urlencode({
        "latitude": enlem, "longitude": boylam,
        "start_date": BASLANGIC, "end_date": BITIS,
        "hourly": ",".join(ALANLAR),
        "timezone": "Europe/Istanbul",
    })
    url = "https://archive-api.open-meteo.com/v1/archive?" + sorgu
    print(f"[hava] {ad}: indiriliyor")
    with urllib.request.urlopen(url, timeout=120) as y:
        ham = y.read().decode("utf-8")
    hedef.write_text(ham, encoding="utf-8")
    return json.loads(ham)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("kullanim: python -P kod/03_hava.py <veri_klasoru>")
    veri = pathlib.Path(sys.argv[1]).resolve()
    veri.mkdir(exist_ok=True)

    tablolar = {}
    for ad, (enlem, boylam) in NOKTALAR.items():
        d = indir(ad, enlem, boylam, veri)
        t = pd.DataFrame(d["hourly"])
        t["zaman"] = pd.to_datetime(t.pop("time"))
        tablolar[ad] = t.set_index("zaman")

    birlesik = pd.concat(tablolar, axis=1)

    hava = pd.DataFrame(index=tablolar["avrupa_merkez"].index)
    hava["sicaklik"] = birlesik.xs("temperature_2m", axis=1, level=1).mean(axis=1)
    hava["nem"] = birlesik.xs("relative_humidity_2m", axis=1, level=1).mean(axis=1)
    hava["ruzgar"] = birlesik.xs("wind_speed_10m", axis=1, level=1).mean(axis=1)
    # yagis ve kar: ortalama degil en yuksek nokta
    hava["yagis"] = birlesik.xs("precipitation", axis=1, level=1).max(axis=1)
    hava["yagmur"] = birlesik.xs("rain", axis=1, level=1).max(axis=1)
    hava["kar"] = birlesik.xs("snowfall", axis=1, level=1).max(axis=1)

    hava["yagisli"] = hava["yagis"] > 0.1          # mm/saat
    hava["kuvvetli_yagis"] = hava["yagis"] >= 2.5  # mm/saat
    hava["tarih"] = hava.index.normalize()
    hava["saat"] = hava.index.hour

    CIKTI.mkdir(exist_ok=True)
    hava.to_pickle(CIKTI / "hava.pkl")

    sic = birlesik.xs("temperature_2m", axis=1, level=1)
    ozet = {
        "kaynak": "Open-Meteo Historical Weather API (ERA5), CC BY 4.0",
        "noktalar": {k: list(v) for k, v in NOKTALAR.items()},
        "baslangic": BASLANGIC, "bitis": BITIS,
        "saat_sayisi": int(len(hava)),
        "beklenen_saat": int((pd.Timestamp(BITIS) - pd.Timestamp(BASLANGIC)).days + 1) * 24,
        "eksik_deger": {k: int(hava[k].isna().sum())
                        for k in ("sicaklik", "yagis", "ruzgar", "nem")},
        "sicaklik_min": round(float(hava["sicaklik"].min()), 1),
        "sicaklik_max": round(float(hava["sicaklik"].max()), 1),
        "sicaklik_ort": round(float(hava["sicaklik"].mean()), 1),
        "noktalar_arasi_sicaklik_farki_ort": round(float((sic.max(axis=1) - sic.min(axis=1)).mean()), 2),
        "noktalar_arasi_sicaklik_farki_max": round(float((sic.max(axis=1) - sic.min(axis=1)).max()), 2),
        "yagisli_saat": int(hava["yagisli"].sum()),
        "yagisli_saat_pay": round(float(hava["yagisli"].mean()), 4),
        "kuvvetli_yagisli_saat": int(hava["kuvvetli_yagis"].sum()),
        "karli_saat": int((hava["kar"] > 0).sum()),
        "toplam_yagis_mm": round(float(hava["yagis"].sum()), 1),
    }
    (CIKTI / "hava_ozet.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nsaat        : {ozet['saat_sayisi']} / {ozet['beklenen_saat']} beklenen")
    print(f"sicaklik    : {ozet['sicaklik_min']} .. {ozet['sicaklik_max']} C "
          f"(ort {ozet['sicaklik_ort']})")
    print(f"nokta farki : ort {ozet['noktalar_arasi_sicaklik_farki_ort']} C, "
          f"max {ozet['noktalar_arasi_sicaklik_farki_max']} C")
    print(f"yagisli saat: {ozet['yagisli_saat']} (%{ozet['yagisli_saat_pay']*100:.1f}), "
          f"kuvvetli {ozet['kuvvetli_yagisli_saat']}, karli {ozet['karli_saat']}")
    print(f"eksik deger : {ozet['eksik_deger']}")


if __name__ == "__main__":
    main()
