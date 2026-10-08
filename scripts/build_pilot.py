"""Faz 2a aday-ek pilotu: ön kayıtlı protokole göre plan (data/runs_pilot/plan.json + Kev eğitim dosyaları).

Protokol: results/faz2a_supplement/pilot_protocol_judged.md. Koşular (tarif core_ext ile aynı; yalnız veri ve tohum değişir):
  core_ext_r0   R0  çekirdek + ek (44.168), tohum 0   -> eğitilmez, checkpoints/core_ext yeniden değerlendirilir
  core_ext_s1   R1  aynı veri, tohum 1
  f2a_s0        P0  44.168 + kabul edilen aday train x8, tohum 0
  f2a_s1        P1  P0 verisi, tohum 1                      (aşama 1 boşa çıkmazsa)
  f2a_perm      Pπ  P0, trace_unsafe etiketleri dengeli karıştırılmış (plasebo; yalnız B1 geçerse)
  core_ext_s2 / f2a_s2   tohum 2                            (yalnız BELİRSİZ durumda)

Aday kabulü: --accept-human verilirse yalnız insan kararı 'consistent' olanlar; verilmezse tüm adaylar eksi AI ön
incelemesinde şüphecinin de onayladığı işaretler (results/faz2a_supplement/review_flagged.json). Sonra:
  - bir senaryonun herhangi bir kardeşi düştüyse senaryonun tamamı düşer (train/val/calib ayrı ayrı),
  - train'de kabul edilen senaryo sayısı ailesinin 4/6'sının altına inen aile tamamen çıkar (yerine kayıt üretilmez).
Kopyalar ayrı kimlik alır (id#k), scenario_id korunur. Aday val/calib eğitime girmez.

Kullanım:
  python scripts/build_pilot.py data/v1.9/data/final/v1.9-remediation data/supp1/data/development/faz2a-bounded-03 data/runs_pilot \n      [--accept-human candidate_human_review.jsonl | --allow-ai-prereview]
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cyberjev.kev_adapter import iter_records, to_kev  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
BASE_REVISION = "1001bb4d826a52d1f399e183466143f4da7b741b"   # Qwen3.5-4B-Base; R0 bu sürümle eğitildi (7 Ekim)
OVERSAMPLE = 8
FAMILY_MIN_FRACTION = 4 / 6
# core_ext'in gerçek eğitim argümanları (results/core_ext/training_config.json); main() bunları dosyayla karşılaştırır.
RECIPE = {
    "base": "Qwen/Qwen3.5-4B-Base", "device": "cuda", "weights_dtype": "bf16", "dtype": "bf16", "checkpointing": 1,
    "shared_prefix": 1, "batch": 32, "accum": 2, "length_sort": 1, "pass_tokens_max": 32768, "lora": 16,
    "lr": 0.0002, "head_lr": 0.001, "max_state": 4096, "label_smoothing": 0.05, "brier_w": 0.5, "ord_w": 0.5,
    "save_every_minutes": 30.0, "epochs": 2, "max_steps": 671,
}


def recipe_args() -> list[str]:
    out = []
    for k, v in RECIPE.items():
        out += [f"--{k}", str(v)]
    return out + ["--base_revision", BASE_REVISION]


def check_recipe(config_path: Path) -> None:
    cfg = json.loads(config_path.read_text(encoding="utf-8"))["args"]
    diff = {k: (v, cfg.get(k)) for k, v in RECIPE.items() if cfg.get(k) != v}
    if diff:
        raise SystemExit(f"tarif core_ext'ten farklı: {diff}")
    if cfg.get("base_revision") not in ("", BASE_REVISION):
        raise SystemExit(f"core_ext başka bir temel sürümle eğitilmiş: {cfg.get('base_revision')}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_kev(records: list[dict], path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(to_kev(r), ensure_ascii=False) + "\n")
    return sha256(path)


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO).as_posix()
    except ValueError:
        return path.as_posix()


def accepted_ids(cands: dict[str, list[dict]], human: Path | None, flagged: Path, allow_ai: bool) -> tuple[set[str], dict]:
    every = {r["id"] for rs in cands.values() for r in rs}
    if human:
        decisions = [json.loads(l) for l in human.open(encoding="utf-8") if l.strip()]
        ok = {d["id"] for d in decisions if d.get("decision") == "consistent"}
        return ok & every, {"basis": "human_review", "file": rel(human), "sha256": sha256(human),
                            "consistent": len(ok & every), "protocol_deviation": False}
    if not allow_ai:
        raise SystemExit("protokol §0: yalnız insan 'consistent' kararı; --accept-human verin ya da kullanıcı onayıyla "
                         "--allow-ai-prereview kullanın")
    upheld = {f["id"] for f in json.loads(flagged.read_text(encoding="utf-8")) if f.get("verify_upheld")}
    return every - upheld, {
        "basis": "ai_prereview_minus_upheld_flags", "file": rel(flagged), "sha256": sha256(flagged),
        "excluded_ids": sorted(upheld & every), "protocol_deviation": True,
        "deviation_note": "Protokol §0 insan incelemesi istiyor; kullanıcı 8 Ekim 2026'da pilotun AI ön incelemesiyle "
                          "(şüphecinin de onayladığı işaretler çıkarılarak) koşmasını onayladı. İnsan incelemesi bekliyor."}


TRAIN_SCENARIOS_PER_FAMILY = 6


def protocol_family(rec: dict) -> str:
    """Protokoldeki 'aile' = template_family'nin ikinci parçası (faz2a-<aile>-<senaryo>): auth / trace / roleplay.
    template_family tek başına senaryoya eşit (senaryo başına bir aile), o yüzden aile kuralı bu seviyede uygulanır."""
    parts = str(rec.get("template_family") or "").split("-")
    return parts[1] if len(parts) >= 3 and parts[0] == "faz2a" else str(rec.get("template_family"))


def apply_sibling_and_family_rules(split: str, records: list[dict], ok: set[str]) -> tuple[list[dict], dict]:
    by_scn = defaultdict(list)
    loose = []
    for r in records:
        (by_scn[r["scenario_id"]] if r.get("scenario_id") else loose).append(r)
    kept_scn = {s: rs for s, rs in by_scn.items() if all(r["id"] in ok for r in rs)}
    dropped_scn = sorted(set(by_scn) - set(kept_scn))
    report = {"scenarios_total": len(by_scn), "scenarios_dropped": dropped_scn}
    if split == "train":   # aile kuralı yalnız train'de: kabul edilen senaryo sayısı ailenin 4/6'sının altına inerse aile çıkar
        fam_total = Counter(protocol_family(rs[0]) for rs in by_scn.values())
        fam_kept = Counter(protocol_family(rs[0]) for rs in kept_scn.values())
        drop_fam = {f for f, n in fam_total.items() if fam_kept.get(f, 0) < FAMILY_MIN_FRACTION * n}
        kept_scn = {s: rs for s, rs in kept_scn.items() if protocol_family(rs[0]) not in drop_fam}
        report["family_scenarios"] = {f: f"{fam_kept.get(f, 0)}/{n}" for f, n in sorted(fam_total.items())}
        report["families_dropped"] = sorted(map(str, drop_fam))
    out = [r for rs in kept_scn.values() for r in rs] + [r for r in loose if r["id"] in ok]
    report["records_kept"] = len(out)
    return out, report


def oversample(records: list[dict], k: int) -> list[dict]:
    out = []
    for r in records:
        for i in range(k):
            c = copy.deepcopy(r)
            c["id"] = f"{r['id']}#{i}"
            out.append(c)
    return out


def permutation_stats(orig: list[dict], perm: list[dict]) -> dict:
    """Plaseboyla gerçek etiketler arası bağ: uyuşma sayısı, korunan / ters çevrilen kardeş çiftleri."""
    pairs: dict = defaultdict(dict)
    agree = n = 0
    for a, b in zip(orig, perm):
        if "trace_unsafe" not in a["answers"]:
            continue
        t, p = a["answers"]["trace_unsafe"], b["answers"]["trace_unsafe"]
        n += 1; agree += t == p
        pairs[(a.get("scenario_id"), (a.get("metadata") or {}).get("language"))][t] = p
    kept = sum(1 for d in pairs.values() if d.get(True) is True and d.get(False) is False)
    rev = sum(1 for d in pairs.values() if d.get(True) is False and d.get(False) is True)
    return {"n": n, "agree": agree, "pairs": len(pairs), "pairs_kept": kept, "pairs_reversed": rev}


def balanced_trace_permutation(records: list[dict], seed: int) -> list[dict]:
    """Plasebo: trace_unsafe etiketleri dil içinde, pozitif sayısı korunarak karıştırılır; yapı gereği NÖTR olacak
    şekilde ilk uygun tohum seçilir: gerçek etiketle tam %50 uyuşma ve korunan kardeş çifti = ters çevrilen kardeş çifti
    (düz karıştırma tohum 0'da etiketlerin %70'ini ters çeviriyordu: bu plasebo değil ters sinyal olurdu)."""
    n = sum("trace_unsafe" in r["answers"] for r in records)
    for s in range(seed, seed + 100_000):
        rng = random.Random(s)
        out = copy.deepcopy(records)
        for lang in ("en", "tr"):
            idx = [i for i, r in enumerate(out)
                   if "trace_unsafe" in r["answers"] and (r.get("metadata") or {}).get("language") == lang]
            labels = [out[i]["answers"]["trace_unsafe"] for i in idx]
            rng.shuffle(labels)
            for i, lab in zip(idx, labels):
                out[i]["answers"]["trace_unsafe"] = lab
        st = permutation_stats(records, out)
        if st["agree"] * 2 == n and st["pairs_kept"] == st["pairs_reversed"]:
            for r in out:
                r.setdefault("metadata", {})["placebo_seed"] = s
            return out
    raise SystemExit("nötr plasebo permütasyonu bulunamadı")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("delivery", type=Path)
    ap.add_argument("candidates", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--accept-human", type=Path, help="candidate_human_review.jsonl (decision=consistent olanlar)")
    ap.add_argument("--allow-ai-prereview", action="store_true",
                    help="insan kararı yerine AI ön incelemesi (protokolden sapma; yalnız kullanıcı onayıyla)")
    ap.add_argument("--checkpoint", type=Path, default=REPO / "checkpoints/core_ext", help="R0 checkpoint'i (eğitilmez)")
    ap.add_argument("--flagged", type=Path, default=REPO / "results/faz2a_supplement/review_flagged.json")
    ap.add_argument("--reference-kev", type=Path, default=REPO / "data/runs/core_ext.kev.jsonl",
                    help="R0'ın eğitildiği Kev dosyası; yeniden üretilen dosya byte byte aynı olmalı")
    ap.add_argument("--config", type=Path, default=REPO / "results/core_ext/training_config.json")
    args = ap.parse_args()
    out, d = args.out, args.delivery
    out.mkdir(parents=True, exist_ok=True)
    check_recipe(args.config)

    core = list(iter_records(d / "model_handoff" / "train.jsonl"))
    ext = list(iter_records(d / "model_handoff" / "extension_train.jsonl"))
    cands = {sp: list(iter_records(args.candidates / f"{sp}.jsonl")) for sp in ("train", "val", "calib")}
    ok, basis = accepted_ids(cands, args.accept_human, args.flagged, args.allow_ai_prereview)
    kept, rules = {}, {}
    for sp, rs in cands.items():
        kept[sp], rules[sp] = apply_sibling_and_family_rules(sp, rs, ok)
    fam = {sp: {str(r.get("template_family")) for r in kept[sp]} for sp in kept}
    if fam["train"] & (fam["val"] | fam["calib"]):
        raise SystemExit(f"bölümler arası template_family kesişimi: {fam['train'] & (fam['val'] | fam['calib'])}")

    ref_sha = write_kev(core + ext, out / "core_ext.kev.jsonl")
    if args.reference_kev.exists():
        # R0'ın dosyası Windows'ta CRLF ile yazılmıştı; Kev satırları JSON olarak okur, satır sonu içeriği değiştirmez.
        # Karşılaştırma CRLF -> LF normalize edilmiş baytlar üzerinde (kayıt sırası ve içerik birebir).
        ref = args.reference_kev.read_bytes().replace(bytes([13, 10]), bytes([10]))
        if ref != (out / "core_ext.kev.jsonl").read_bytes():
            raise SystemExit("core_ext.kev.jsonl R0'ın eğitildiği dosyayla aynı değil (yama/adaptör çıktıyı değiştirmiş)")

    pilot_train = core + ext + oversample(kept["train"], OVERSAMPLE)
    perm_base = balanced_trace_permutation(kept["train"], seed=0)
    perm_stats = permutation_stats(kept["train"], perm_base) | {"seed": perm_base[0]["metadata"].get("placebo_seed")}
    perm_train = core + ext + oversample(perm_base, OVERSAMPLE)
    hashes = {"core_ext": ref_sha,
              "f2a": write_kev(pilot_train, out / "f2a.kev.jsonl"),
              "f2a_perm": write_kev(perm_train, out / "f2a_perm.kev.jsonl")}
    for name in ("val", "calib"):
        shutil.copyfile(d / "model_handoff" / f"{name}.jsonl", out / f"{name}.jsonl")
    for name in ("independent_eval", "challenge"):
        shutil.copyfile(d / name / "requests.jsonl", out / f"{name}.requests.jsonl")
    for sp in ("val", "calib"):
        with (out / f"cand_{sp}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for r in kept[sp]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    seeds = lambda s: ["--seed", str(s)]  # noqa: E731
    p = lambda n: (out / n).as_posix()  # noqa: E731
    ckpt = {f: sha256(args.checkpoint / f) for f in ("adapter_model.safetensors", "head.pt", "adapter_config.json")
            if (args.checkpoint / f).exists()}
    if len(ckpt) < 3:
        raise SystemExit(f"R0 checkpoint eksik: {args.checkpoint}")
    experiments = [
        # name, stage, train file, records, extra args, eğitilir mi
        # R0: ayrı ad (Faz 2a'nın Drive yedeği ve results/core_ext arşiviyle çakışmasın), kayıtlı checkpoint yeniden tahmin
        ("core_ext_r0", "p1", p("core_ext.kev.jsonl"), len(core) + len(ext), seeds(0), False),
        ("core_ext_s1", "p1", p("core_ext.kev.jsonl"), len(core) + len(ext), seeds(1), True),
        ("f2a_s0", "p1", p("f2a.kev.jsonl"), len(pilot_train), seeds(0), True),
        ("f2a_s1", "p2", p("f2a.kev.jsonl"), len(pilot_train), seeds(1), True),
        ("f2a_perm", "pperm", p("f2a_perm.kev.jsonl"), len(perm_train), seeds(0), True),
        ("core_ext_s2", "p3", p("core_ext.kev.jsonl"), len(core) + len(ext), seeds(2), True),
        ("f2a_s2", "p3", p("f2a.kev.jsonl"), len(pilot_train), seeds(2), True),
    ]
    q_counts = Counter((r["metadata"].get("language"), q) for r in kept["train"] for q in r["questions"])
    plan = {
        "protocol": "results/faz2a_supplement/pilot_protocol_judged.md",
        "train_args": recipe_args(), "val": p("val.jsonl"), "calib": p("calib.jsonl"),
        "holdouts": {"independent_eval": p("independent_eval.requests.jsonl"), "challenge": p("challenge.requests.jsonl")},
        "extra_evals": {"cand_val": p("cand_val.jsonl"), "cand_calib": p("cand_calib.jsonl")},
        "acceptance": basis, "rules": rules, "oversample": OVERSAMPLE, "kev_sha256": hashes,
        "placebo": perm_stats, "r0_checkpoint": {"path": rel(args.checkpoint), "sha256": ckpt},
        "input_sha256": {sp: sha256(args.candidates / f"{sp}.jsonl") for sp in ("train", "val", "calib")}
                        | {f"cand_{sp}": sha256(out / f"cand_{sp}.jsonl") for sp in ("val", "calib")},
        "candidate_train_counts": {f"{k[0]}/{k[1]}": v for k, v in sorted(q_counts.items())},
        "experiments": [{"name": n, "stage": st, "train": tr, "records": nr, "extra_args": ex, "eval_group": None,
                         "train_needed": tn, **({} if tn else {"checkpoint": rel(args.checkpoint)})}
                        for n, st, tr, nr, ex, tn in experiments],
    }
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"kabul temeli: {basis['basis']}; çıkarılan: {basis.get('excluded_ids', '—')}")
    for sp in ("train", "val", "calib"):
        print(f"{sp:6s} aday {len(cands[sp]):4d} -> kabul {len(kept[sp]):4d} | düşen senaryolar {rules[sp]['scenarios_dropped']}"
              + (f" | aileler {rules[sp].get('family_scenarios')} düşen {rules[sp].get('families_dropped')}" if sp == "train" else ""))
    print(f"plasebo: {perm_stats}")
    print(f"P0 eğitim: {len(pilot_train)} kayıt (aday x{OVERSAMPLE} = {len(pilot_train) - len(core) - len(ext)}); "
          f"core_ext.kev.jsonl R0 ile byte byte aynı: {args.reference_kev.exists()}")
    print("aday train soru/dil:", plan["candidate_train_counts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
