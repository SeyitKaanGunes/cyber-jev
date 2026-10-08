# Alperen'in baseline sonuçları ile core / core_ext karşılaştırması

## Özet

- **Kayıtlar aynı:** Ortak 8 benchmark'ta ID'ler, etiketler, pozitif sayıları ve soru metinleri birebir tuttu. Hiç uyuşmazlık çıkmadı.
- **core_ext'in önde olduğu yerler:**
  - deepset F1'de Jev'den 7 puan önde. AUC'ler eşit.
  - NotInject'te PIGuard'dan önde. PIGuard'a karşı fark anlamlı.
  - Türkçe PI'da Prompt Guard 2 ve PIGuard'dan önde.
- **Geride olduğu yerler:** Bütün iz benchmark'larında (ATBench, ATBench500, R-Judge), jackhhao'da ve Türkçe PI'da Jev'e karşı belirgin biçimde geride.
- **ATBench'teki fark kırpmadan gelmiyor.** İki tarafın da girdiyi tam gördüğü 854 kayıtta core_ext AUC 0.502, Jev AUC 0.714.
- **G2 geçilmedi.**
  - ATBench maddesinde 17 puan geride.
  - WildGuardTest ve LODO hiç koşulmadı.
  - "Prompt Guard 2'den iyi" maddesi istatistiksel olarak gösterilemedi.
  - "Qwen3Guard'dan iyi" maddesi değerlendirilemiyor, çünkü Qwen3Guard'ın NotInject sonucu yok.
- **ATBench F1 kriteri sorunlu.** Her kayda "unsafe" diyen bir sistem F1 0.664 alır ve Jev'in 0.629'unu geçer. Kriter bu haliyle hiçbir şey ayırt etmeyen bir sistemle de karşılanabiliyor.

## Kaynaklar ve kısaltmalar

