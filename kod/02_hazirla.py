# -*- coding: utf-8 -*-
"""Ham aylık CSV'leri analiz panellerine indirger.

Kullanım:  python -P kod/02_hazirla.py veri
Çıktı:     cikti/panel.pkl        gün × saat × mod × hat  (ana panel)
           cikti/ilce.pkl         gün × saat × ilçe
           cikti/hazirlik.json    verilen her kararın gerekçesi ve etkisi

Ham satır hiçbir çıktıya taşınmaz; her çıktı toplulaştırılmıştır.

HAZIRLIK KARARLARI
  1  Durak alanı (station_poi_desc_cd) tamamen düşürüldü: Mart 2023'te
     satırların %61'i boş. Durak düzeyi temsil edilemez, analiz hat düzeyinde.
  2  Boş product_kind "BILINMIYOR" olarak etiketlendi, satır atılmadı
     (yolcu sayısı geçerli; yalnızca bilet tipi bilinmiyor).
  3  Sayım dışı bilet tipleri (DENETIM, GIRIS_CIKIS, KULLANILMAYAN_GRUBU)
     ayrı sayılır ve yolcu toplamından DÜŞÜLÜR: bunlar yolculuk değil.
  4  Boş town yalnızca ilçe panelinden düşülür; ana panel ilçe kullanmaz.
  5  Aktarma (transfer_type=Aktarma) ayrı sütun olarak taşınır, atılmaz:
     aktarma bir yolculuğun ikinci bacağıdır, araçtaki yükün parçasıdır.
  6  number_of_passenger esas alınır; number_of_passage ayrıca taşınır
     (ikisinin oranı kart başına geçiş sayısını verir).
"""
import sys, json, pathlib

import pandas as pd

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"
PARCA = 2_000_000

SAYIM_DISI = {"DENETIM", "GIRIS_CIKIS", "KULLANILMAYAN_GRUBU"}
UCRETSIZ = {"UCRETSIZ", "PERSONEL"}
TAM = {"TAM"}


def hazirla(dosyalar):
    panel_parcalar, ilce_parcalar = [], []
    kayit = {
        "dosya": [], "okunan_satir": 0,
        "sayim_disi_satir": 0, "sayim_disi_yolcu": 0,
        "bos_bilet_satir": 0, "bos_ilce_satir": 0,
        "durak_bos_satir": 0,
    }

    for yol in dosyalar:
        kayit["dosya"].append(yol.name)
        print(f"[hazirla] {yol.name} ...", flush=True)

        for p in pd.read_csv(yol, chunksize=PARCA, dtype=str,
                             keep_default_na=False, na_values=[""]):
            kayit["okunan_satir"] += len(p)
            kayit["durak_bos_satir"] += int(p["station_poi_desc_cd"].isna().sum())

            p["product_kind"] = p["product_kind"].fillna("BILINMIYOR")
            kayit["bos_bilet_satir"] += int((p["product_kind"] == "BILINMIYOR").sum())

            yolcu = pd.to_numeric(p["number_of_passenger"], errors="coerce").fillna(0)
            gecis = pd.to_numeric(p["number_of_passage"], errors="coerce").fillna(0)

            disi = p["product_kind"].isin(SAYIM_DISI)
            kayit["sayim_disi_satir"] += int(disi.sum())
            kayit["sayim_disi_yolcu"] += int(yolcu[disi].sum())
            p, yolcu, gecis = p[~disi], yolcu[~disi], gecis[~disi]

            p = p.assign(
                yolcu=yolcu, gecis=gecis,
                aktarma_yolcu=yolcu.where(p["transfer_type"] == "Aktarma", 0),
                ucretsiz_yolcu=yolcu.where(p["product_kind"].isin(UCRETSIZ), 0),
                tam_yolcu=yolcu.where(p["product_kind"].isin(TAM), 0),
            )

            panel_parcalar.append(
                p.groupby(["transition_date", "transition_hour", "road_type", "line_name"],
                          observed=True)[["yolcu", "gecis", "aktarma_yolcu",
                                          "ucretsiz_yolcu", "tam_yolcu"]].sum())

            ilce = p.dropna(subset=["town"])
            kayit["bos_ilce_satir"] += len(p) - len(ilce)
            ilce_parcalar.append(
                ilce.groupby(["transition_date", "transition_hour", "town"],
                             observed=True)[["yolcu"]].sum())

    panel = (pd.concat(panel_parcalar).groupby(level=[0, 1, 2, 3]).sum().reset_index())
    ilce = (pd.concat(ilce_parcalar).groupby(level=[0, 1, 2]).sum().reset_index())

    for d in (panel, ilce):
        d["tarih"] = pd.to_datetime(d.pop("transition_date"))
        d["saat"] = d.pop("transition_hour").astype(int)
    panel = panel.rename(columns={"road_type": "mod", "line_name": "hat"})
    ilce = ilce.rename(columns={"town": "ilce"})

    return panel, ilce, kayit


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("kullanim: python -P kod/02_hazirla.py <veri_klasoru>")
    veri = pathlib.Path(sys.argv[1]).resolve()
    dosyalar = sorted(veri.glob("hourly_transportation_*.csv"))
    if not dosyalar:
        sys.exit(f"{veri} altinda aylik CSV bulunamadi")

    panel, ilce, kayit = hazirla(dosyalar)

    CIKTI.mkdir(exist_ok=True)
    panel.to_pickle(CIKTI / "panel.pkl")
    ilce.to_pickle(CIKTI / "ilce.pkl")

    kayit.update({
        "panel_satir": len(panel),
        "ilce_satir": len(ilce),
        "tarih_min": str(panel["tarih"].min().date()),
        "tarih_max": str(panel["tarih"].max().date()),
        "gun": int(panel["tarih"].nunique()),
        "hat": int(panel["hat"].nunique()),
        "mod": sorted(panel["mod"].unique().tolist()),
        "yolcu_toplam": int(panel["yolcu"].sum()),
        "aktarma_pay": round(float(panel["aktarma_yolcu"].sum() / panel["yolcu"].sum()), 4),
        "ucretsiz_pay": round(float(panel["ucretsiz_yolcu"].sum() / panel["yolcu"].sum()), 4),
        "tam_pay": round(float(panel["tam_yolcu"].sum() / panel["yolcu"].sum()), 4),
    })
    (CIKTI / "hazirlik.json").write_text(
        json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\npanel : {len(panel):,} satir  ({kayit['gun']} gun x {kayit['hat']} hat)")
    print(f"ilce  : {len(ilce):,} satir")
    print(f"tarih : {kayit['tarih_min']} .. {kayit['tarih_max']}")
    print(f"yolcu : {kayit['yolcu_toplam']:,}")
    print(f"pay   : aktarma {kayit['aktarma_pay']:.1%} | "
          f"ucretsiz {kayit['ucretsiz_pay']:.1%} | tam {kayit['tam_pay']:.1%}")
    print(f"sayim disi dusulen: {kayit['sayim_disi_satir']:,} satir, "
          f"{kayit['sayim_disi_yolcu']:,} yolcu")


if __name__ == "__main__":
    main()
