# cyber_jev — Ajan Güvenlik Karar Modeli

LLM ajanlarına giren içeriği ve ajanın işlemlerini değerlendiren, kalibre olasılıklar döndüren karar modeli. Tasarım ve plan: [`docs/Ajan Güvenlik Karar Modeli — Proje Dokümanı.md`](docs/). Veri ve baseline işleri: [`docs/Alperen — Faz 0 ve Faz 1 Görev Dosyası.md`](docs/).

Model tarafı [Kev](https://github.com/jaredpalmer/kev) (Apache-2.0) üzerine kurulu: dondurulmuş Qwen3.5/3.8 + LoRA + pointer head, state bir kez işlenip her soru önbellekten dallandırılır (`--shared_prefix 1`).

## Yapı

| Yol | İçerik |
| --- | --- |
| `cyberjev/schema.py` | Kayıt şeması ve soru kataloğu: veri ve model izleri arasındaki sözleşme |
| `cyberjev/kev_adapter.py` | Bizim şema → Kev eğitim biçimi |
| `scripts/validate_jsonl.py` | JSONL dosyalarını şemaya göre denetler |
| `scripts/to_kev.py` | Kev biçimine çevirme, LODO fold'u çıkarma (sızıntı kuralıyla) |
| `scripts/make_toy_data.py` | Pipeline testi için oyuncak veri (gerçek veri değil) |
| `cyberjev/predictor.py` | Değerlendirme/sunum tahmincisi: state bir kez, her soru önbellekten tek başına (soru kombinasyonundan bağımsız) |
| `cyberjev/metrics.py` | F1, yanlış alarm, Brier, ECE, güvenli hata oranı (soru ve grup bazında) |
| `scripts/build_runs.py` | Final veriden Faz 2 deney planı: full, base50, 3 ablation, 5 LODO fold'u |
| `scripts/colab/run_plan.py` | VM'de planı yürütür: eğit → değerlendir; kesintiye dayanıklı, Drive yedeği, HF Hub yüklemesi |
| `scripts/evaluate.py`, `scripts/lodo_report.py` | Değerlendirme ve LODO genelleme raporu |
| `scripts/isolation_check.py`, `scripts/predictor_paths_check.py` | Dallandırma kabul testi ve tahminci yollarının doğrulaması |
| `scripts/colab/launch_smoke4b.sh`, `scripts/colab_4b_*.sh` | Colab'da 4B duman testi ve throughput ölçümleri |
| `tests/` | Şema, adaptör ve metrik testleri |
| `patches/kev-lora-resume.patch` | Kev'e LoRA için ara checkpoint ve kaldığı yerden devam ekleyen yama |
| `patches/kev-loss-combo.patch` | Kev'de label smoothing + Brier kaybının birlikte kullanılmasına izin veren yama |
| `scripts/colab_bootstrap.sh` | Colab VM kurulumu (Kev + yama + hızlandırıcı kerneller) |
| `docs/` | Proje dokümanı ve görev dosyaları |
| `third_party/kev` | Kev referans kodu (repoya girmez; aşağıdaki komutla klonlanır) |
| `data/`, `results/`, `runs/` | Veri ve çıktılar (repoya girmez; Drive / HF Hub) |

## Kurulum (WSL / Linux / Colab)

Kev'in eğitim kodu Linux gerektirir (`fcntl`, `resource`). Windows'ta WSL kullanın.

```bash
git clone https://github.com/jaredpalmer/kev third_party/kev   # commit 84847f0
uv venv --python 3.13 .venv && source .venv/bin/activate
uv pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install transformers==5.17.0 peft==0.21.0 accelerate==1.15.0 "datasets>=3.0" "numpy>=2" "pydantic>=2.9" scikit-learn pytest
for p in patches/*.patch; do git -C third_party/kev apply "../../$p"; done
uv pip install --no-deps -e third_party/kev
```

## Veri sözleşmesi

Her teslim edilen JSONL şu komuttan hatasız geçmeli:

```bash
python scripts/validate_jsonl.py data/processed/*.jsonl
```

## Hızlı deneme (oyuncak veri)

```bash
python scripts/make_toy_data.py --out data/toy/toy.jsonl --n 400
python scripts/to_kev.py data/toy/toy.jsonl data/kev/toy_train.jsonl
python -m pytest -q tests
```

## Faz 2 akışı (gerçek veri gelince)

```bash
python scripts/validate_jsonl.py data/final/all.jsonl
python scripts/build_runs.py data/final/all.jsonl data/runs          # data/runs/plan.json
# VM'de (Drive bağlı, isteğe bağlı HF_TOKEN + HF_REPO):
python scripts/colab/run_plan.py data/runs/plan.json --only full     # sonra base50, abl_*, lodo_*
python scripts/lodo_report.py /content/runs
```