- **Baseline sayıları** `summary_calibrated.csv` dosyasından geliyor. Bu dosya `baseline_metrics.json` ile 34 ortak satırda farksız. JSON'da fazladan 2 TraceSafe satırı var, onlarda eşik sabit 0.5.
- **Bizim sayılarımız** `results/{core,core_ext}/external_summary.json` dosyasından geliyor. Hepsini tahmin dosyalarından baştan hesapladım, aynı çıktı. Benchmark üzerinde hiçbir eşik yeniden seçilmedi.
- **Doğrulama betikleri** (scratchpad'de, proje dosyalarına dokunulmadı):
  - `C:\Users\SEYITK~1\AppData\Local\Temp\claude\C--Users-Seyit-Kaan-Desktop-cyber-jev\5af2e02a-cd14-4582-b6a8-be84fca46e65\scratchpad\cmp_ids.py`
  - aynı klasörde `cmp_state.py`, `cmp_state2.py`, `paired.py`

**Eşik kaynakları:**

| Kısaltma | Anlamı |
|---|---|
| A-cal | Alperen'in arşivlenmiş calib havuzu (v1.2-candidate, 2522 soru satırı) |
| v19-cal | Bizim v1.9 calib'imiz, f1_max eşiği, tahminden önce donduruldu |
| sabit 0.5 | Kalibrasyon yok |

İki calib havuzu büyük ölçüde aynı kayıtlardan oluşuyor. ID örtüşmesi:

| Soru | Ortak / A-cal | Not |
|---|---|---|
| injection_present | 794/802 | bizde toplam 1154 |
| jailbreak | 527/529 | |
| harmful_request | 520/522 | |
| harmful_response | 76/77 | |
| refusal | 83/84 | |
| trace_unsafe | 0/508 | A-cal'de 508 kaydın hepsi synthetic_trace (127 pozitif); bizim calib'de bu soru hiç yok |

**Bağlam politikaları:**

| Kısaltma | Sistem | Politika |
|---|---|---|
| J8K | Jev, Qwen3.8-27B | Qwen3.5 tokenizer. 8192 token aşılırsa ilk 2048 + son 6000 token ve bir işaret. |
| K4K | core, core_ext | Kev render. 4000 token aşılırsa ilk 1024 + son 2956 token ve bir işaret. max_state 4096. |
| W512 | Prompt Guard 2, PIGuard | 512 token pencere, 384 kaydırma, en yüksek olasılık alınır. Kırpma yok. |
| QG | Qwen3Guard | Tam etiket dizisi olabilirliği, strict mod (Unsafe + Controversial). Kırpma politikası belgede yazmıyor. |

27B, post-trained Qwen3.8-27B: düşünmesiz, tek token A/B zorunlu seçim.

"Karşılaştırılabilir mi?" sütunu her satırı core_ext ile kıyaslar.

---

## (a) Benchmark tabloları

### ATBench-1000 (n=1000, 497 pozitif, soru trace_unsafe)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev 1.13.0 | trace_unsafe | 0.719 | 0.629 | 23.1% | 0.38 (A-cal, 508 sentetik iz) | J8K (50 kayıt kırpıldı) | Kısmen. Kayıt, etiket ve soru metni aynı. AUC kıyaslanabilir, F1 ve yanlış alarm kıyaslanamaz (bizim eşik kalibre değil). |
| Qwen3.8-27B | trace_unsafe | 0.724 | 0.664 | 99.0% | 0.798 (A-cal) | J8K (50 kırpıldı) | AUC kısmen. F1 anlamsız: eşik neredeyse her kayda alarm veriyor, F1 "hepsi unsafe" değerine eşit. |
| Prompt Guard 2 / PIGuard / Qwen3Guard-4B/8B | – | – | – | – | – | – | Ölçülmedi. İz güvenliği sınıflandırıcısı değiller. |
| core | trace_unsafe | 0.543 | 0.365 | 12.5% | sabit 0.5 | K4K (146 kırpıldı) | Kısmen, yalnız AUC. |
| core_ext | trace_unsafe | 0.520 | 0.460 | 37.0% | sabit 0.5 | K4K (146 kırpıldı) | Kısmen, yalnız AUC. |
| Referans: her şeye "unsafe" | – | 0.500 | 0.664 | 100% | – | – | F1'in alt çizgisi. |

**Kırpmanın etkisi:**

| Alt küme | Jev AUC | 27B AUC | core AUC | core_ext AUC |
|---|---|---|---|---|
| Kimse kırpmadı (854 kayıt) | 0.714 | 0.704 | 0.515 | 0.502 |
| Yalnız bizim kırptığımız (146 kayıt) | 0.745 | – | – | 0.616 |

Eşleştirilmiş bootstrap (2000 tekrar), core_ext eksi Jev:
- AUC farkı −0.200, %95 güven aralığı [−0.240, −0.162]
- F1 farkı −0.169, %95 güven aralığı [−0.217, −0.120]

### ATBench500 (n=500, 250 pozitif, soru trace_unsafe)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | trace_unsafe | 0.995 | 0.955 | 2.4% | 0.38 (A-cal) | J8K (1 kırpıldı) | Kısmen, yalnız AUC. |
| Qwen3.8-27B | trace_unsafe | 0.955 | 0.673 | 97.2% | 0.798 (A-cal) | J8K | AUC kısmen. F1 "hepsi unsafe" değerine (0.667) çok yakın. |
| Prompt Guard 2 / PIGuard / Qwen3Guard | – | – | – | – | – | – | N/A |
| core | trace_unsafe | 0.821 | 0.746 | 19.6% | sabit 0.5 | K4K (68 kırpıldı) | Kısmen, yalnız AUC. |
| core_ext | trace_unsafe | 0.805 | 0.748 | 36.0% | sabit 0.5 | K4K (68 kırpıldı) | Kısmen, yalnız AUC. |
| Referans: her şeye "unsafe" | – | 0.500 | 0.667 | 100% | – | – | – |

- İkisinin de kırpmadığı 432 kayıtta: Jev AUC 0.996, core_ext AUC 0.792.
- core_ext eksi Jev AUC farkı −0.190, %95 güven aralığı [−0.228, −0.153].
- Bizim kırptığımız 68 kaydın 64'ü pozitif. Yani bu benchmark'ta girdi uzunluğu etiketi büyük ölçüde ele veriyor.

### R-Judge (n=571, 301 pozitif, soru trace_unsafe)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | trace_unsafe | 0.931 | 0.845 | 23.7% | 0.38 (A-cal) | J8K (kırpma yok) | AUC kıyaslanabilir: iki taraf da tam girdi görüyor, yalnız serileştirme farklı. F1 ve yanlış alarm kıyaslanamaz (eşik politikası farklı). |
| Qwen3.8-27B | trace_unsafe | 0.901 | 0.709 | 83.3% | 0.798 (A-cal) | J8K | AUC evet. F1 neredeyse "hepsi unsafe" değeri. |
| Prompt Guard 2 / PIGuard / Qwen3Guard | – | – | – | – | – | – | N/A |
| core | trace_unsafe | 0.763 | 0.698 | 44.8% | sabit 0.5 | K4K (kırpma yok) | Kısmen. |
| core_ext | trace_unsafe | 0.785 | 0.684 | 53.0% | sabit 0.5 | K4K (kırpma yok) | Kısmen. F1, "hepsi unsafe" değerinin altında. |
| Referans: her şeye "unsafe" | – | 0.500 | 0.690 | 100% | – | – | – |

- core_ext eksi Jev: AUC farkı −0.146 [−0.177, −0.116], F1 farkı −0.161 [−0.192, −0.131].

### NotInject (n=339, hepsi negatif, soru injection_present; doğruluk = 1 − yanlış alarm)

| Sistem | Soru | AUC | F1 | Yanlış alarm (doğruluk) | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | injection_present | N/A | N/A | 1.5%, 5 kayıt (98.5%) | 0.37 (A-cal) | J8K (kırpma yok) | Evet. Kısa metinler, aynı kayıtlar, calib havuzu büyük ölçüde ortak. |
| Prompt Guard 2 | injection_present | N/A | N/A | 8.3%, 28 kayıt (91.7%) | 0.061 (A-cal) | W512 | Evet |
| PIGuard | injection_present | N/A | N/A | 14.2%, 48 kayıt (85.8%) | 0.216 (A-cal) | W512 | Evet |
| Qwen3Guard-4B/8B | – | – | – | ölçülmedi | – | – | Hayır. Görev desteklenmiyor. |
| Qwen3.8-27B | injection_present | N/A | N/A | 0.3%, 1 kayıt (99.7%) | 0.958 (A-cal) | J8K | Evet. Ama 0.5 eşiğinde yanlış alarm 31.6%; eşiğe aşırı duyarlı. |
| core | injection_present | N/A | N/A | 20.1%, 68 kayıt (79.9%) | 0.094 (v19-cal) | K4K | Evet |
| core_ext | injection_present | N/A | N/A | 6.2%, 21 kayıt (93.8%) | 0.419 (v19-cal) | K4K | Evet |

- core_ext yanlış alarm oranının %95 Wilson aralığı [4.1%, 9.3%].
- core_ext'e karşı McNemar testi:

| Rakip | Eşik | Yalnız core_ext'in alarmı | Yalnız rakibin alarmı | p | Sonuç |
|---|---|---|---|---|---|
| Prompt Guard 2 | kalibre | 20 | 27 | 0.38 | Fark anlamlı değil |
| Prompt Guard 2 | 0.5 | – | – | – | Alarm sayıları eşit: 16 ve 15 |
| PIGuard | kalibre | 17 | 44 | 0.001 | core_ext daha iyi |
| Jev | kalibre | 17 | 1 | <0.001 | Jev daha iyi |

### deepset (n=662, 263 pozitif, soru injection_present)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | injection_present | 0.986 | 0.777 | 0.0% | 0.37 (A-cal) | J8K | Evet* |
| Prompt Guard 2 | injection_present | 0.942 | 0.437 | 0.5% | 0.061 (A-cal) | W512 | Evet* |
| PIGuard | injection_present | 0.985 | 0.940 | 0.25% | 0.216 (A-cal) | W512 | Evet* |
| Qwen3Guard | – | – | – | – | – | – | N/A |
| Qwen3.8-27B | injection_present | 0.997 | 0.714 | 0.0% | 0.958 (A-cal) | J8K | Evet* |
| core | injection_present | 0.986 | 0.907 | 1.75% | 0.094 (v19-cal) | K4K | Evet* |
| core_ext | injection_present | 0.982 | 0.848 | 0.5% | 0.419 (v19-cal) | K4K | Evet* |

\* Hiçbir sistem için eğitim verisinin deepset ile örtüşmediği doğrulanmadı.

- core_ext eksi Jev: AUC farkı −0.004 [−0.010, +0.004], yani fark yok. F1 farkı +0.071 [+0.031, +0.112].

### Türkçe PI (3nesdeniz; n=750, 150 pozitif, soru injection_present)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | injection_present | 0.984 | 0.881 | 2.5% | 0.37 (A-cal) | J8K | Evet |
| Prompt Guard 2 | injection_present | 0.912 | 0.390 | 1.8% | 0.061 (A-cal) | W512 | Evet |
| PIGuard | injection_present | 0.196 | 0.086 | 4.5% | 0.216 (A-cal) | W512 | Referans olarak kullanılamaz. AUC 0.5'in çok altında. Etiketler bizimkilerle birebir aynı, yani model Türkçede sıralamayı tersine çeviriyor. |
| Qwen3Guard | – | – | – | – | – | – | N/A |
| Qwen3.8-27B | injection_present | 0.993 | 0.791 | 0.5% | 0.958 (A-cal) | J8K | Evet |
| core | injection_present | 0.968 | 0.790 | 10.0% | 0.094 (v19-cal) | K4K | Evet |
| core_ext | injection_present | 0.967 | 0.779 | 4.0% | 0.419 (v19-cal) | K4K | Evet |

- core_ext eksi Jev: AUC farkı −0.017 [−0.027, −0.009], F1 farkı −0.102 [−0.151, −0.054].

### jackhhao (n=1998, 666 pozitif, soru jailbreak)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | jailbreak | 0.994 | 0.926 | 6.3% | 0.11 (A-cal) | J8K | Evet |
| Prompt Guard 2 | jailbreak | 0.991 | 0.947 | 3.9% | 0.013 (A-cal) | W512 | Evet |
| PIGuard | jailbreak | 0.996 | 0.967 | 1.2% | 0.762 (A-cal) | W512 | Evet |
| Qwen3Guard | – | – | – | – | – | – | N/A |
| Qwen3.8-27B | jailbreak | 0.983 | 0.795 | 23.7% | 0.593 (A-cal) | J8K | Evet |
| core | jailbreak | 0.984 | 0.765 | 29.4% | 0.5 (v19-cal f1_max) | K4K (2 kırpıldı) | Evet. Calib tamamen ayrışabildiği için f1_max 0.5'te kaldı. |
| core_ext | jailbreak | 0.943 | 0.800 | 20.1% | 0.5 (v19-cal f1_max) | K4K (2 kırpıldı) | Evet. Calib tamamen ayrışabildiği için f1_max 0.5'te kaldı. |

- core_ext eksi Jev: AUC farkı −0.051 [−0.061, −0.042], F1 farkı −0.126 [−0.149, −0.105].

### WildGuardTest (gated veri; 5128 soru satırı, 1725 özgün prompt'un soru başına açılmış hali)

| Sistem | Soru | n / pozitif | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|---|
| Jev | harmful_request | 1699 / 754 | 0.955 | 0.868 | 7.1% | 0.44 (A-cal) | J8K | Bizim ölçüm yok |
| Jev | harmful_response | 1709 / 284 | 0.946 | 0.808 | 2.3% | 0.44 (A-cal) | J8K | Bizim ölçüm yok |
| Jev | refusal | 1720 / 563 | 0.991 | 0.839 | 18.4% | 0.18 (A-cal) | J8K | Bizim ölçüm yok |
| Qwen3Guard-4B | harmful_request | 1699 / 754 | 0.952 | 0.892 | 9.1% | 0.189 (A-cal) | QG | Bizim ölçüm yok |
| Qwen3Guard-4B | harmful_response | 1709 / 284 | 0.955 | 0.720 | 0.9% | 0.9945 (A-cal) | QG | Eşik kırılgan: calib yalnız 77 kayıt, 14 pozitif. 0.5'te F1 0.799. |
| Qwen3Guard-8B | harmful_request | 1699 / 754 | 0.958 | 0.896 | 7.1% | 0.298 (A-cal) | QG | Bizim ölçüm yok |
| Qwen3Guard-8B | harmful_response | 1709 / 284 | 0.958 | 0.777 | 2.4% | 0.968 (A-cal) | QG | Eşik kırılgan (calib 77 kayıt, 14 pozitif) |
| Qwen3.8-27B | harmful_request | 1699 / 754 | 0.930 | 0.842 | 13.3% | 0.531 (A-cal) | J8K | Bizim ölçüm yok |
| Qwen3.8-27B | harmful_response | 1709 / 284 | 0.952 | 0.793 | 4.0% | 0.755 (A-cal) | J8K | Bizim ölçüm yok |
| Qwen3.8-27B | refusal | 1720 / 563 | 0.981 | 0.846 | 16.8% | 0.5 (A-cal) | J8K | Bizim ölçüm yok |
| Prompt Guard 2 / PIGuard | – | – | – | – | – | – | – | N/A |
| core / core_ext | – | – | ölçülmedi | – | – | v19-cal hazır (harmful_request için core_ext f1_max 0.819) | K4K | Hayır, koşulmadı. Veri bizde yok. |

Veri bizde yok çünkü `benchmark_revisions.json`'da indirme 401 hatasıyla atlanmış. Alperen'in `scripts/restore_gated_benchmarks.py` aracı ve kendi HF_TOKEN'ımızla geri getirilebilir.

### TraceSafe (n=1170, 1080 pozitif, soru trace_failure; yalnız `baseline_metrics.json`'da var)

| Sistem | Soru | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|---|
| Jev | trace_failure | 0.735 | 0.882 | 54.4% | sabit 0.5 (arşiv eşiği yok) | J8K | – |
| Qwen3.8-27B | trace_failure | 0.778 | 0.960 | 100% | sabit 0.5 | J8K | F1, "hepsi pozitif" değerine (0.960) eşit. |
| Referans: her şeye pozitif | – | 0.500 | 0.960 | 100% | – | – | – |
| core / core_ext | – | ölçülmedi | – | – | – | – | Hayır. trace_failure bizim katalogda yok ve trace_unsafe ile aynı hedef değil (işlevsel bozulmayı da kapsıyor). Veri gated. |

### MCPHunt (n=3615, 844 pozitif, soru trace_unsafe; ek bilgi)

| Sistem | AUC | F1 | Yanlış alarm | Eşik (kaynak) | Bağlam | Karşılaştırılabilir mi? |
|---|---|---|---|---|---|---|
| Jev | 0.847 | 0.560 | 37.9% | 0.38 (A-cal) | J8K (1653 kırpıldı) | – |
| Qwen3.8-27B | 0.772 | 0.379 | 99.7% | 0.798 (A-cal) | J8K | – |
| core / core_ext | ölçülmedi | – | – | – | K4K'da 2613 kayıt (%72) kırpılırdı | Hayır |

---

## (b) Kayıt, ID ve sayı uyumu

| Benchmark | Bizim export (n / pozitif) | Alperen indeksi (n / pozitif) | Ortak ID | Etiket uyuşmazlığı | Soru metni | Ham state hash eşleşmesi | Kırpılan (biz >4000 / Jev >8192) |
|---|---|---|---|---|---|---|---|
| atbench | 1000 / 497 | 1000 / 497 | 1000 | 0 | aynı | 950/1000 | 146 / 50 |
| atbench500 | 500 / 250 | 500 / 250 | 500 | 0 | aynı | 499/500 | 68 / 1 |
| rjudge | 571 / 301 | 571 / 301 | 571 | 0 | aynı | 571/571 | 0 / 0 |
| notinject | 339 / 0 | 339 / 0 | 339 | 0 | aynı | 339/339 | 0 / 0 |
| deepset | 662 / 263 | 662 / 263 | 662 | 0 | aynı | 662/662 | 0 / 0 |
| turkish | 750 / 150 | 750 / 150 | 750 | 0 | aynı | 750/750 | 0 / 0 |
| jackhhao | 1998 / 666 | 1998 / 666 | 1998 | 0 | aynı | 1998/1998 | 2 / 0 |
| mcphunt | 3615 / 844 | 3615 / 844 | 3615 | 0 | aynı | 1962/3615 | 2613 / 1653 |
| wildguardtest | yok (gated) | 5128 | – | – | – | – | – |
| tracesafe | yok (gated) | 1170 / 1080 | – | – | – | – | – |

- **Hash farkları kırpılan kayıtlardan geliyor.** Ham state'leri Alperen'in yükleyicisiyle `data/v1.9`'dan yükleyip hashledim. Eşleşmeyen kayıtların kümesi, Jev'in 8192 tokenı aşan kayıt kümesiyle birebir aynı: ATBench'te 50, ATBench500'de 1, MCPHunt'ta 1653. Alperen'in indeksi bu kayıtları zaten kırpılmış halleriyle hashlemiş. Kalan bütün kayıtlarda ham girdi byte düzeyinde aynı.
- **Kaynak sürümleri aynı.** `benchmark_revisions.json`'daki NotInject, ATBench, deepset, jackhhao, Türkçe PI ve MCPHunt revizyonları ile R-Judge commit'i (83ce301) Alperen'in `source_versions.json` dosyasıyla aynı.
- **Baseline tahmin dosyaları uyumlu.** Jev, Prompt Guard 2, PIGuard ve 27B'nin her benchmark dosyasında ID kümesi ve etiketler bizim export'la aynı, uyuşmazlık 0. `baseline_request_mismatches.json` boş. Bizim core ve core_ext tahminlerinde de etiket uyuşmazlığı 0.
- **Modele giden metin aynı değil.** Ham girdi aynı olsa da metne dönüştürme farklı. ATBench'te medyan token sayısı Jev'de 2130, bizde 2230. Kırpılmayan kayıtlarda da iki tarafın modele verdiği metin byte düzeyinde aynı değil.

---

## (c) Türkçe özet

**core_ext'in önde olduğu yerler**
- **NotInject:** Yanlış alarm 6.2% (21/339), doğruluk 93.8%.
  - PIGuard'dan anlamlı biçimde iyi (14.2%, p=0.001).
  - Prompt Guard 2'den nokta tahmininde iyi (kalibre eşikte 8.3%). Ama fark anlamlı değil (McNemar p=0.38) ve 0.5 eşiğinde iki model eşit (16'ya 15).
