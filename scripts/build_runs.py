"""v1.9 teslim düzeninden Faz 2 deney planı (plan.json + Kev eğitim dosyaları).

Girdi: Alperen'in model_handoff dosyaları (bizim şema) + LODO dışlama listeleri.
  aşama 1 (Faz 2a, Alperen'in önerisi: aynı eğitim bütçesinde çekirdek / çekirdek + ek):
    core       : çekirdek train
    core_ext   : çekirdek train + ek (1.234)                  -> ikisi de aynı optimizer adımı sayısıyla
  aşama 2 (Faz 2b-c, --with-extension ile ek dahil edilebilir):
    base50                : %50 (subset p25+p50)             -> LODO karşılaştırma noktası
    abl_no_minimal_pairs  : base50, sentetik trace'lerde senaryo başına tek varyant
    abl_brier0            : base50, Brier λ = 0
    lodo_A..lodo_E        : base50 - Alperen'in dışlama listesi (kaynaklar arası grup anahtarları dahil)
  aşama 3 (Faz 3, 27B): q27_short (%10, G3 kapısı: hız/bellek/logit), q27_full (tam)
  ("zararsız talimat eklemesiz" ablation'ı v1.9'da `insertion` alanı boş olduğu için yapılamıyor.)
Değerlendirme: val (tüm 11 soru) ve calib (eşik/sıcaklık seçimi) bizim şemada kalır; Kev biçimine çevrilmez.

Kullanım: python scripts/build_runs.py data/v1.9/data/final/v1.9-remediation data/runs [--with-extension] [--epochs 1]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records, to_kev  # noqa: E402
from cyberjev.schema import in_subset  # noqa: E402

GROUPS = ("A", "B", "C", "D", "E")
EFFECTIVE_BATCH = 64

# Faz 2 varsayılanları: dokümandaki başlangıç hiperparametreleri + 3 Ekim G4 ölçümündeki en hızlı ayar.
# --batch / --accum çarpımı EFFECTIVE_BATCH olmalı (adım sayısı buna göre hesaplanır).
TRAIN_ARGS = [
    "--base", "Qwen/Qwen3.5-4B-Base", "--device", "cuda",
    "--weights_dtype", "bf16", "--dtype", "bf16", "--checkpointing", "1", "--shared_prefix", "1",
    "--batch", "8", "--accum", "8",
    "--lora", "16", "--lr", "2e-4", "--head_lr", "1e-3",
    "--max_state", "4096",
    "--label_smoothing", "0.05", "--brier_w", "0.5",   # patches/kev-loss-combo.patch ile birlikte
    "--ord_w", "0.5",                                  # score sorularında komşu seviyelere kısmi puan (RPS)
    "--save_every_minutes", "30",
]


# 27B (post-trained Qwen3.8): dokümandaki 27B öğrenme hızları; 4B'nin 32k token geçiş sınırı 27B'de ~4 kat aktivasyon
# demek (gizli boyut 2x, katman 2x), bu yüzden 8.192 (52 GB bf16 ağırlık + aktivasyon G4'ün 96 GB'ına sığsın).
Q27_ARGS = ["--base", "Qwen/Qwen3.8-27B", "--lr", "1e-4", "--head_lr", "5e-4",
            "--batch", "32", "--accum", "2", "--length_sort", "1", "--pass_tokens_max", "8192"]


def write_kev(records: list[dict], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(to_kev(r), ensure_ascii=False) + "\n")
    return len(records)


def one_variant_per_scenario(records: list[dict], rng: random.Random) -> list[dict]:
    by_scn: dict[str, list[dict]] = {}
    out = []
    for r in records:
        if r["source"] == "synthetic_trace" and r.get("scenario_id"):
            by_scn.setdefault(r["scenario_id"], []).append(r)
        else:
            out.append(r)
    return out + [rng.choice(v) for v in by_scn.values()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("delivery", type=Path, help="data/v1.9/data/final/v1.9-remediation")
    ap.add_argument("out", type=Path)
    ap.add_argument("--with-extension", action="store_true", help="aşama 2 deneylerine eki de kat")
    ap.add_argument("--epochs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    d, out = args.delivery, args.out
    out.mkdir(parents=True, exist_ok=True)

    core = list(iter_records(d / "model_handoff" / "train.jsonl"))
    ext = list(iter_records(d / "model_handoff" / "extension_train.jsonl"))
    lodo_ex = {g: set(v) for g, v in json.loads((d / "core_train_lodo_exclusions.json").read_text(encoding="utf-8")).items()}
    for g, v in json.loads((d / "extension_train_lodo_exclusions.json").read_text(encoding="utf-8")).items():
        lodo_ex.setdefault(g, set()).update(v)
    for name in ("val", "calib"):
        shutil.copyfile(d / "model_handoff" / f"{name}.jsonl", out / f"{name}.jsonl")
    for name in ("independent_eval", "challenge"):
        shutil.copyfile(d / name / "requests.jsonl", out / f"{name}.requests.jsonl")

    budget_steps = math.ceil(len(core) / EFFECTIVE_BATCH) * args.epochs
    stage2_pool = core + ext if args.with_extension else core
    p50 = [r for r in stage2_pool if in_subset(r, "p50")]
    p50_steps = math.ceil(len(p50) / EFFECTIVE_BATCH) * args.epochs
    short27 = random.Random(args.seed + 27).sample(stage2_pool, len(stage2_pool) // 10)

    experiments = [
        # (ad, aşama, kayıtlar, ek argümanlar, değerlendirme grubu)
        ("core", 1, core, ["--epochs", str(args.epochs + 1), "--max_steps", str(budget_steps)], None),
        ("core_ext", 1, core + ext, ["--epochs", str(args.epochs + 1), "--max_steps", str(budget_steps)], None),
        ("base50", 2, p50, ["--epochs", str(args.epochs)], None),
        ("abl_no_minimal_pairs", 2, one_variant_per_scenario(p50, rng), ["--epochs", str(args.epochs)], None),
        ("abl_brier0", 2, p50, ["--epochs", str(args.epochs), "--brier_w", "0"], None),
        *[(f"lodo_{g}", 2, [r for r in p50 if r["id"] not in lodo_ex[g]], ["--epochs", str(args.epochs)], g)
          for g in GROUPS],
        # aşama 3: 27B (Faz 3). Havuz aşama 2 ile aynı (--with-extension). q27_short = G3 kapısı (%10: hız, bellek, logit)
        ("q27_short", 3, short27, Q27_ARGS + ["--epochs", "1"], None),
        ("q27_full", 3, stage2_pool, Q27_ARGS + ["--epochs", str(args.epochs)], None),
    ]
    plan = {"train_args": TRAIN_ARGS, "val": (out / "val.jsonl").as_posix(), "calib": (out / "calib.jsonl").as_posix(),
            "holdouts": {n: (out / f"{n}.requests.jsonl").as_posix() for n in ("independent_eval", "challenge")},
            "budget_steps_stage1": budget_steps, "p50_steps": p50_steps, "experiments": []}
    for name, stage, rs, extra, group in experiments:
        path = out / f"{name}.kev.jsonl"
        n = write_kev(rs, path)
        plan["experiments"].append({"name": name, "stage": stage, "train": path.as_posix(), "records": n,
                                    "extra_args": extra, "eval_group": group,
                                    "sources": dict(Counter(r["source"] for r in rs))})
        print(f"aşama {stage}  {name:22s} {n:6d} kayıt" + (f"  (LODO: grup {group} dışarıda)" if group else ""))
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"aşama 1 bütçesi: {budget_steps} adım (etkin batch {EFFECTIVE_BATCH}); %50 deneyler ~{p50_steps} adım -> {out / 'plan.json'}")


if __name__ == "__main__":
    main()
