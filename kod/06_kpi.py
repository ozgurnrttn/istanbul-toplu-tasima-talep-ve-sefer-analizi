# -*- coding: utf-8 -*-
"""Sefer başına yolcu: arz ile talebin buluştuğu tek metrik.

Kullanım:  python -P kod/06_kpi.py
Çıktı:     cikti/kpi.json, cikti/sefer_basina.pkl

TANIM
  sefer başına yolcu = (o hat, o gün tipi, o saatteki ortalama biniş)
                       / (aynı hat, gün tipi, saatteki planlanan sefer)

  Pay biniş sayısıdır, araç içindeki yolcu değil: bir yolcu bindiği yerde
  sayılır, indiği yerde sayılmaz, yol boyunca doluluk bilinmez. Dolayısıyla
  bu metrik bir DOLULUK ÖLÇÜSÜ DEĞİL, sefer başına düşen talep göstergesidir.
  Hatların araç kapasiteleri (vagon sayısı, tren boyu) açık veride yok;
  bu yüzden hatlar arası karşılaştırma değil, AYNI HAT İÇİNDE saatler arası
  karşılaştırma yapılır. Rapordaki her karşılaştırma bu kurala uyar.

  Payda iki yönün toplamıdır (GTFS her iki yönü de sefer sayar), pay da
  iki yönün binişidir; oran bu yüzden tutarlıdır.

KAPSAM
  Yalnızca 05_arz.py'nin resmî sefer sayılarıyla doğruladığı hatlar.
"""
import json, pathlib

import pandas as pd

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"


def main() -> None:
    panel = pd.read_pickle(CIKTI / "panel.pkl")
    arz = pd.read_pickle(CIKTI / "arz.pkl")
    takvim = pd.read_pickle(CIKTI / "takvim.pkl")
    bilgi = json.loads((CIKTI / "arz.json").read_text(encoding="utf-8"))
    hatlar = bilgi["saatlik_kullanilabilir_hat"]

    # gün tipi: olağan günler (resmî tatil ve seçim günleri dışarıda)
    t = takvim.copy()
    t["gun_tipi"] = t.apply(
        lambda s: "cumartesi" if s.hafta_gunu == 5
        else ("pazar" if s.hafta_gunu == 6 else "hafta ici"), axis=1)
    olagan = t[(~t.resmi_tatil) & (~t.secim) & (~t.yarim_gun)]

    d = panel[panel.hat.isin(hatlar)].merge(
        olagan[["tarih", "gun_tipi"]], on="tarih", how="inner")

    # gün tipi x saat basina ORTALAMA gunluk talep
    gun_sayisi = olagan.groupby("gun_tipi")["tarih"].nunique()
    talep = (d.groupby(["hat", "gun_tipi", "saat"])["yolcu"].sum().reset_index())
    talep["gun"] = talep.gun_tipi.map(gun_sayisi)
    talep["ort_yolcu"] = talep.yolcu / talep.gun

    k = talep.merge(arz[arz.saatlik_guvenilir][["hat", "gun_tipi", "saat", "sefer"]],
                    on=["hat", "gun_tipi", "saat"], how="left")
    k["sefer"] = k.sefer.fillna(0)
    k["sefer_basina"] = (k.ort_yolcu / k.sefer).where(k.sefer > 0)

    k.to_pickle(CIKTI / "sefer_basina.pkl")

    hi = k[(k.gun_tipi == "hafta ici") & k.sefer_basina.notna()]

    # her hat icin sabah (7-9) ve aksam (17-19) zirvesi
    satirlar = []
    for hat, g in hi.groupby("hat"):
        sb = g[g.saat.between(7, 9)]
        ak = g[g.saat.between(17, 19)]
        if sb.empty or ak.empty:
            continue
        en = g.loc[g.sefer_basina.idxmax()]
        satirlar.append({
            "hat": hat,
            "sabah_sefer_basina": round(float(sb.sefer_basina.mean()), 1),
            "aksam_sefer_basina": round(float(ak.sefer_basina.mean()), 1),
            "aksam_sabah_farki_yuzde": round(
                float(ak.sefer_basina.mean() / sb.sefer_basina.mean() - 1) * 100, 1),
            "sabah_sefer": int(sb.sefer.sum()),
            "aksam_sefer": int(ak.sefer.sum()),
            "en_yogun_saat": int(en.saat),
            "en_yogun_sefer_basina": round(float(en.sefer_basina), 1),
            "gun_ortalamasi_sefer_basina": round(float(g.sefer_basina.mean()), 1),
        })
    karsilastirma = sorted(satirlar, key=lambda s: -s["aksam_sabah_farki_yuzde"])

    ozet = {
        "kapsanan_hat": hatlar,
        "olagan_gun": {k2: int(v) for k2, v in gun_sayisi.items()},
        "hat_karsilastirmasi": karsilastirma,
        "aksami_agir_hat": sum(1 for s in karsilastirma
                               if s["aksam_sabah_farki_yuzde"] > 0),
        "tanim_notu": "Pay biniş sayısıdır; araç içi doluluk değildir. "
                      "Araç kapasitesi açık veride olmadığı için hatlar arası "
                      "değil, hat içi saat karşılaştırması yapılır.",
    }
    (CIKTI / "kpi.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2),
                                    encoding="utf-8")

    print(f"{'hat':6s} {'sabah':>8} {'aksam':>8} {'fark':>8} "
          f"{'sab.sefer':>10} {'aks.sefer':>10}  en yogun")
    for s in karsilastirma:
        print(f"{s['hat']:6s} {s['sabah_sefer_basina']:8.0f} {s['aksam_sefer_basina']:8.0f} "
              f"%{s['aksam_sabah_farki_yuzde']:+6.1f} {s['sabah_sefer']:10d} "
              f"{s['aksam_sefer']:10d}  {s['en_yogun_saat']:02d}:00 "
              f"({s['en_yogun_sefer_basina']:.0f})")
    print(f"\nakşam yükü sabahtan ağır olan hat: "
          f"{ozet['aksami_agir_hat']} / {len(karsilastirma)}")


if __name__ == "__main__":
    main()