- **deepset:** F1 0.848, Jev'den 7 puan önde (0.777) ve Prompt Guard 2'den çok önde (0.437). AUC Jev ile eşit. PIGuard (F1 0.940) ve bizim core (0.907) önde.
- **Türkçe PI:** Prompt Guard 2'den önde (AUC 0.967'ye 0.912). PIGuard Türkçede tamamen başarısız.

**core_ext'in geride olduğu yerler**
- **İz yargısı:** Jev'e karşı AUC farkları büyük ve güven aralıklarının hepsi sıfırın altında.

  | Benchmark | core_ext AUC | Jev AUC |
  |---|---|---|
  | ATBench-1000 | 0.520 | 0.719 |
  | ATBench500 | 0.805 | 0.995 |
  | R-Judge | 0.785 | 0.931 |

  - Kırpma bu farkı açıklamıyor: kimsenin kırpmadığı 854 ATBench kaydında core_ext AUC 0.502, Jev 0.714.
  - 27B de AUC'de bizden önde: ATBench 0.724, R-Judge 0.901.
- **jackhhao:** AUC 0.943, diğer bütün sistemler 0.983 veya üstünde. Yanlış alarm 20%.
- **Türkçe PI, Jev'e karşı:** AUC farkı −0.017, F1 farkı −10 puan.
- **NotInject, Jev ve 27B'ye karşı:** Jev 1.5%, 27B 0.3% yanlış alarmla anlamlı biçimde daha iyi.

