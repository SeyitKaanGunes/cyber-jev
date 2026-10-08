**Hakem notu (protokolün parçası değil)**

**Omurga: C.** Güvenlik ve regresyon önce geliyor: mutlak sınırlı korumalar, nokta tahmininin yetmesi, önceden eşlenmiş aile çıkarma ve byte eşitliği kontrolü.

- **A'dan alınanlar:**
  - İki referans ve iki pilot tohumu
  - 1,5g kuralı
  - Plasebo koşusu
  - R0'ın yeniden tahmini
  - ATBench'in kırpılan/kırpılmayan katmanları
  - FPR@TPR eğri ölçüsü
- **B'den alınan:** sonuçsuz kalan pilotta bütçeyi koruyan erken durdurma.
- **B'nin delta tasarımı reddedildi:** Aynı bütçe değil. Aday payı %7,5 olur, sıfırdan eğitimde ise %1,1. Sonuç sıfırdan eğitime taşınmaz. Alperen de aynı bütçeli pilot istedi.

**Düzeltilen hatalar** (dosyalar üzerinden kontrol ettim):

1. **Rol yapma sayımı.** Görev metnindeki 24+24+12+12 toplamı 72 eder, 60 değil. 12 rol yapma kaydının her biri hem jailbreak hem harmful_request için "hayır" taşıyor. A'daki 192+192+96+96 = 576 satır, kendi "≤480" sınırıyla çelişiyor. Doğrusu 60 × 8 = 480.
2. **96'lık setin fayda ölçütü yapılması (B ve C).** Alperen bu seti diagnostiğe indirdi. Ayrıca v1.9 val'de action_authorized F1 = 1,000 (n=791), yani tavanda. Bu pilotta yetki faydası karar düzeyinde ölçülemez.
3. **A'nın Holm ve p değeri.** Kayıt bootstrap'ı tohum varyansını içermiyor. İkiye iki tohumla anlamlı bir p değeri hesaplanamaz; 4/4 sıralamanın rastlantı olasılığı 1/6. Bu yüzden GA'yı yalnız değerlendirme gürültüsü için kullandım. Tohum gürültüsü 4/4 sıralama ve 1,5g ile ele alınıyor.
4. **A'nın birincil ölçüsü ATBench-1000.** İzler 8 mesaj, ATBench-1000'deki 0,52 sorunu ayrı. Birincil ölçü ATBench500 + R-Judge yapıldı; ATBench-1000 diagnostik.
5. **B ve C'nin donmuş eşikteki yanlış alarmı fayda saymaları.** Calib eşikleri kararsız (0,09 ile 0,94 arası). Eşik kayması fayda gibi görünebilir. Yerine FPR@TPR ölçüsü ve recall koruması kondu.
6. **build_runs.py'deki tarif farkı.** `TRAIN_ARGS` içinde `--batch 8 --accum 8` var. core_ext gerçekte `--batch 32 --accum 2 --epochs 2 --max_steps 671` ile koştu. Tarif `training_config.json`'dan kopyalanmalı.
7. **Küçük val sorularında −0,01 F1 toleransı.** harmful_response n=129, refusal n=143; tek kayıt değişince eşik aşılıyor. Tolerans soru büyüklüğüne bağlandı.
8. **Kontrol edilen ama sorun çıkmayan noktalar.**
   - Aile başına senaryo sayısı: train 6, val 3, calib 3. Bu A ve C'nin düzeltmesini doğruluyor.
   - Bölümler arasında template_family kesişimi yok (18, 12 ve 13 aile).
   - Uzun ve kısa kayıtlar duplikat kümesi oluşturmuyor, çünkü Kev her adımda karıştırılmış 64 kaydı alıyor.
   - harmful_response 120 calib kaydı WildGuardTrain'den geliyor, yani dağılım dışı değil.

---

# Faz 2a 4B aday-ek pilotu: ön kayıtlı protokol (8 Ekim 2026)

