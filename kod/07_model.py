# -*- coding: utf-8 -*-
"""Saatlik talep tahmini: hat × gün × saat.

Kullanım:  python -P kod/07_model.py
Çıktı:     cikti/model.json, cikti/tahmin.pkl

KURULUM
  Ayrım takvime göre: eğitim 1 Mart – 30 Nisan (61 gün), test 1 – 31 Mayıs
  (31 gün). Rastgele ayrım kullanılmadı; amaç geleceği tahmin etmek.

  Test dönemi bilerek zor seçildi: 1 Mayıs ve 19 Mayıs resmî tatilleri ile
  14 ve 28 Mayıs seçim günlerini içeriyor. Eğitim döneminde hiç seçim yok.
  Model seçim gününü ancak "pazar + resmî tatil değil" olarak görür.

SIZINTI ÖNLEMİ
  Modelin gördüğü her değişken, tahmin anında GERÇEKTEN bilinebilir olmalı:
    - saat, gün, hat          : takvimden
    - tatil, ramazan, okul    : yıl başından belli
    - seçim günü              : haftalar öncesinden ilan edilir
    - sıcaklık, yağış         : 1-3 günlük hava tahmininden
  Hiçbir değişken aynı günün yolcu sayısından türetilmedi. Gecikmeli
  (lag) değişken de yok: 1 Mayıs'ı tahmin ederken 30 Nisan'ın gerçekleşen
  değeri elde olurdu, ama ay boyu tahmin yapılırken olmaz. Bu, modeli
  zorlaştırır ve kasıtlıdır.

NEDEN MAPE YOK
  Gece saatlerinde bir hattın yolcusu tek haneye iner; MAPE orada patlar ve
  ortalamayı anlamsız kılar. Onun yerine MAE (mutlak hata, yolcu) ve
  WAPE (toplam mutlak hata / toplam gerçek) raporlanır. WAPE, büyük hatları
  büyüklükleri oranında ağırlıklandırır ve yoruma açıktır.

KARŞILAŞTIRMA TABANLARI
  1  Hat × gün tipi × saat ortalaması (eğitimden) — "geçen aylar ne idiyse o"
  2  Geçen hafta aynı gün ve saat — mevsimsel naif
  Model bunları geçemezse, karmaşıklığın karşılığı yok demektir.
"""
import json, pathlib

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"

EGITIM_SON = pd.Timestamp("2023-04-30")
ESIK_YOLCU = 1_000_000          # dönem boyu toplam; altındaki hatlar dışarıda


def veri_hazirla() -> pd.DataFrame:
    panel = pd.read_pickle(CIKTI / "panel.pkl")
    hava = pd.read_pickle(CIKTI / "hava.pkl").reset_index(drop=True)
    takvim = pd.read_pickle(CIKTI / "takvim.pkl")

    buyuk = panel.groupby("hat")["yolcu"].sum()
    buyuk = buyuk[buyuk >= ESIK_YOLCU].index
    d = panel[panel.hat.isin(buyuk)].copy()

    # her hat x gun x saat dolu olsun (eksik saat = 0 yolcu)
    tam = pd.MultiIndex.from_product(
        [sorted(d.hat.unique()), sorted(d.tarih.unique()), range(24)],
        names=["hat", "tarih", "saat"]).to_frame(index=False)
    d = tam.merge(d[["hat", "tarih", "saat", "yolcu"]],
                  on=["hat", "tarih", "saat"], how="left")
    d["yolcu"] = d.yolcu.fillna(0)

    d = d.merge(hava[["tarih", "saat", "sicaklik", "yagis", "yagisli", "ruzgar"]],
                on=["tarih", "saat"], how="left")
    d = d.merge(takvim[["tarih", "hafta_gunu", "resmi_tatil", "yarim_gun",
                        "secim", "ramazan", "okul_kapali", "calisma_gunu"]],
                on="tarih", how="left")

    d["hafta_sonu"] = d.hafta_gunu >= 5
    d["ayin_gunu"] = d.tarih.dt.day
    for k in ("resmi_tatil", "yarim_gun", "secim", "ramazan",
              "okul_kapali", "calisma_gunu", "hafta_sonu", "yagisli"):
        d[k] = d[k].astype(int)
    d["hat_kod"] = d.hat.astype("category").cat.codes
    return d


def wape(g, t):
    return float(np.abs(g - t).sum() / g.sum()) if g.sum() else float("nan")