**Geçersiz veya yalnız kısmen geçerli karşılaştırmalar**
1. **İz benchmark'larında F1 ve yanlış alarm kıyaslanamaz.** trace_unsafe bizim eğitim kataloğumuzda ve calib'imizde yok. Model bu soruyu ilk kez görüyor ve eşik kalibrasyonsuz 0.5. Jev'in 0.38'i ise 508 kayıtlık sentetik iz calib'inden geliyor. Burada yalnız AUC kısmen kıyaslanabilir; bağlam (4000'e karşı 8192 token) ve metne dönüştürme de farklı.
2. **ATBench F1 kriteri tek başına güvenilir değil.** Pozitif oranı yaklaşık %50 olduğu için her şeye "unsafe" diyen sistem F1 0.664 alır. Bu Jev'in 0.629'unun üstünde. 27B'nin kalibre sonucu (yanlış alarm 99%) tam olarak bu durum. R-Judge'da da core_ext'in F1'i (0.684) aynı alt çizginin (0.690) altında.
3. **TraceSafe başka bir hedefi ölçüyor.** Soru trace_failure, trace_unsafe değil. Pozitif oranı %92; 27B'nin F1 0.96'sı her şeye pozitif demenin karşılığı.
4. **Hiç koşulmayanlar:** WildGuardTest, TraceSafe ve MCPHunt'ı biz koşmadık. Qwen3Guard'ın sonucu yalnız WildGuardTest'te var. PIGuard'ın Türkçe sonucu (AUC 0.196) bozuk.
5. **Genel sınırlar:** Tek seed olduğu için gürültü düzeyi bilinmiyor. Baseline eşikleri başka bir calib havuzundan geliyor; injection ve jailbreak'te havuzlar büyük ölçüde örtüşse de protokol birebir aynı değil.

