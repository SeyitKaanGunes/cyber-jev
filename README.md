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
| `tests/` | Şema ve adaptör testleri |
| `patches/kev-lora-resume.patch` | Kev'e LoRA için ara checkpoint ve kaldığı yerden devam ekleyen yama |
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
git -C third_party/kev apply ../../patches/kev-lora-resume.patch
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
