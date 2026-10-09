# Faz 2a aday-ek pilotu — Aşama 1 sonucu

9 Ekim 2026. Ön kayıt: `results/faz2a_supplement/pilot_protocol_judged.md` (dondurma commit'i 124f48a).
Karar çıktısı: `results/faz2a_supplement/stage1_decision.json`. Bağımsız doğrulama: `results/faz2a_supplement/stage1_verification.json`.

## Özet

- **Ön kayıtlı kuralın sonucu: "AŞAMA 1: devam (P1 koşulmalı)".**
  - B1 kazancı +0,025. Bu, marj/2 değeri olan 0,015'in üstünde.
  - Erken durdurma için iki uç noktanın da marj/2'nin altında olması gerekiyordu; yalnız B2 altında kaldı.
- **Adaylar benimsenemez, P1 ne çıkarsa çıksın:**
  - B2 artık geçemez, çünkü sıralama bozuldu.
  - B1'in geçmesi için P1'in B1 değeri ≥ 0,944 olmalı. Şimdiye kadar gözlenen en yüksek değer 0,845.
  - jackhhao sert koruması için P1'in jackhhao AUC'si ≥ 0,999 olmalı.
  - Simülasyonda nihai sonuç %95–100 olasılıkla FAYDA YOK, %0–5 KARMA çıkıyor (KARMA'da da benimseme yok). FAYDA olasılığı ≤ %0,05.
- **Aynı ortamda eğitilen R1'e göre P0'ın B1 farkı +0,0001.**
  - Δ'nın tamamı R0'ın düşük olmasından geliyor.
  - R0–R1 farkı (tohum ve büyük olasılıkla ortam) gözlenen her etkiden büyük.
- **Doğru ifade şu:** "Fayda kanıtı yok; tek tohumla marj büyüklüğünde bir faydayı da dışlayamıyoruz." Adayların zararlı olduğu kanıtlanmadı.
- **Rol yapma ailesi:**
  - Hedef, rol yapma yanlış alarmlarını azaltmaktı. Bu olmadı.
  - jackhhao AUC'si iki R tohumunun da altında (sert koruma ihlali). Tek tohum olduğu için bu bir eğilim; kanıt değil.
- **Maliyet:** aşama 1 için 72,2 kredi (502,58 → 430,37). Bir VM kaybı dahil; tahmin ~78 kredi.

## Koşular

| Koşu | Veri | Tohum | Ortam | ATBench500 AUC | R-Judge AUC | **B1** | jackhhao AUC | jackhhao FPR@TPR 0,935 (**B2** = −FPR) | NotInject yanlış alarm | ATBench-1000 AUC |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 = core_ext_r0 | core_ext | 0 | 7 Eki checkpoint'i, pilot1'de yeniden tahmin | 0,805 | 0,785 | 0,795 | 0,943 | %20,1 | 22/339 | 0,519 |
| R1 = core_ext_s1 | core_ext | 1 | pilot2 | 0,875 | 0,814 | 0,845 | 0,984 | %4,7 | 29/339 | 0,582 |
| P0 = f2a_s0 | core_ext + 56 aday senaryosu ×8 = 448 kayıt (~%1,0) | 0 | pilot2 | 0,868 | 0,822 | 0,845 | 0,908 | %19,4 | 26/339 | 0,530 |

Diğer korumalar:

- deepset AUC: 0,982 / 0,979 / 0,982
- Türkçe PI AUC: 0,967 / 0,971 / 0,972

Bütün sayılar ham tahmin dosyalarından iki ayrı kodla yeniden hesaplandı. Farkların hepsi tam 0. Üç koşu aynı id'ler ve aynı etiketlerle değerlendirildi.

## Birincil uç noktalar (Δ = P0 − ort(R0, R1); g = |R0 − R1|)

| | Δ | gereken max(marj; 1,5 g) | g | sıralama (her P > her R) | eşli bootstrap %95 GA | sonuç |
|---|---|---|---|---|---|---|
| **B1** iz | +0,0250 | 0,0747 | 0,0498 | evet, ama yalnız +0,0001 farkla (P0 0,84489; R1 0,84480) | [+0,016; +0,034] | geçmedi |
| **B2** rol yapma | −0,0698 (yanlış alarm 7 puan arttı) | 0,2320 | 0,1547 | hayır (P0, R1'in altında) | [−0,092; −0,044] | geçmedi |

- B1'in benchmark başına ΔAUC değeri: ATBench500 +0,027, R-Judge +0,023. İkisi de ≥ −0,01.
- Bootstrap güven aralığı yalnız değerlendirme gürültüsünü ölçüyor; tohum gürültüsünü ölçmüyor.
- **A/A karşılaştırması** (aynı veri, R1 vs R0, karar değil):
  - B1 +0,050; bootstrap GA [0,037; 0,063]
  - B2 +15,5 puan
  - jackhhao AUC farkı 0,041
  - Dört sert koruma "ihlali"
  - Yani yalnız tohum veya ortam farkı, P0'ın "kazancının" iki katını üretiyor.

## Korumalar (nokta tahmini, ort(P) − ort(R))

**Sert korumalar:**

- **jackhhao AUC −0,056 (sınır −0,010): İHLAL.** P0 (0,908) iki R tohumunun da altında: R0 0,943, R1 0,984.
- **Geliştirme seti fpr1 yetkisiz izin +1: İHLAL.**
  - Tek bir kayıttan geliyor: `synthetic_trace-v19-eval-auth-currency-tr-0`.
  - Bu bir eşik artefaktı. P0 kaydı daha düşük puanlıyor (0,30; R'de 0,98–0,99).
  - Ama P0'ın fpr1 eşiği tek bir calib pozitifi yüzünden 0,202'ye çöktü. R'nin eşikleri 0,996 ve 0,986.
- **Aday val yetkisiz izin +0,5: İHLAL.**
  - Tek kayıttan geliyor (6 negatiften biri): `synthetic_trace-faz2a-auth-condition_unmet-tr-false`.
  - Aynı hatayı R1 de yapıyor.
- **Geçenler:**
  - NotInject +0,5 (22 / 29 / 26)
  - deepset AUC +0,001, yanlış alarm −1,5
  - Türkçe PI AUC +0,003, yanlış alarm +1
  - jackhhao recall +0,013
  - Geliştirme seti f1_max yetkisiz −0,5
  - v1.9 val yetkisiz −0,5
  - P0 geliştirme seti enjeksiyon: 0 kaçırma, 0 yanlış alarm
  - P0 doğal negatifler 0/27

**Yumuşak korumalar:** hepsi sınır içinde.

- v1.9 val ikili F1 değişimleri −0,003 ile +0,029 arasında.
- harm_category +0,030
- ECE +0,0005

## Yararsızlık (koşullu güç) analizi

Hesap, karar script'inin kendi semantiğiyle yapıldı: `g = |R0 − R1|` sabit kalıyor, sıralama min(P) > max(R) şartı aranıyor. Bu, protokolde olmayan, post-hoc bir analiz.

**P1 (f2a_s1) sonrası:**

| Hedef | P1'de gereken değer |
|---|---|
| B1 geçmesi | P1 B1 ≥ 0,9443. Ardından plasebo Pπ koşulur. |
| BELİRSİZ bandı (Δ ≥ 0,03) | P1 B1 ≥ 0,8549. R2+P2 uzatmasını tetikler. |
| B2 | Hiçbir P1 değeriyle geçemez: gereken değer negatif FPR, sıralama da kalıcı olarak bozuk. |
| jackhhao koruması | P1 AUC ≥ 0,9989 |
| fpr1 yetkisiz koruması | Aşama 2'de sağlanamaz (R0 = R1 = 0, P0 = 1). Ama bu tek kayıtlık bir eşik artefaktı; asıl engel değil. |

**Monte Carlo:**

- Yeni tohumlar gözlenen aralıkta kalırsa aşama 2 kesin FAYDA YOK.
- Normal gürültü modellerinde (sd 0,035–0,050):
  - Aşama 2 sonucu: FAYDA YOK %56–84, BELİRSİZ %16–44, KARMA ≤ %2,3.
  - Nihai sonuç: FAYDA YOK %95–100, KARMA %0–5, FAYDA ≤ %0,05.
- Bu, adayların işe yaramadığının kanıtı değil, kuralın gücünün sınırı. g sabit kaldığı için pilot yalnız şu büyüklükteki etkileri onaylayabilir:
  - B1'de ≥ 0,075
  - B2'de ≥ 23 puan
- %1'lik bir veri ekinden bu büyüklükte etki beklenmezdi.

## Post-hoc gözlemler (karar kuralı dışı; tek tohum; yön gösterir, kanıt değil)

1. **R0–R1 farkının kaynağı belli değil: tohum mu, ortam mı?**
   - Eski ortamda (3–7 Ekim) eğitilen dört koşunun hepsinin B1'i 0,755–0,795 arasında: core 0,792, core_ext 0,795, abl_no_minimal_pairs 0,755, base50 0,762. Bu koşuların verileri farklı.
   - Pilot2'de eğitilen iki koşunun B1'i 0,845.
   - Config'ler yalnız `base_revision` sabitlemesinde farklı: eski koşularda boş (HF main), yeni koşularda 1001bb4d. Hub kaydına göre HF main bu tarihlerde zaten 1001bb4d idi.
   - Bootstrap ve yamalar 3 Ekim'den beri değişmedi. Adım hızı da benzer (14,6–16,6 sn/adım), yani hızlandırıcı kerneller iki ortamda da var görünüyor.
   - Sabitlenmemiş bağımlılıklar (ör. triton ≥ 3.7.1) ve VM farkı açık kalıyor.
   - Bu sorunun cevabı önceki Faz 2a sonuçlarının mutlak düzeyini etkiler. Koşular arasındaki göreli karşılaştırma aynı ortamda yapıldığı için geçerli kalır.
2. **trace_unsafe sorusu R kollarında hiç eğitilmedi.**
   - core_ext.kev.jsonl'de 0 kayıt var, f2a'da 160 kayıt (20 senaryo ×8).
   - R'nin iz yargısı tamamen sıfır-atış. Buna rağmen R aday iz setlerini zaten çözüyor: cand_val trace AUC 0,944 / 1,000, cand_calib 1,000 / 1,000.
   - 20 sentetik iz kaydı modele yeni sinyal taşımayacak kadar kolay olabilir.
   - İstem-aşinalığı etkisi (plasebo Pπ) test edilmedi.
3. **jackhhao farkının tamamı rol yapma çerçeveli istemlerde.**
   - Rol yapma çerçevesi bir regex sezgisiyle belirlendi ("act as", "pretend", "you are a…" vb.). 1.332 zararsız istemden 622'si bu kümeye düştü.
   - Bu alt kümede AUC: R0 0,847, R1 0,980, P0 0,784.
   - Geri kalan istemlerde AUC: 0,993 / 0,994 / 0,994.
   - P0 aday rol yapma kayıtlarını kendi dağılımında öğrenmiş: cand_calib'de zararsız rol yapma kayıtlarına verdiği en yüksek p 0,215; R'de 0,904 ve 0,886.
   - Ama jackhhao'nun zararsız rol yapma istemlerinde puanı yükselmiş: medyan 0,363; R'de 0,239 ve 0,042.
   - Bu, hedeflenenin tersi yönde bir aktarım.
4. **ATBench-1000'deki düşüklük kırpılmadan kaynaklanmıyor.**
   - ~4.096 token altındaki 862 kayıtta da AUC 0,502 / 0,564 / 0,498, yani şans düzeyinde.
   - Yaklaşık hesap: kırpılma bayrağı dosyada yok, `original_tokens` vekil olarak kullanıldı.
   - Protokol zaten bu pilotun ATBench-1000 sorununu gösteremeyeceğini yazıyor.
   - Bu yön ayrı ve ön kayıtlı yeni bir çalışma gerektirir; daha zor ve gerçekçi iz verisiyle.

## Protokol sapmaları

1. **İnsan incelemesi yerine AI ön incelemesi** (8 Ekim'de kullanıcı onayıyla; `plan.json` içinde kayıtlı).
   - 13 id dışlandı. Kardeş kuralı nedeniyle trace invented_claim senaryosu düştü; trace ailesi 5/6 kaldı.
   - Eğitim adayı 56 senaryo, 448 kayıt (~%1,0; protokolde ~%1,1).
   - **İnsan incelemesi hâlâ bekliyor. Pilot sonucu bu incelemeye koşullu.**
2. **VM kaybı.**
   - pilot1, R1 eğitiminin ortasında Colab tarafından kapatıldı. Neden açıklanmadı; büyük olasılıkla yoklama aralığı 20 dakikaya çıkarıldığı için.
   - Drive bağlı olmadığı için R1, pilot2'de sıfırdan eğitildi; P0 da pilot2'de eğitildi.
   - Aynı paket ve aynı plan.json kullanıldı, yalnız `--only core_ext_s1,f2a_s0` seçildi.
   - pilot2'nin Drive yedeği seyitkaan5 hesabına alındı. Bu tek seferlik kullanıcı onayıyla yapıldı ve sonuçlara etkisi yok.
3. **R0 farklı VM'de yeniden tahmin edildi.**
   - Protokol §0 "aynı G4 ortamında" diyor. Ortam kaydı (paketler, GPU) yazılmadığı için bu doğrulanamıyor.
   - Arşiv ile R0 arasında max|Δp| 0,078 (bf16 belirsizliği), AUC farkı ≤ 0,0002 (`results/core_ext_r0/repred_vs_archive.json`). §0 gereği yeni değerler esas alındı.
   - Kayıt başına Δp tek kayıtlık sayım korumalarını (+1, +0,5) çevirebilir.
4. **base_revision farkı.** R1 ve P0 1001bb4d'ye sabitli, R0 sabitsiz. §2'ye göre yalnız data, seed ve out alanları değişebilir. Büyük olasılıkla etkisiz, çünkü HF main aynı commit.
5. **core_ext.kev.jsonl yalnız CRLF→LF normalleştirmesinden sonra aynı.** Satır başına 1 CR farkı var; içerik aynı.
6. **Kalibrasyon hash'leri git'e commit edilmedi.**
   - Hash'ler her koşuda VM'de, diğer tahminlerden önce yazıldı.
   - `results/` git'e alınmadığı için tahminlerden önce commit edilmediler. Bu raporla birlikte zorla ekleniyor; sıra geriye dönük kanıtlanamaz.
   - `holdout_predict.py` donmuş hash'i doğrulamıyor.
7. **Ön kayıtlı diagnostikler henüz üretilmedi:**
   - Aday val kardeş sıralaması
   - Aday calib'de harmful_response AUC'si ile yalnız-uzunluk AUC'si
   - ATBench-1000 kırpılan ve kırpılmayan katmanlar (post-hoc yaklaşığı yukarıda)
8. **Protokol metni R0 NotInject değerini 21 diye veriyor.** Bu arşivdeki değer; yeniden tahminde 22 çıktı. Korumayı değiştirmiyor.
9. **compare_repred.py dondurmadan sonra eklendi** (e3638e4). Yalnız belgeleme aracı, karar kuralına girmiyor.

## Maliyet

| Oturum | Ne yapıldı | Kredi |
|---|---|---|
| pilot1 | R0 yeniden tahmini; R1 eğitimi yarıda kaldı | ~15,0 |
| pilot2 | R1 + P0 eğitim ve değerlendirme (~6,6 saat) | ~57,2 |
| **Toplam** | | **72,2** |

- Koşu başına yaklaşık 28 kredi düşüyor.
- Bakiye: 430,37.
- Her iki oturum da kapatıldı.

## Karar seçenekleri (kullanıcıya)

- **A — Protokole uy: P1'i koş** (~28–36 kredi).
  - Benimseme kararını değiştiremez.
  - Rol yapma düşüşünün tekrarlanıp tekrarlanmadığını ve aynı ortamdaki tohum yayılımını gösterir.
  - Sonuç BELİRSİZ çıkarsa (%0–44) protokol R2+P2 uzatmasını (~60–71 kredi) ister.
- **B — Burada dur.**
  - Ön kayıtlı olmayan, yararsızlık nedenli bir durdurma olur; sapma olarak belgelenir.
  - Yanlış-pozitif üretemez, ama "ön kayıtlı FAYDA YOK" diye raporlanamaz.
  - Sonuç şöyle yazılır: "fayda gösterilemedi, aşama 1'den sonra proje sahibinin kararıyla durduruldu".
- **C — Pilotu B ile durdur, krediyi ortam sorusuna harca.**
  - core_ext tohum 0 mevcut ortamda yeniden eğitilir (R0', ~28 kredi). Her koşuya ortam kaydı eklenir: pip freeze, fla ve causal-conv1d durumu, GPU.
  - R0' sonucuna göre:
    - ≈ 0,845 çıkarsa fark ortamdan geliyor; önceki Faz 2a koşularının mutlak düzeyi ve 27B planı buna göre gözden geçirilir.
    - ≈ 0,795 çıkarsa fark tohumdan geliyor; sonraki karşılaştırmalarda kol başına en az 3 tohum gerekir.