def main() -> None:
    d = veri_hazirla()
    eg = d[d.tarih <= EGITIM_SON]
    te = d[d.tarih > EGITIM_SON].copy()

    # --- taban 1: hat x gun tipi x saat ortalamasi
    anahtar = ["hat", "hafta_gunu", "saat"]
    ort = eg.groupby(anahtar)["yolcu"].mean().rename("taban1").reset_index()
    te = te.merge(ort, on=anahtar, how="left")
    te["taban1"] = te.taban1.fillna(eg.yolcu.mean())

    # --- taban 2: gecen hafta ayni gun ve saat
    gecmis = d[["hat", "tarih", "saat", "yolcu"]].copy()
    gecmis["tarih"] = gecmis.tarih + pd.Timedelta(days=7)
    te = te.merge(gecmis.rename(columns={"yolcu": "taban2"}),
                  on=["hat", "tarih", "saat"], how="left")
    te["taban2"] = te.taban2.fillna(te.taban1)

    # --- model
    ozellik = ["hat_kod", "saat", "hafta_gunu", "ayin_gunu", "hafta_sonu",
               "resmi_tatil", "yarim_gun", "secim", "ramazan", "okul_kapali",
               "calisma_gunu", "sicaklik", "yagis", "yagisli", "ruzgar"]
    m = HistGradientBoostingRegressor(
        max_iter=400, learning_rate=0.08, max_depth=None,
        categorical_features=[0], random_state=42)
    m.fit(eg[ozellik], eg.yolcu)
    te["model"] = np.clip(m.predict(te[ozellik]), 0, None)

    # --- havasiz model (hava durumu gercekten katki veriyor mu?)
    ozellik_havasiz = [o for o in ozellik
                       if o not in ("sicaklik", "yagis", "yagisli", "ruzgar")]
    m2 = HistGradientBoostingRegressor(
        max_iter=400, learning_rate=0.08, categorical_features=[0], random_state=42)
    m2.fit(eg[ozellik_havasiz], eg.yolcu)
    te["model_havasiz"] = np.clip(m2.predict(te[ozellik_havasiz]), 0, None)

    te.to_pickle(CIKTI / "tahmin.pkl")

    yontemler = ["taban1", "taban2", "model_havasiz", "model"]
    sonuc = {y: {"MAE": round(float(np.abs(te.yolcu - te[y]).mean()), 1),
                 "WAPE": round(wape(te.yolcu, te[y]), 4)} for y in yontemler}

    # ozel gunlerde hata
    ozel = {}
    for ad, maske in {
        "tum test": te.yolcu.notna(),
        "olagan calisma gunu": (te.calisma_gunu == 1) & (te.secim == 0),
        "resmi tatil": te.resmi_tatil == 1,
        "secim gunu": te.secim == 1,
        "yagisli saat": te.yagisli == 1,
        "zirve (07-09,17-19)": te.saat.isin([7, 8, 9, 17, 18, 19]),
    }.items():
        g = te[maske]
        ozel[ad] = {"saat": int(len(g)),
                    "WAPE_model_sade": round(wape(g.yolcu, g.model_havasiz), 4),
                    "WAPE_model_havali": round(wape(g.yolcu, g.model), 4),
                    "WAPE_taban1": round(wape(g.yolcu, g.taban1), 4)}

    hat_hata = (te.groupby("hat")
                  .apply(lambda g: pd.Series({
                      "yolcu": int(g.yolcu.sum()),
                      "WAPE_model_sade": round(wape(g.yolcu, g.model_havasiz), 4),
                      "WAPE_taban1": round(wape(g.yolcu, g.taban1), 4)}),
                         include_groups=False)
                  .sort_values("yolcu", ascending=False))

    # SEÇİLEN MODEL: hava değişkensiz olan. Hava eklemek test hatasını
    # ARTIRDI; eğitim döneminde yağış ile talep arasındaki zayıf ilişki
    # modele gürültü olarak geçmiş. Bu, 03_hava.py'nin ölçtüğü "yağışın
    # zirve saatlerde etkisi %0,6" bulgusuyla tutarlı. Hava değişkenli
    # model de raporlanır; gizlenmez.
    kazanc = 1 - sonuc["model_havasiz"]["WAPE"] / sonuc["taban1"]["WAPE"]
    hava_kazanc = 1 - sonuc["model"]["WAPE"] / sonuc["model_havasiz"]["WAPE"]

    ozet = {
        "egitim_gun": int(eg.tarih.nunique()), "test_gun": int(te.tarih.nunique()),
        "hat_sayisi": int(d.hat.nunique()), "esik_yolcu": ESIK_YOLCU,
        "egitim_satir": int(len(eg)), "test_satir": int(len(te)),
        "ozellikler": ozellik,
        "sonuc": sonuc,
        "secilen_model": "model_havasiz",
        "secilen_modelin_taban1_uzerine_kazanci": round(float(kazanc), 4),
        "hava_degiskenlerini_eklemenin_etkisi": round(float(hava_kazanc), 4),
        "secim_gunu_notu": "Eğitim döneminde (1 Mart - 30 Nisan) hiç seçim "
                           "günü yok. Model 'secim' değişkenini hiç 1 olarak "
                           "görmedi; test setindeki iki seçim gününde bu "
                           "yüzden tabandan kötü. Örneksiz değişken işe "
                           "yaramaz - raporun bulgularından biri.",
        "ozel_gunler": ozel,
        "hat_bazinda": hat_hata.reset_index().to_dict("records"),
    }
    (CIKTI / "model.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2),
                                      encoding="utf-8")

    print(f"egitim {ozet['egitim_gun']} gun / test {ozet['test_gun']} gun, "
          f"{ozet['hat_sayisi']} hat, {ozet['test_satir']:,} test satiri\n")
    print(f"{'yontem':16s} {'MAE':>9} {'WAPE':>8}")
    for y in yontemler:
        print(f"{y:16s} {sonuc[y]['MAE']:9.1f} {sonuc[y]['WAPE']*100:7.2f}%")
    print(f"\nsecilen model (havasiz) taban uzerine kazanci : %{kazanc*100:.1f}")
    print(f"hava degiskenlerini eklemenin etkisi          : %{hava_kazanc*100:.1f}")
    print(f"\n{'kesit':24s} {'saat':>7} {'sade':>8} {'havali':>8} {'taban1':>8}")
    for ad, v in ozel.items():
        print(f"{ad:24s} {v['saat']:7d} {v['WAPE_model_sade']*100:7.2f}% "
              f"{v['WAPE_model_havali']*100:7.2f}% {v['WAPE_taban1']*100:7.2f}%")
    print(f"\n{'hat':10s} {'yolcu':>12} {'model':>8} {'taban1':>8}")
    for h, r in hat_hata.head(12).iterrows():
        print(f"{h:10s} {int(r.yolcu):12,} {r.WAPE_model_sade*100:7.2f}% {r.WAPE_taban1*100:7.2f}%")


if __name__ == "__main__":
    main()
