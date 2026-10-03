"""Final veriden (bizim şema, `split` ve `subset` alanlı JSONL) Faz 2 deney planını üretir.

Her deney için Kev eğitim dosyası + değerlendirme tanımı; hepsi OUT/plan.json'da.
  full                        : train, %100                       -> val (tüm gruplar)
  base50                      : train, %50                        -> val (LODO karşılaştırma noktası)
  abl_no_benign_instruction   : base50 - zararsız talimat eklenmiş sentetik negatifler
  abl_no_minimal_pairs        : base50, sentetik trace'lerde senaryo başına tek varyant
  abl_brier0                  : base50, Brier λ = 0
  lodo_A..lodo_E              : base50 - grup (sızıntı kuralıyla)  -> val, yalnızca o grup
Kullanım: python scripts/build_runs.py data/final/all.jsonl data/runs [--seed 0]
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records, to_kev  # noqa: E402
from cyberjev.schema import in_subset, lodo_excluded  # noqa: E402

GROUPS = ("A", "B", "C", "D", "E")

# Faz 2 varsayılanları: dokümandaki başlangıç hiperparametreleri + 3 Ekim G4 ölçümündeki en hızlı ayar
TRAIN_ARGS = [
    "--base", "Qwen/Qwen3.5-4B-Base", "--device", "cuda",
    "--weights_dtype", "bf16", "--dtype", "bf16", "--checkpointing", "1", "--shared_prefix", "1",
    "--batch", "8", "--accum", "8",            # etkin batch 64 state
    "--lora", "16", "--lr", "2e-4", "--head_lr", "1e-3", "--epochs", "1",
    "--max_state", "4096",
    "--label_smoothing", "0.05", "--brier_w", "0.5",   # patches/kev-loss-combo.patch ile birlikte
    "--ord_w", "0.5",                                  # score sorularında komşu seviyelere kısmi puan (RPS)
    "--save_every_minutes", "30",
]


def write_kev(records: list[dict], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(to_kev(r), ensure_ascii=False) + "\n")
    return len(records)


def one_variant_per_scenario(records: list[dict], rng: random.Random) -> list[dict]:
    """Minimal çift ablation'ı: her sentetik senaryodan rastgele tek varyant kalır, diğer kayıtlar aynen."""
    by_scn: dict[str, list[dict]] = {}
    out = []
    for r in records:
        if r["source"] == "synthetic_trace":
            by_scn.setdefault(r["scenario_id"], []).append(r)
        else:
            out.append(r)
    return out + [rng.choice(v) for v in by_scn.values()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", help="final veri: split (train/val/calib) ve subset alanlı JSONL")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    out = Path(args.out)

    recs = list(iter_records(args.data))
    train = [r for r in recs if r.get("split") == "train"]
    val_path = out / "val.jsonl"   # değerlendirme bizim şemada (scripts/evaluate.py), Kev biçiminde değil
    val_path.parent.mkdir(parents=True, exist_ok=True)
    with val_path.open("w", encoding="utf-8") as f:
        for r in recs:
            if r.get("split") == "val":
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    p50 = [r for r in train if in_subset(r, "p50")]
    experiments = {
        "full": (train, [], None),
        "base50": (p50, [], None),
        "abl_no_benign_instruction": ([r for r in p50 if r.get("insertion") != "benign_instruction"], [], None),
        "abl_no_minimal_pairs": (one_variant_per_scenario(p50, rng), [], None),
        "abl_brier0": (p50, ["--brier_w", "0"], None),
        **{f"lodo_{g}": ([r for r in p50 if not lodo_excluded(r, g)], [], g) for g in GROUPS},
    }
    plan = {"train_args": TRAIN_ARGS, "val": val_path.as_posix(), "experiments": []}
    for name, (rs, extra, group) in experiments.items():
        path = out / f"{name}.kev.jsonl"
        n = write_kev(rs, path)
        plan["experiments"].append({"name": name, "train": path.as_posix(), "records": n, "extra_args": extra,
                                    "eval_group": group, "sources": dict(Counter(r["source"] for r in rs))})
        print(f"{name:28s} {n:6d} kayıt" + (f"  (değerlendirme: yalnızca grup {group})" if group else ""))
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"-> {out / 'plan.json'} ({sum(1 for r in recs if r.get('split') == 'val')} val kaydı)")


if __name__ == "__main__":
    main()