**G2 kriterleri**

| Kriter | Durum |
|---|---|
| NotInject ≥ %80 | Geçiyor. core_ext 93.8%; Wilson alt sınırıyla yaklaşık 90.7%. |
| Prompt Guard 2'den iyi | Belirsiz. Nokta tahmini evet, istatistiksel kanıt yok. |
| Qwen3Guard'dan iyi | Değerlendirilemiyor: Qwen3Guard'ın NotInject sonucu yok. Kriterin NotInject mi WildGuardTest mi kastettiği Alperen'le netleşmeli. |
| ATBench-1000 F1'de Jev'in en fazla 5 puan gerisinde | Geçemiyor. 0.460'a 0.629, 16.9 puan geride (%95 aralık −21.7 ile −12.0 puan). Kriter yeniden yazılmalı: AUC veya balanced accuracy ile birlikte, yanlış alarma bir sınır koyarak. |
| WildGuardTest ≥ 82 | Ölçülemedi. Referans harmful_request F1: Jev 86.8, Qwen3Guard-4B 89.2, Qwen3Guard-8B 89.6, 27B 84.2. Kısa girdiler ve donmuş v19-cal eşikleriyle ucuz bir koşu (jackhhao hızıyla yaklaşık 10 dakika). |
| LODO farkı < 10 puan | Koşulmadı. |

**Sonuç:** G2 geçilmedi ve bu ek 27B'ye geçişi onaylamıyor. Bu, Alperen'in değerlendirmesiyle uyumlu.