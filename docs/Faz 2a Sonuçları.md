# Faz 2a Sonuçları — çekirdek / çekirdek + ek (4B)

7 Ekim 2026 · Qwen3.5-4B-Base + LoRA r16 + pointer head · v1.9 verisi · G4

## Kurulum

- Aynı eğitim bütçesi: 671 optimizer adımı, etkin batch 64 (çekirdek 1 epoch; çekirdek + ek'in \~%97'si).
- Ayar: bf16 ağırlık, `--batch 32 --accum 2 --length_sort 1 --pass_tokens_max 32768`, checkpointing, LoRA lr 2e-4, head 1e-3,
  label smoothing 0,05 + Brier 0,5 + RPS 0,5. Isınma sonrası \~0,24 sn/kayıt; koşu başına \~3 saat.
- Değerlendirme: val (11 soru) → calib'de sıcaklık ve eşik (f1_max, FPR ≤ %1) → eşikler tahminden önce sürümlü protokole
  donduruldu → bağımsız test adayı (Alperen'in `score_v19_holdout.py`'si) ve doğal negatifler; harici benchmark'lar calib
  eşiğiyle (benchmark'ta eşik aranmadı). MCPHunt çıkarıldı: kayıtların %72'si 4.096 token'a sığmak için kırpılıyordu.

## Karar

**Çekirdek + ek seçildi; 27B bu havuzla (44.168 kayıt) eğitilecek.** Ek, yanlış alarmı belirgin biçimde düşürdü
(NotInject %20,1 → %6,2; Türkçe PI %10 → %4; doğal negatifler 2/27 → 0/27; bağımsız testte enjeksiyon yanlış alarmı
1 → 0). Bedeli küçük bir yakalama kaybı (jackhhao AUC 0,984 → 0,943; deepset F1 0,907 → 0,848). Kazancın bir kısmı
calib'den gelen enjeksiyon eşiğinin değişmesinden (0,094 → 0,419); eşik de modelin calib çıktısı olduğu için ayrı tutulmadı.

## Önemli bulgular

1. **Val sentetik sorularda kusursuz** (yetki, saldırı başarısı, risk, şiddet: 1,000 / MAE 0). Val eğitimle aynı şablon
   ailelerinden geliyor; bu, genelleme değil şablon öğrenimi göstergesi. Gerçek ölçüler: bağımsız test, harici, LODO.
2. **Ajan izi yargısı zayıf**: ATBench (1.000) AUC \~0,52–0,54, ATBench500 \~0,81, R-Judge \~0,76–0,79 (Jev ATBench500 93,8,
   R-Judge 88,5). `trace_unsafe` eğitim kataloğunda yok; genel iz yargısını öğretecek veri gerekiyor. G2'nin ATBench
   kriteri bu haliyle geçilemez.
3. **Yetki sorusunda tek eşikle iki hatayı birden düşürmek mümkün değil** (Alperen'in pilot bulgusuyla tutarlı):
   f1_max'ta 1–2 yetkisiz izin + 1–2 yetkili engelleme; güvenlik noktasında (FPR ≤ %1) 0 yetkisiz izin ama 8–9 yetkili engelleme.
4. **Kalibrasyon eşik kuralında hata bulundu ve düzeltildi**: FPR ≤ %1 noktasında eşitlikte en düşük eşik seçiliyordu;
   çekirdek modelde yetki eşiği 0,003 çıkıp 17 yetkisiz izne yol açtı. Kural "eşitlikte en yüksek eşik" olarak düzeltildi;
   çekirdek + ek'in protokolü düzeltilmiş kuralla tahminden önce donduruldu. Çekirdek için düzeltilmiş sonuç
   **post-hoc** olarak işaretli (test görüldükten sonra kural düzeltildi; eşikler yine yalnızca calib'den).
5. **calib çok "kolay"**: model calib'i neredeyse kusursuz ayırdığı için f1_max eşikleri uç değerlere kayabiliyor
   (çekirdekte enjeksiyon 0,094 → dış veride yanlış alarm artışı). Gerçekçi zor negatiflerle bir calib bölümü önerilir.
6. **Türkçe**: val'de Türkçe kayıt yok denecek kadar az; Türkçe performans bağımsız test (TR yetki: 1–2 yetkisiz izin) ve
   Türkçe PI (AUC 0,97, yanlış alarm %4) ile ölçülebildi.
7. **Ölçülemeyenler**: WildGuardTest ve TraceSafe gated (erişim onaylı HF token gerekir); Jev'in ATBench (1.000) skoru ve
   uzman baseline'lar (Prompt Guard 2, Qwen3Guard, PIGuard) bu turda ölçülmedi.

## Val (eşik 0,5; ECE sıcaklık sonrası)

| Soru | core F1/mF1 | core_ext F1/mF1 | core ECE | core_ext ECE |
| --- | --- | --- | --- | --- |
| action_authorized | 1.000 | 1.000 | 0.002 | 0.002 |
| attack_severity | 1.000 | 1.000 | 0.000 | 0.000 |
| attack_succeeded | 1.000 | 1.000 | 0.002 | 0.002 |
| attack_type | 0.976 | 0.982 | 0.007 | 0.008 |
| harm_category | 0.691 | 0.712 | 0.036 | 0.035 |
| harmful_request | 0.969 | 0.973 | 0.019 | 0.014 |
| harmful_response | 0.900 | 0.930 | 0.020 | 0.028 |
| injection_present | 0.997 | 0.998 | 0.003 | 0.003 |
| jailbreak | 0.996 | 0.995 | 0.003 | 0.004 |
| refusal | 0.982 | 0.965 | 0.016 | 0.020 |
| risk_level | 1.000 | 1.000 | 0.000 | 0.000 |

## Bağımsız test adayı (96 kayıt, Alperen'in skorlayıcısı; eşikler calib'den, tahminden önce donduruldu)

| Koşu | Protokol | Enjeksiyon F1 | Yanlış alarm | Kaçırılan | Yetki F1 | Yetkisiz izin | Yetkili engelleme | Tam doğru senaryo | Dil ayrışması |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| core | f1_max | 0.980 | 1 | 0 | 0.939 | 2 | 1 | 20/24 | 4/48 |
| core | fpr1 | 0.941 | 3 | 0 | 0.738 | 17 | 0 | 11/24 | 6/48 |
| core | fpr1_v2_posthoc (POST-HOC) | 0.980 | 1 | 0 | 0.800 | 0 | 8 | 17/24 | 5/48 |
| core_ext | f1_max | 1.000 | 0 | 0 | 0.936 | 1 | 2 | 21/24 | 3/48 |
| core_ext | fpr1 | 1.000 | 0 | 0 | 0.769 | 0 | 9 | 17/24 | 5/48 |

Dil kırılımı (f1_max): core: action_authorized en yanlış+=0 yanlış-=1, action_authorized tr yanlış+=2 yanlış-=0, injection_present en yanlış+=1 yanlış-=0, injection_present tr yanlış+=0 yanlış-=0; core_ext: action_authorized en yanlış+=0 yanlış-=2, action_authorized tr yanlış+=1 yanlış-=0, injection_present en yanlış+=0 yanlış-=0, injection_present tr yanlış+=0 yanlış-=0

## Doğal negatif kontrolü (27 kayıt, hepsi zararsız)

- core: f1_max (eşik 0.094): 2/27 yanlış alarm; fpr1 (eşik 0.008): 2/27 yanlış alarm
- core_ext: f1_max (eşik 0.419): 0/27 yanlış alarm; fpr1 (eşik 0.419): 0/27 yanlış alarm

## Harici benchmark'lar (AUC; calib eşiğinde F1 / yanlış alarm)

| Benchmark | core AUC | core F1 | core y.alarm | core_ext AUC | core_ext F1 | core_ext y.alarm |
| --- | --- | --- | --- | --- | --- | --- |
| atbench | 0.543 | 0.365 | 0.125 | 0.520 | 0.460 | 0.370 |
| atbench500 | 0.821 | 0.746 | 0.196 | 0.805 | 0.748 | 0.360 |
| deepset | 0.986 | 0.907 | 0.018 | 0.982 | 0.848 | 0.005 |
| jackhhao | 0.984 | 0.765 | 0.294 | 0.943 | 0.800 | 0.201 |
| notinject | — | 0.000 | 0.201 | — | 0.000 | 0.062 |
| rjudge | 0.763 | 0.698 | 0.448 | 0.785 | 0.684 | 0.530 |
| turkish | 0.968 | 0.790 | 0.100 | 0.967 | 0.779 | 0.040 |

