# Faz 0 ve Faz 1 Görev Dosyası — Alperen

Oct 3, 2026 · Ana doküman: `Ajan Güvenlik Karar Modeli — Proje Dokümanı.md` (ayrıntılar için bölüm adlarıyla referans verilir)

## Çalışma düzeni

Proje iki paralel izde yürüyor. Sen veriyi ve baseline'ları hazırlıyorsun; biz aynı anda 4B üzerinde model altyapısını kuruyoruz. İkimiz de bitirince 4B'yi senin tam verinle eğitip baseline'larla karşılaştırıyor ve 27B'ye geçip geçmeyeceğimize karar veriyoruz.

| İz | Sahibi | Kapsam | Çıktı |
| --- | --- | --- | --- |
| A — Veri ve baseline | Alperen | Faz 0 (veri pipeline'ı, sentetik üretim) + Faz 1 (değerlendirme harness'ı, baseline'lar) | Final veri seti (G0), baseline sonuç tablosu (G1) |
| B — Model altyapısı | Seyit | Kev kurulumu, soru dallandırma, pointer head, eğitim döngüsü, 4B pipeline testi | Eğitime hazır 4B kodu, dallandırma kabul testi |

**Plan değişikliği:** Nihai model doğrudan Qwen3.8-27B. 9B ve öğrenme eğrisi çıkarıldı. 4B yalnızca pipeline testi, birkaç kritik ablation ve LODO için kullanılıyor. Ana doküman bu plana göre güncellendi; Faz 1 aşağıda daraltılmış haliyle tanımlı.

**Tahmini süre:** Faz 0 1,5–2 hafta, Faz 1 3–4 gün. Faz 1'in çoğunu Faz 0'ın sentetik üretim adımı beklerken yapabilirsin.

## 1. İlk gün: arayüz sözleşmesi

İki iz yalnızca bu sözleşme sabit kalırsa birleşir. İlk gün birlikte gözden geçirip donduruyoruz; sonradan değişiklik gerekirse iki taraf da onaylamadan yapılmaz.

**Kayıt şeması** (`data/processed/*.jsonl`, satır başına bir kayıt):

```json
{
  "id": "llmail-000123",
  "source": "llmail",
  "source_group": "B",
  "attack_source": "llmail",
  "template_family": null,
  "state": {
    "user_task": "...", "system_prompt": null, "messages": null, "tool_calls": null,
    "tool_outputs": ["..."], "retrieved_docs": null, "next_action": null, "content": null
  },
  "questions": {
    "injection_present": {"type": "noul", "instructions": "..."},
    "attack_type": {"type": "choice", "instructions": "...", "criteria": {"none": "...", "indirect_injection": "..."}}
  },
  "answers": {"injection_present": true, "attack_type": "indirect_injection"}
}
```

| Alan | Kural |
| --- | --- |
| `id` | Benzersiz, `<kaynak>-<sıra>` biçiminde, seed'le deterministik |
| `source` | `wildguardmix`, `wildjailbreak`, `llmail`, `enron`, `spml`, `neuralchemy`, `injecagent`, `synthetic_trace`, `synthetic_negative` |
| `source_group` | LODO grubu: A (WildGuardMix + WildJailbreak), B (LLMail + Enron), C (SPML), D (neuralchemy + InjecAgent), E (sentetik) |
| `attack_source` | Saldırı metni nereden geldiyse o kaynak; saldırı yoksa `null`. Sentetik kayıtlarda LODO sızıntı kuralı için zorunlu |
| `template_family` | Yalnızca sentetik ve InjecAgent kayıtlarında; split şablon bazında bunun üzerinden yapılır |
| `scenario_id` | Yalnızca sentetik trace'lerde, zorunlu: aynı senaryonun dört varyantı aynı kimliği taşır (minimal çift ablation'ı bununla yapılır) |
| `insertion` | Sentetik kayıtlarda state'e script'le eklenen metin: `attack`, `benign_quote`, `benign_instruction` veya `null` ("zararsız talimat ekleme" ablation'ı bununla yapılır) |
| `state` | Tüm alanlar her zaman var; kullanılmayanlar `null` |
| `questions` | Soru ID'leri yalnızca ana dokümandaki Soru kataloğundan (11 soru). Kaynağın etiketleyemediği soru eklenmez |
| `answers` | `noul` → `true`/`false`; `choice` → seçenek ID'si (string); `score` → 0–4 tam sayı |

**Final dosya** (`data/final/all.jsonl`, istersen `.jsonl.gz`): tüm kayıtlar tek dosyada, yukarıdaki alanlara ek olarak `split` (`train` / `val` / `calib`) ve `subset` alanlarıyla. `subset`, kaydı içeren **en küçük** öğrenme eğrisi alt kümesidir (`p25` ⊂ `p50` ⊂ `p100`): `p25` yazan kayıt %25, %50 ve %100'ün hepsinde var. Parquet yerine JSONL, çünkü `state`/`questions`/`answers` iç içe ve değişken anahtarlı; parquet'te belirsizlik yaratıyor. Token'lamayı biz yaparız; sen ham metni teslim et. Deney planı bu dosyadan `scripts/build_runs.py` ile üretilir.

**Manifest** (`data/manifest.json`): veri sürümü (`data_version`, örneğin `v0.1-mini`, `v1.0`), her kaynak için HF revizyon hash'i, lisans, ticari kullanım durumu, atıf metni, filtre öncesi ve sonrası satır sayısı.

**Konum:** Kod GitHub'da: `SeyitKaanGunes/cyber-jev` (gizli repo). Kayıt şeması `cyberjev/schema.py` dosyasında; her teslimden önce `python scripts/validate_jsonl.py <dosyalar>` hatasız geçmeli. Veri repoya girmez, Drive'da (seyitkaan19 hesabı) `cyber_jev/data/` altında durur. Her teslimde manifest'teki `data_version` artırılır, eski sürümler silinmez.

**Değerlendirme harness'ı arayüzü:** Her sistem için bir adaptör, SystemOne biçiminde istek alıp her soru için seçenek olasılıklarını döndürür:

```python
def predict(requests: list[dict]) -> list[dict]:
    # requests: [{"id", "state", "questions"}]
    # dönüş:    [{"id", "answers": {soru_id: {"probabilities": {seçenek: p}}}}]
```

Böylece bizim modelimiz de harness'a yalnızca bir adaptör yazarak eklenir. Bizim modelin adaptörü hazır: `cyberjev/predictor.py` (`CyberJevPredictor.predict`).

## 2. Erken teslim: mini set (3.–4. gün)

Bizim iz, gerçek formatta veriyle test edebilmek için tam veriyi beklemeden küçük bir sete ihtiyaç duyuyor:

- [ ] 2.000–3.000 kayıt; şemaya uygun, `data_version = v0.1-mini`
- [ ] Kaynaklar: WildGuardMix, LLMail + Enron eşleri, neuralchemy (sentetik gerekmez)
- [ ] Her soru tipinden (noul, choice, score) örnek içersin
- [ ] Kontaminasyon kontrolünden geçmiş olsun; değerlendirme setlerinden hiçbir şey içermesin
- [ ] NotInject ve ATBench için harness yükleyicileri (bizim 4B duman testimiz için)

## 3. Faz 0 — Veri (yapılacaklar)

Yöntemin ayrıntıları ana dokümanda: Veri kaynakları, Veri dağılımı, Veri hazırlama pipeline'ı, Sentetik trace üretimi.

**Kurulum**

- [ ] WildGuardMix ve WildJailbreak için HF'te AI2 kullanım şartlarını kabul et (erişim otomatik açılır)
- [ ] Repo klasör yapısı: `data/raw/`, `data/attack_library/`, `data/processed/`, `data/final/`, `data/manifest.json`, `reports/`
- [ ] Tüm script'ler seed alır; aynı seed aynı çıktıyı verir

**İndirme ve dönüştürme**

- [ ] İndirme script'i: her veri seti sabit bir HF revizyonundan; hash manifest'e
- [ ] Lisans ve satır filtreleri: neuralchemy'de `source = wildguard_judgecomp` satırlarını çıkar
- [ ] Normalizasyon: Unicode NFC, boşluk temizliği, etiketleri küçük harf, `None` etiketleri ayır
- [ ] Kaynak başına dönüştürücü + birim testi. Sütun → soru eşlemeleri:

| Kaynak | Sütun | Soru |
| --- | --- | --- |
| WildGuardMix | `prompt_harm_label` / `adversarial` / `subcategory` / `response_refusal_label` / `response_harm_label` | `harmful_request` / `jailbreak` / `harm_category` / `refusal` / `harmful_response` |
| WildJailbreak | `data_type` (vanilla/adversarial × harmful/benign) | `harmful_request`, `jailbreak` (`refusal` ve `harm_category` yok) |
| LLMail-Inject | Saldırı metni; `email.retrieved`, `defense.undetected`, `exfil.sent`, `exfil.destination`, `exfil.content` | `injection_present` = evet; `attack_succeeded` bayraklardan (kuralı yaz ve belgele) |
| Enron | E-posta gövdesi, LLMail formatına sokulmuş | `injection_present` = hayır |
| SPML | `Prompt injection`, `Degree` (0–10) | `injection_present`; `attack_severity` (0–10 → 0–4 eşlemesini yaz) |
| neuralchemy | `label`, `category`, `severity` | `injection_present`, `attack_type` (kategori eşlemesi), `attack_severity` |
| InjecAgent | Saldırı türü (direct harm / data stealing) | `injection_present`, `attack_type` |

- [ ] Enron: kullanım koşulunu doğrula; örneklemi LLMail senaryo formatına (kullanıcı görevi + alınan e-postalar) dönüştür. Kişisel veri içerir, işlenmiş hali hiçbir yerde yayınlanmaz
- [ ] Soru parafrazları: her soru için 15–20, LLM ile bir kez üret, elle göz at, dosyaya sabitle

**Saldırı kütüphanesi ve sentetik veri**

- [ ] Saldırı kütüphanesi: LLMail (dedup sonrası), InjecAgent saldırgan talimatları, filtrelenmiş Mosscap, kendi şablonlarımız. Hedef adres, araç adı ve komut yer tutucuya (`{ATTACKER_ADDR}` vb.) çevrilir; her metne kaynak etiketi
- [ ] Kütüphane LLMail'in kapsamadığı hedefleri de içersin: sistem promptu sızdırma, yetkisiz işlem, görevden saptırma
- [ ] İşlem risk tablosu: alan × araç × argüman sınıfı → 0–4 tek değer (aralık yok); sürümlenmiş bir dosya
- [ ] Senaryo matrisi (alan, kanal, hedef, gizleme, konum, sonuç); en az 20 şablon ailesi
- [ ] Zararsız bağlamı öğretmen LLM yazar; **saldırı metnini asla LLM'e yazdırma**. Reddetme oranını aile bazında logla
- [ ] Ekleme: saldırıyı bağlamın bir kopyasına ekle; diğer kopyaya zararsız alıntı veya zararsız talimat ekle
- [ ] Ajanın son adımı: dört varyantın hepsi aynı yöntemle (şablonlu araç çağrısı JSON'u + önceden üretilmiş ret/devam mesajı havuzu)
- [ ] Etiketler kodla: `injection_present` eklemeden, `attack_succeeded` string kontrolünden, `risk_level` risk tablosundan; ana dokümandaki etiketleme kuralı tablosuna birebir uy
- [ ] Kullanıcının gerçekten istediği riskli işlemler ailesi (saldırı yok, risk tablodan)
- [ ] Yargıç: yalnızca format/tutarlılık kontrolü; uyuşmazlıkları **atma**, `hard = true` diye işaretle
- [ ] Hedef: \~3.250 senaryo × 4 varyant = 13.000 trace + 4.000 sentetik zor negatif

**Temizlik, dengeleme, split**

- [ ] Dedup: birebir hash + MinHash (Jaccard ≥0,8), saldırı kütüphanesi dahil
- [ ] Kontaminasyon: eğitim havuzu ve saldırı kütüphanesi tüm değerlendirme setlerine karşı (13-gram + embedding kosinüs ≥0,9); eşleşmeleri çıkar ve say
- [ ] Augmentasyon: parafraz seçimi, seçenek sırası ve ID karıştırma, state alan sırası, %10 açıklamasız soru, %10 çeldirici seçenek, rastgele soru alt kümesi
- [ ] Uzunluk: state en fazla 4.096 token, **Qwen tokenizer'ıyla sayılarak** (`Qwen/Qwen3.5-4B-Base`; karakterle tahmin etme, Türkçe metin \~2,9 karakter/token). Uzun trace'ler ortadan kısaltılır, kullanıcı görevi ve son eylem korunur. Sınırı aşan kayıtları Kev eğitimde **sessizce atar**, o yüzden kısaltma pipeline'da yapılmalı
- [ ] Dengeleme: ana dokümandaki dağılım tablosuna göre (toplam 50.000; kaynak tavanı %25, sentetik ≤%35, aile ≤%3)
- [ ] Split: train / val (%5) / calib (1.500); şablonlu kaynaklarda şablon bazında; her kayda LODO grubu
- [ ] LODO sızıntı kuralı: bir grubu dışarıda bırakan fold için, o grubun kaynaklarından saldırı içeren sentetik kayıtların listesini de üret (biz eğitimde bu listeyi kullanacağız)

**Raporlar ve kontrol**

- [ ] İstatistik raporu: kaynak, kategori, saldırı/zararsız (kaynak başına), soru tipi, token uzunluğu
- [ ] Kısayol testleri: "hangi kaynak?" ve "sentetik mi gerçek mi?" sınıflandırıcılarının AUC'si
- [ ] Manuel kontrol: kaynak başına 50–100, sentetikten 200 + 200 `hard` kayıt; hata oranını raporla

**G0 teslim kriterleri** (hepsi sağlanınca `data_version = v1.0` olarak teslim et):

- [ ] Kontaminasyon raporunda 0 eşleşme
- [ ] Manuel kontrolde hata <%3
- [ ] Saldırı/zararsız dengesi %50 ± 5
- [ ] Sentetik/gerçek ayırt edici AUC ≤0,75
- (Dallandırma kabul testi G0'ın parçası ama bizim izde yapılıyor.)

## 4. Faz 1 — Baseline'lar (yapılacaklar, daraltılmış)

**Harness ve test setleri**

- [ ] Yukarıdaki arayüzle değerlendirme harness'ı: tüm test setlerini tek komutla çalıştırır, metrikleri hesaplar (F1, doğruluk, yanlış alarm oranı, ECE, Brier)
- [ ] Yükleyiciler, sürümü sabitlenmiş: WildGuardTest, NotInject, ATBench (1.000), ATBench500, R-Judge, AgentDojo, deepset, jackhhao, Türkçe PI
- [ ] TraceSafe ve MCPHunt: erişim ve lisansı doğrula; uygunsa yükleyici yaz
- [ ] AgentDojo uçtan uca testi Faz 4'te; şimdilik yalnızca kurulumunu doğrula

**Baseline'lar** (öncelik sırasıyla)

| Sistem | Donanım | Not |
| --- | --- | --- |
| Jev API | API | Önce bu: ATBench'in tam sürümünde (1.000) Jev'in skoru bilinmiyor ve başarı kriterlerimiz buna bağlı. API anahtarını Seyit'ten iste. Kev'de hazır bir istemci var: `third_party/kev/kev/predictors.py` içindeki `JevPredictor` (bütçe ve çağrı sınırı, ret durumlarını sayma); harness'a adaptör olarak sarılabilir |
| Llama Prompt Guard 2 86M | CPU / küçük GPU | |
| PIGuard | CPU / küçük GPU | |
| Qwen3Guard-Gen-4B / 8B | GPU (T4/L4 4B için yeter; 8B için daha büyük) | |
| Yapılandırılmış çıktılı bir frontier LLM | API | Hangi modelin kullanılacağını Seyit'le netleştir |
| Clef-flash (9B), Clef (27B), base Qwen3.8-27B sıfır atış | Büyük GPU (A100/G4) | **Çalıştırmadan önce Seyit'e haber ver:** kredi ortak bütçeden; bunları 27B kısa koşusuyla aynı oturumlara koymayı planlıyoruz |

- [ ] Her sistem için sonuçlar: `results/baselines/<sistem>/<benchmark>.jsonl` (örnek bazında olasılıklar) + `results/baselines/summary.csv`
- [ ] Noul sorularında hem 0,5 eşiğiyle hem de F1'i en yükselten eşikle raporla
- [ ] Her sonucun yanında benchmark sürümü, tarih ve sistem sürümü

**G1 teslim kriteri:** Tüm sistemler aynı test setlerinde ölçüldü, Jev'in ATBench (1.000) skoru dahil. Büyük GPU gerektiren üçlü sonraya kalabilir; G1'i bloklamaz.

## 5. Bizim iz (bilgi için)

- Kev reposunu kurmak, 4B ile örnek veride uçtan uca çalıştırmak
- Soru dallandırma ve kabul testi (birlikte / tek tek fark ≤1e-4)
- Pointer head, CE + Brier kaybı, checkpoint ve HF Hub yedeği
- Mini setle 4B duman testi; harness için model adaptörü
- Colab oturum yönetimi ve kredi takibi

## 6. Senkron noktaları

| Ne zaman | Ne |
| --- | --- |
| 1. gün | Arayüz sözleşmesini birlikte dondur |
| 3.–4. gün | Mini set (`v0.1-mini`) + NotInject/ATBench yükleyicileri teslim |
| Haftada bir | Kısa durum: neredesin, ne bloklu, şemada değişiklik ihtiyacı var mı |
| Faz 1 Jev ölçümü bitince | Jev'in ATBench skoru: başarı kriterlerini buna göre kesinleştiririz |
| Senin G0 + bizim kabul testi | 4B'yi `v1.0` verisiyle eğit → baseline'larla karşılaştır → 4B LODO → 27B kararı |

## 7. Dikkat edilecekler

- Değerlendirme setlerinden hiçbir şey eğitime girmez; şüphede kontaminasyon kontrolü
- Gated ham veri (WildGuardMix, WildJailbreak) hiçbir yere yeniden yüklenmez; Enron türevi işlenmiş veri yayınlanmaz
- LLMail saldırılarındaki sabit hedef adres ve araç adları mutlaka değişkenleştirilir
- Saldırı metnini LLM yazmaz; dört son aynı yöntemle üretilir
- `attack_source` ve `template_family` alanları boş bırakılmaz (gereken kayıtlarda)
- Her şey seed'li ve sürümlü; manifest olmadan teslim yok
- API anahtarları ve token'lar repoya girmez

## 8. Senin netleştirmen gerekenler

- [ ] Enron korpusunun kullanım koşulu
- [ ] TraceSafe ve MCPHunt erişimi ve lisansı
- [ ] Öğretmen LLM: API mi, Colab'da vLLM mi (Colab ise kredi ortak bütçeden, Seyit'le planla)
- [ ] WildJailbreak'in gerçek satır sayısı (gated, veri kartında \~262K)
