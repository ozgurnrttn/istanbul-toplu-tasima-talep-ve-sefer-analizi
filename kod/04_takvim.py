# -*- coding: utf-8 -*-
"""Takvim ve etkinlik katmanı: 1 Mart – 31 Mayıs 2023.

Kullanım:  python -P kod/04_takvim.py
Çıktı:     cikti/takvim.pkl, cikti/takvim_ozet.json

KAYNAKLAR VE DOĞRULAMA
  Resmî tatiller ve bayram tarihleri 2023 resmî tatil takviminden,
  okul ara tatili MEB 2022-2023 eğitim öğretim takviminden alındı;
  ikisi de kaynaktan doğrulandı (bkz. VERI.md).

  Ramazan Bayramı 2023: arife 20 Nisan (yarım gün), bayram 21-22-23 Nisan.
  23 Nisan aynı anda Ulusal Egemenlik ve Çocuk Bayramı ve pazar gününe denk.
  MEB ikinci ara tatil: 17-20 Nisan; bayramla birleşerek 17-23 Nisan'lık
  kesintisiz okul kapalılığı oluşturdu, okullar 24 Nisan pazartesi açıldı.

BELİRSİZ BIRAKILAN
  Okulların kapanış günü konusunda kaynaklar ayrışıyor: bir kısmı 14 Nisan
  cuma, bir kısmı 17 Nisan pazartesi diyor. Resmî ara tatil 17 Nisan'da
  başladığı için 17 Nisan alındı; 14 Nisan ihtimali raporda belirtilir.

  Tekil etkinlikler (konser, maç, miting) kapsam dışı: İstanbul geneli için
  güvenilir, tarih bazlı açık bir etkinlik kaynağı bulunamadı. Bu, modelin
  açıklayamayacağı bir artık bırakır ve raporda böyle yazılır.

  2023 deprem etkisi pencere dışında: İstanbul'da okullar 20 Şubat 2023'te
  açıldı, yani 1 Mart'ta olağan döneme dönülmüştü.
"""
import json, pathlib, datetime as dt

import pandas as pd

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"

BASLANGIC, BITIS = "2023-03-01", "2023-05-31"

TAM_GUN_TATIL = {
    "2023-04-21": "Ramazan Bayramı 1. gün",
    "2023-04-22": "Ramazan Bayramı 2. gün",
    "2023-04-23": "Ramazan Bayramı 3. gün + Ulusal Egemenlik ve Çocuk Bayramı",
    "2023-05-01": "Emek ve Dayanışma Günü",
    "2023-05-19": "Atatürk'ü Anma, Gençlik ve Spor Bayramı",
}
YARIM_GUN = {"2023-04-20": "Ramazan Bayramı arifesi (öğleden sonra tatil)"}
SECIM = {"2023-05-14": "Genel seçim 1. tur", "2023-05-28": "Cumhurbaşkanlığı 2. tur"}
RAMAZAN = ("2023-03-23", "2023-04-20")
OKUL_KAPALI = ("2023-04-17", "2023-04-23")   # ara tatil + bayram, birleşik


def main() -> None:
    g = pd.date_range(BASLANGIC, BITIS, freq="D")
    t = pd.DataFrame({"tarih": g})
    t["hafta_gunu"] = t["tarih"].dt.dayofweek
    t["hafta_sonu"] = t["hafta_gunu"] >= 5
    t["gun_tipi"] = t["hafta_sonu"].map({True: "hafta sonu", False: "hafta ici"})

    iso = t["tarih"].dt.strftime("%Y-%m-%d")
    t["resmi_tatil"] = iso.isin(TAM_GUN_TATIL)
    t["yarim_gun"] = iso.isin(YARIM_GUN)
    t["secim"] = iso.isin(SECIM)
    t["ramazan"] = t["tarih"].between(*map(pd.Timestamp, RAMAZAN))
    t["okul_kapali"] = (t["hafta_sonu"]
                        | t["tarih"].between(*map(pd.Timestamp, OKUL_KAPALI))
                        | t["resmi_tatil"])
    t["aciklama"] = iso.map({**TAM_GUN_TATIL, **YARIM_GUN, **SECIM}).fillna("")

    # "calisma gunu": hafta ici VE resmi tatil degil
    t["calisma_gunu"] = (~t["hafta_sonu"]) & (~t["resmi_tatil"])

    CIKTI.mkdir(exist_ok=True)
    t.to_pickle(CIKTI / "takvim.pkl")

    ozet = {
        "baslangic": BASLANGIC, "bitis": BITIS, "gun": int(len(t)),
        "calisma_gunu": int(t["calisma_gunu"].sum()),
        "hafta_sonu": int(t["hafta_sonu"].sum()),
        "resmi_tatil": int(t["resmi_tatil"].sum()),
        "yarim_gun": int(t["yarim_gun"].sum()),
        "secim_gunu": int(t["secim"].sum()),
        "ramazan_gunu": int(t["ramazan"].sum()),
        "okul_kapali_gun": int(t["okul_kapali"].sum()),
        "isaretli_gunler": {k: v for k, v in
                            {**TAM_GUN_TATIL, **YARIM_GUN, **SECIM}.items()},
        "kapsam_disi": "Tekil etkinlikler (konser, maç, miting) kapsanmıyor; "
                       "güvenilir açık kaynak bulunamadı.",
    }
    (CIKTI / "takvim_ozet.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"gun            : {ozet['gun']}")
    print(f"calisma gunu   : {ozet['calisma_gunu']}")
    print(f"hafta sonu     : {ozet['hafta_sonu']}")
    print(f"resmi tatil    : {ozet['resmi_tatil']} (+1 yarim gun)")
    print(f"ramazan gunu   : {ozet['ramazan_gunu']}")
    print(f"okul kapali    : {ozet['okul_kapali_gun']}")
    print(f"secim gunu     : {ozet['secim_gunu']}")


if __name__ == "__main__":
    main()