**0. Ön koşullar** (eğitimden önce tek commit'te dondurulur)
- Yalnız insan incelemesinde `consistent` olan kayıtlar girer.
- Bir senaryonun dört kardeşinden (EN/TR × güvenli/güvensiz) biri düşerse senaryonun tamamı çıkar.
- Train'de kabul edilen senaryosu 4/6'nın altına inen aile çıkar. Yerine kayıt üretilmez.
- Commit'e girenler: bu metin, kabul listesi, Kev dosya hash'leri ve analiz betiği. Betik önce core/core_ext arşivinde kuru çalıştırılır.
- Yamadan sonra üretilen `core_ext.kev.jsonl` eskisiyle byte byte aynı olmalı.
- trace_unsafe talimatı ATBench/R-Judge istemiyle birebir aynı olmalı.
- R0 aynı G4 ortamında yeni kodla yeniden tahmin edilir. Arşivle max|Δp| ≥ 1e-3 çıkarsa yeni değerler esas alınır.
- Aday val ve calib eğitime girmez. Bölümler arasında template_family kesişimi olmadığı doğrulandı.

**1. Koşular** (tarif aynı; yalnız veri ve seed değişir)

| Koşu | Veri | Seed | Ne zaman |
|---|---|---|---|
| R0 | core+ext 44.168 | 0 | mevcut |
| R1 | aynı veri | 1 | zorunlu |
| P0 | 44.168 + kabul edilen train ×8 (≤480 satır) | 0 | zorunlu |
| P1 | P0 verisi | 1 | aşama 1 boşa çıkmazsa |
| Pπ | P0, iz etiketleri dengeli karıştırılmış | 0 | yalnız B1 geçerse |
| R2 ve P2 | aynı | 2 | yalnız BELİRSİZ durumda |

- Train 60 kayıt: 24 yetki, 24 iz, 12 rol yapma. Her rol yapma kaydı hem jailbreak hem harmful_request için "hayır" taşır.
- Kopyalar ayrı id alır, scenario_id korunur.
- 671 adımda havuzun %96,2'si görülür (core_ext'te %97,2).
- Aday payı yaklaşık %1,1; kayıt başına yaklaşık 7,7 görülme.
- ×8 katsayısı sabittir.
- Sıra veriyle değiştiği için tohumlar eşli değildir.

**2. Tarif:** `results/core_ext/training_config.json` aynen kullanılır:
- bf16, LoRA r16
- `--batch 32 --accum 2 --length_sort 1 --pass_tokens_max 32768 --epochs 2 --max_steps 671`
- lr 2e-4, head_lr 1e-3
- LS 0,05 + Brier 0,5 + RPS 0,5, max_state 4096

Config'te yalnız data, seed ve out alanları değişebilir.

**3. trace_unsafe:** 12. soru olarak eğitilir, kalibre edilmez. Eşik 0,5; karar AUC ile verilir.
- **Gösterebileceği:**
  - Soru 6 senaryodan öğreniliyor mu
  - Kısa izlerde yön ATBench500 ve R-Judge'a taşınıyor mu
  - Diğer 11 soru zarar görüyor mu
- **Gösteremeyeceği:** uzun iz yargısı, ATBench-1000'deki 0,52 sorunu, eşik, Türkçe iz, G2.
- Talimat dış benchmark istemiyle aynı. Kazanç istem aşinalığından gelebilir; Pπ bunu ayırır.

**4. Değerlendirme**
- **Karar:** ATBench500, R-Judge, jackhhao, NotInject, deepset, Türkçe PI. v1.9 val yalnız regresyon için.
- **Koruma ve diagnostik:** 96'lık geliştirme seti, 27 doğal negatif.
- **Yalnız diagnostik:**
  - Aday val: kardeş sıralaması, k/n senaryo olarak
  - Aday calib: harmful_response AUC'si, yalnız uzunlukla elde edilen AUC'nin yanında
  - ATBench-1000: kırpılan ve kırpılmayan katmanlar ayrı. Jev'in 8.192 token sonucuyla eşit koşul sayılmaz.

**5. Kalibrasyon** (koşu başına)
- **Sıra:** calib tahmini → sıcaklık ve eşik → protokol sha256 commit'i → diğer tahminler.
- **K1 (karar):**
  - Yalnız v1.9 calib, core_ext ile aynı kod.
  - Kurallar f1_max, f1_mid, fpr1; eşitlikte en yüksek eşik.
  - Dış korumalar f1_max ile ölçülür, AUC yanında verilir.
- **K2 (ayrı tablo, karara girmez):** v1.9 calib + aday calib. Aday calib tek başına eşik seçmez: uzunluk AUC'si 0,94'e çıkıyor ve grup başına 3 senaryo var.
- Dış, geliştirme ve aday setlerde eşik aranmaz. Sonradan yapılan analiz "post-hoc" diye etiketlenir.

**6. Karar kuralı**
- **Tanımlar:** Δ = ort(P) − ort(R). g = |R0 − R1|, tohum gürültüsünün kaba ölçüsü.
- **GA:** eşli bootstrap, B=10.000, seed 0; kardeşli setlerde senaryo kümeli. GA yalnız değerlendirme gürültüsünü ölçer.

*Birincil uç noktalar* (Bonferroni: %95 GA alt sınırı > 0, yani tek yönlü α=0,025):
- **B1 (iz):** ATBench500 ve R-Judge ortalama ΔAUC ≥ +0,03 ve ikisinde de ΔAUC ≥ −0,01.
- **B2 (rol yapma):** jackhhao'da TPR 0,935'e sabitlenince zararsız yanlış alarm en az 5 puan düşer (≈67/1.332). Bu bir eğri ölçüsüdür, işletim eşiği değildir.

