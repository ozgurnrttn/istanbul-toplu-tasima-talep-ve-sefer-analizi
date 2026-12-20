# -*- coding: utf-8 -*-
"""Ham aylık CSV'lerin yapı ve kalite incelemesi.

Kullanım:  python -P kod/01_incele.py veri
Çıktı:     cikti/inceleme.json  (+ ekrana özet)

Hiçbir ham satır çıktıya yazılmaz; yalnızca toplulaştırılmış sayımlar.
"""
import sys, json, pathlib, collections

import pandas as pd

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"

SUTUN = ["transition_date", "transition_hour", "transport_type_id", "road_type",
         "line", "transfer_type", "number_of_passage", "number_of_passenger",
         "product_kind", "transaction_type_desc", "town", "line_name",
         "station_poi_desc_cd"]

PARCA = 2_000_000


def incele(yol: pathlib.Path) -> dict:
    s = {
        "dosya": yol.name,
        "bayt": yol.stat().st_size,
        "satir": 0,
        "sutunlar": None,
        "tarih_min": None, "tarih_max": None,
        "gun_sayisi": 0,
        "saat_dagilimi": collections.Counter(),
        "road_type": collections.Counter(),
        "transfer_type": collections.Counter(),
        "product_kind": collections.Counter(),
        "bos": collections.Counter(),
        "yolcu_toplam": 0, "gecis_toplam": 0,
        "gecis_kucuk_yolcu": 0,          # number_of_passage < number_of_passenger olan satırlar
        "negatif_veya_sifir": 0,
    }
    gunler, hatlar, ilceler, duraklar = set(), set(), set(), set()
    hat_yolcu = collections.Counter()

    okuyucu = pd.read_csv(yol, chunksize=PARCA, dtype=str,
                          keep_default_na=False, na_values=[""])
    for p in okuyucu:
        if s["sutunlar"] is None:
            s["sutunlar"] = list(p.columns)
        s["satir"] += len(p)

        for k in ("road_type", "transfer_type", "product_kind"):
            s[k].update(p[k].fillna("(bos)").value_counts().to_dict())
        s["saat_dagilimi"].update(p["transition_hour"].fillna("(bos)").value_counts().to_dict())

        for k in SUTUN:
            if k in p.columns:
                s["bos"][k] += int(p[k].isna().sum())

        gunler.update(p["transition_date"].dropna().unique().tolist())
        hatlar.update(p["line_name"].dropna().unique().tolist())
        ilceler.update(p["town"].dropna().unique().tolist())
        duraklar.update(p["station_poi_desc_cd"].dropna().unique().tolist())

        yol_ = pd.to_numeric(p["number_of_passenger"], errors="coerce")
        gec_ = pd.to_numeric(p["number_of_passage"], errors="coerce")
        s["yolcu_toplam"] += int(yol_.sum())
        s["gecis_toplam"] += int(gec_.sum())
        s["gecis_kucuk_yolcu"] += int((gec_ < yol_).sum())
        s["negatif_veya_sifir"] += int(((yol_ <= 0) | (gec_ <= 0)).sum())

        hat_yolcu.update(p.groupby("line_name")["number_of_passenger"]
                          .apply(lambda x: pd.to_numeric(x, errors="coerce").sum())
                          .to_dict())

    s["gun_sayisi"] = len(gunler)
    s["tarih_min"] = min(gunler) if gunler else None
    s["tarih_max"] = max(gunler) if gunler else None
    s["tekil_hat"] = len(hatlar)
    s["tekil_ilce"] = len(ilceler)
    s["tekil_durak"] = len(duraklar)
    s["en_yogun_10_hat"] = [[h, int(v)] for h, v in hat_yolcu.most_common(10)]
    for k in ("saat_dagilimi", "road_type", "transfer_type", "product_kind", "bos"):
        s[k] = dict(s[k])
    return s


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("kullanim: python -P kod/01_incele.py <veri_klasoru>")
    veri = pathlib.Path(sys.argv[1]).resolve()
    dosyalar = sorted(veri.glob("hourly_transportation_*.csv"))
    if not dosyalar:
        sys.exit(f"{veri} altinda aylik CSV bulunamadi")

    sonuc = {"klasor": veri.name, "dosya_sayisi": len(dosyalar), "aylar": []}
    for d in dosyalar:
        print(f"[incele] {d.name} ...", flush=True)
        sonuc["aylar"].append(incele(d))

    CIKTI.mkdir(exist_ok=True)
    (CIKTI / "inceleme.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")

    for a in sonuc["aylar"]:
        print(f"\n== {a['dosya']}  ({a['bayt']/1e9:.2f} GB)")
        print(f"   satir       : {a['satir']:,}")
        print(f"   tarih       : {a['tarih_min']} .. {a['tarih_max']}  ({a['gun_sayisi']} gun)")
        print(f"   yolcu/gecis : {a['yolcu_toplam']:,} / {a['gecis_toplam']:,}")
        print(f"   tekil       : {a['tekil_hat']} hat, {a['tekil_ilce']} ilce, {a['tekil_durak']} durak")
        print(f"   road_type   : {a['road_type']}")
        print(f"   transfer    : {a['transfer_type']}")
        print(f"   bilet       : {a['product_kind']}")
        print(f"   bos alan    : { {k: v for k, v in a['bos'].items() if v} }")
        print(f"   gecis<yolcu : {a['gecis_kucuk_yolcu']:,}   <=0 : {a['negatif_veya_sifir']:,}")
        print(f"   en yogun 10 : {a['en_yogun_10_hat']}")


if __name__ == "__main__":
    main()