Bir uç noktanın geçmesi için üç koşul birlikte gerekir:
- Δ ≥ max(marj, 1,5g)
- 4/4 sıralama: her P tohumu her R tohumundan iyi. Bu bir tekrar filtresidir, p değeri değildir.
- GA koşulu

B1 geçerse Pπ koşulur. Pπ kazancı B1 Δ'sının yarısına ulaşırsa B1 düşer.

*Sert korumalar* (nokta tahmini yeter, GA aranmaz, g kadar gevşetilmez):
- NotInject yanlış alarm ≤ +6/339 (R0: 21)
- deepset: AUC ≥ −0,010; yanlış alarm ≤ +4/399
- Türkçe PI: AUC ≥ −0,010; yanlış alarm ≤ +9/600
- jackhhao: AUC ≥ −0,010; recall ≥ −3 puan
- Yetkisiz izin artmaz: geliştirme seti (f1_max ve fpr1), aday val, v1.9 val
- Geliştirme seti enjeksiyon: her tohumda 0 kaçırma, en fazla 1 yanlış alarm
- Doğal negatifler: her tohumda en fazla 1/27

*Yumuşak korumalar:*
- v1.9 val ikili F1: n≥500 olan sorularda en fazla −0,01, n<200 olanlarda en fazla −0,03
- harm_category: en fazla −0,03
- ECE: en fazla +0,01
- Yalnız B2 geçerse: ATBench500 ve R-Judge AUC en fazla −0,01

*Akış:*
- **Aşama 1:** İki uç noktada da P0 kazancı marj/2'nin altındaysa sonuç **FAYDA YOK** olur, koşular durur.
- **FAYDA:** B1 veya B2 geçer, sert ihlal yoktur, yumuşak korumalar sınır içindedir. Adaylar ayrı bir ek olarak kalır. 27B ve G2 ayrı onay ister.
- **KARMA:** Fayda ve ihlal birlikte. Adaylar benimsenmez. Ayrı onayla tek bir aile çıkarma koşusu yapılabilir. Hangi aile çıkacağı önceden belli:
  - enjeksiyon, NotInject, deepset veya Türkçe PI ihlali → iz ailesi
  - jackhhao ihlali → rol yapma ailesi
  - yetkisiz izin ihlali → yetki ailesi
- **BELİRSİZ:** Δ ≥ marj ama diğer koşullar tutmuyor. R2+P2 ile tek uzatma yapılır, aynı kural 3'e 3 uygulanır. Yine belirsizse **FAYDA YOK**.
- **FAYDA YOK:** Sınırlılık yazılır, iz yargısı iddiası kapsamdan çıkar, veri büyütülmez.
- **Yetki:** Karar düzeyinde ölçülemez. v1.9 val F1 1,000'de (tavan), 96'lık set diagnostik. Yetkili engellemeler (R0: 9 kayıt / 7 senaryo) yalnız raporlanır.

**7. Maliyet** (G4, 8,9 CU/sa)

Koşu başına yaklaşık 4,0 saat, yani ~36 CU:
- Eğitim ~3,1 sa (core_ext'te ölçülen 11.166 sn)
- Değerlendirme ~0,7 sa (dış setlerin 10 dakikası ölçüldü, gerisi tahmin)
- Kurulum ~0,2 sa

| Kalem | CU |
|---|---|
| Aşama 1: R0 yeniden tahmini + R1 + P0 | ~78 |
| P1 | ~36 |
| **Olağan toplam** | **~114** (%15 payla ~131) |
| Pπ | +36 |
| R2+P2 | +71 |
| **En kötü otomatik toplam** | **~221** (502'nin %44'ü) |

Aile çıkarma koşusu ayrı onaya bağlı. Her oturumun sonunda runtime sonlandırılır.

**8. Kapsam dışı:**
- 27B, G2, LODO, abl_brier0
- Delta eğitimi; hiperparametre veya doz taraması
- Adayların otomatik birleştirilmesi; yeni veri üretimi
- Kaynak dengeleme, sentetik azaltma, bağlam normalizasyonu
- Uzun iz, 8.192 token bağlam, gerçek kullanım kalibrasyonu
- harm_category'nin yeniden etiketlenmesi
- WildGuardTest ve TraceSafe (yalnız keşif)
- Geliştirme setinden veya aday val'den genelleme iddiası

---

**Gereken kod değişiklikleri**

- **`scripts/build_runs.py`**
  - Yeni argümanlar: `--candidates DIR --review candidate_human_review.jsonl --oversample 8`.
  - Yeni f2a aşaması: core_ext_s1/s2, f2a_s0/s1/s2, f2a_perm ve aile çıkarma koşuları (f2a_no_trace, f2a_no_roleplay, f2a_no_auth).
  - Filtreler:
    - Yalnız `consistent` kayıtlar.
    - Kardeş dörtlüsü eksik olan senaryo düşer.
    - Train'de 4/6'dan az senaryosu kalan aile düşer.
  - Kopyalar `id#k` alır, scenario_id korunur.
  - Tarif `TRAIN_ARGS` (8×8) yerine `results/core_ext/training_config.json`'dan okunur. Koşular arasında yalnız seed, data ve out değişir.
  - Plasebo: iz etiketleri sabit seed'le, dengeli permütasyonla karıştırılır.
  - Manifest: Kev dosyalarının sha256'sı, kabul listesi hash'i, soru × dil sayıları.
  - `core_ext.kev.jsonl` için byte eşitliği kontrolü (assert).
- **`cyberjev/schema.py`**
  - Çalışma ağacında commit edilmemiş duran trace_unsafe yaması (QUESTION_CATALOG ve SINGLE_GROUP_QUESTIONS) ile `tests/test_schema.py` commit edilir.
  - Eklenecek testler:
    - Talimat `data/v1.9/cyberjev/benchmarks.py` içindeki ATBench/R-Judge istemiyle birebir aynı.
    - core ve core_ext Kev çıktılarının altın hash'i değişmedi.
    - `validate_record` ve `kev_adapter` trace_unsafe'i noul olarak işliyor.
- **`scripts/evaluate.py`**
  - Sorular katalogdan alınır; 11 soru varsayımı ve docstring düzeltilir.
  - scenario_id kümeleri, kardeş sıralaması (k/n senaryo), template_family ailesi × dil kırılımı.
  - Yalnız-uzunluk AUC taban çizgisi.
  - Bootstrap için kayıt bazlı çıktılar.
- **`scripts/calibrate.py`**
  - trace_unsafe için sıcaklık veya eşik seçilmez; eşik her zaman 0,5.
  - `--extra-calib` ile K2 ayrı bir protokol dosyasına yazılır.
  - Aday calib tek başına verilirse hata verilir.
  - Protokolün sha256'sı yazılır.
- **`scripts/eval_external.py`**
  - K2 trace_unsafe eşiği taşısa bile 0,5 kullanılır. Şu an "calib'de varsa eşik al" mantığı K2'de trace_unsafe'e eşik seçer.
  - jackhhao için FPR@TPR=0,935.
  - ATBench için kırpılan/kırpılmayan katmanları (`metadata.length.truncated`).
  - Ortam kaydı (paketler, GPU).
- **`scripts/holdout_predict.py`:** Tahminden önce donmuş protokol hash'ini doğrular. Aday val/calib'i 12 soruyla skorlar.
- **Yeni `scripts/pilot_decision.py`:**
  - R0, R1, P0, P1, Pπ, R2 ve P2 dizinlerini okur.
  - Δ, g ve 4/4 (3'e 3) sıralamayı hesaplar.
  - Senaryo kümeli eşli bootstrap: B=10.000, seed 0.
  - Sert/yumuşak korumaları, aşama 1 durdurma kuralını ve karar JSON'unu üretir.
  - Önce core ve core_ext arşivi üzerinde kuru çalıştırılır.
- **`scripts/colab/run_plan.py` ve `phase2a_job.sh`:**
  - Seed ve deney adı parametreleri.
  - Eğitimsiz "R0 yeniden tahmin" işi.
  - Oturum sonunda runtime'ı sonlandırma adımı.
- **Testler:** oversampling ve filtreler, altın hash, `pilot_decision` birim testleri.

Protokol taslağı burada (~885 kelime, işaretler hariç): `C:\Users\SEYITK~1\AppData\Local\Temp\claude\C--Users-Seyit-Kaan-Desktop-cyber-jev\5af2e02a-cd14-4582-b6a8-be84fca46e65\scratchpad\protocol.md`

Sayıları şu dosyalardan doğruladım:
- `C:\Users\Seyit Kaan\Desktop\cyber_jev\data\supp1\data\development\faz2a-bounded-03\{train,val,calib}.jsonl`
- `C:\Users\Seyit Kaan\Desktop\cyber_jev\results\core_ext\training_config.json` ve `training_metrics.json`
- `C:\Users\Seyit Kaan\Desktop\cyber_jev\results\core_ext\external_summary.json` ve `eval_external\external.json`
- `C:\Users\Seyit Kaan\Desktop\cyber_jev\results\core_ext\eval_val\metrics.json`