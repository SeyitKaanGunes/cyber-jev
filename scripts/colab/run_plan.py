"""Colab VM'de Faz 2 planını yürütür: her deney için eğit -> değerlendir, yedekle. Kesintiye dayanıklı ve tekrar çalıştırılabilir.

- Bitmiş deney (head.pt + metrics.json) atlanır; yarım eğitim Kev'in resume noktasından sürer (patches/kev-lora-resume.patch).
- Yeni VM'de yerel koşu yoksa Drive yedeğinden (DRIVE_DIR) geri yüklenir.
- Eğitim sürerken koşu klasörü SYNC_MINUTES'te bir Drive'a kopyalanır; bitince son kopya.
- HF_TOKEN ve HF_REPO verilmişse biten adaptör + head (resume hariç) özel HF Hub reposuna yüklenir.

Kullanım (VM'de, repo /content/cyber_jev):
  python scripts/colab/run_plan.py data/runs/plan.json [--only full,base50] [--dry-run]
Ortam: DRIVE_DIR (varsayılan /content/drive/MyDrive/cyber_jev/runs), RUNS_DIR (/content/runs), SYNC_MINUTES (10),
       HF_TOKEN, HF_REPO (ör. SeyitKaanGunes/cyberjev-runs)
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KEV = REPO / "third_party" / "kev"
RUNS = Path(os.environ.get("RUNS_DIR", "/content/runs"))
DRIVE = Path(os.environ.get("DRIVE_DIR", "/content/drive/MyDrive/cyber_jev/runs"))
SYNC_MINUTES = float(os.environ.get("SYNC_MINUTES", "10"))


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def drive_ok() -> bool:
    return DRIVE.parent.parent.exists()   # /content/drive/MyDrive bağlı mı


def sync_to_drive(name: str) -> None:
    if not drive_ok():
        return
    src, dst = RUNS / name, DRIVE / name
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        if shutil.which("rsync"):
            subprocess.run(["rsync", "-a", "--delete", f"{src}/", f"{dst}/"], check=False)
        else:   # rsync yoksa: eskiyi sil, yeniden kopyala (resume klasörü eski adımları silindiği için --delete gerekli)
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(src, dst)


def restore_from_drive(name: str) -> None:
    src, dst = DRIVE / name, RUNS / name
    if drive_ok() and src.exists() and not dst.exists():
        log(f"{name}: Drive yedeğinden geri yükleniyor")
        shutil.copytree(src, dst)


def periodic_sync(name: str, stop: threading.Event) -> None:
    while not stop.wait(SYNC_MINUTES * 60):
        sync_to_drive(name)


def upload_hf(name: str) -> None:
    token, repo = os.environ.get("HF_TOKEN"), os.environ.get("HF_REPO")
    if not (token and repo):
        return
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    api.create_repo(repo, private=True, exist_ok=True)
    api.upload_folder(repo_id=repo, folder_path=str(RUNS / name), path_in_repo=name,
                      ignore_patterns=["resume/*", "eval_*/*"], commit_message=f"{name}: adaptör + head")
    log(f"{name}: HF Hub'a yüklendi ({repo}/{name})")


def prepare_checkpoint(exp: dict) -> None:
    """Eğitilmeyen koşu (ör. pilot R0): kayıtlı checkpoint'i koşu klasörüne kopyalar; ASLA eğitmez. Klasörde önceden
    değerlendirme çıktısı varsa durur (yeniden tahmin taze olmalı; eski çıktılar 'zaten var' diye atlanmasın)."""
    run, src = RUNS / exp["name"], REPO / exp["checkpoint"]
    stale = [p.name for p in run.glob("eval_*")] + [p.name for p in run.glob("calibration*")] + [p.name for p in run.glob("holdout_*")]
    if stale and not (run / "checkpoint_prepared").exists():
        raise SystemExit(f"{exp['name']}: klasörde önceden değerlendirme çıktısı var {stale}; taze yeniden tahmin için temizleyin")
    files = ("adapter_model.safetensors", "adapter_config.json", "head.pt", "tokenizer.json", "tokenizer_config.json",
             "chat_template.jinja", "training_config.json", "training_metrics.json")
    missing = [f for f in files[:3] if not (src / f).exists()]
    if missing:
        raise SystemExit(f"{exp['name']}: eğitimsiz koşu ama {src} içinde checkpoint eksik: {missing}")
    run.mkdir(parents=True, exist_ok=True)
    for f in files:
        if (src / f).exists() and not (run / f).exists():
            shutil.copy2(src / f, run / f)
    (run / "checkpoint_prepared").write_text(str(src) + chr(10))
    log(f"{exp['name']}: eğitimsiz koşu, kayıtlı checkpoint ({exp['checkpoint']}) yeniden değerlendirilecek")


def train(exp: dict, train_args: list[str], dry: bool) -> None:
    run = RUNS / exp["name"]
    if not exp.get("train_needed", True):
        raise SystemExit(f"{exp['name']}: train_needed=false olan koşu eğitilemez")
    if (run / "head.pt").exists():
        log(f"{exp['name']}: eğitim zaten bitmiş")
        return
    cmd = [sys.executable, "-m", "kev.train", *train_args, *exp["extra_args"],
           "--data", str(REPO / exp["train"]), "--resume", "1", "--out", str(run)]
    log(f"{exp['name']}: eğitim ({exp['records']} kayıt)\n  " + " ".join(cmd))
    if dry:
        return
    stop = threading.Event()
    syncer = threading.Thread(target=periodic_sync, args=(exp["name"], stop), daemon=True)
    syncer.start()
    try:
        subprocess.run(cmd, cwd=KEV, check=True)
    finally:
        stop.set()
        sync_to_drive(exp["name"])


def step(name: str, done: Path, cmd: list[str], dry: bool) -> None:
    """Bir değerlendirme adımı: çıktısı varsa atla, yoksa çalıştır (hata planı durdurmaz, log'a düşer)."""
    if done.exists():
        log(f"{name}: zaten var ({done.name})")
        return
    log(f"{name} | " + " ".join(cmd))
    if not dry:
        subprocess.run(cmd, cwd=REPO, check=False)


def evaluate(exp: dict, plan: dict, dry: bool) -> None:
    run, py = RUNS / exp["name"], sys.executable
    ev = [py, str(REPO / "scripts" / "evaluate.py"), str(run)]
    if exp.get("eval_group"):   # LODO: yalnızca dışarıda bırakılan grubun val kayıtları
        step(f"{exp['name']}: val (grup {exp['eval_group']})", run / "eval_val" / "metrics.json",
             ev + [str(REPO / plan["val"]), str(run / "eval_val"), "--group", exp["eval_group"]], dry)
    else:
        # Sıra (ön kayıtlı protokol): calib tahmini -> val -> kalibrasyon (eşikler YALNIZ calib'den) -> hash kaydı ->
        # harici ve holdout tahminleri. val satırları kalibrasyona yalnız rapor için girer.
        step(f"{exp['name']}: calib", run / "eval_calib" / "metrics.json",
             ev + [str(REPO / plan["calib"]), str(run / "eval_calib")], dry)
        step(f"{exp['name']}: val", run / "eval_val" / "metrics.json", ev + [str(REPO / plan["val"]), str(run / "eval_val")], dry)
        step(f"{exp['name']}: kalibrasyon (K1: v1.9 calib)", run / "calibration.json",
             [py, str(REPO / "scripts" / "calibrate.py"), str(run / "eval_calib" / "rows.jsonl"),
              str(run / "eval_val" / "rows.jsonl"), str(run / "calibration.json")], dry)
        if not dry and (run / "calibration.json").exists() and not (run / "calibration.sha256").exists():
            import hashlib
            digest = hashlib.sha256((run / "calibration.json").read_bytes()).hexdigest()
            (run / "calibration.sha256").write_text(digest + chr(10))
        extra = plan.get("extra_evals", {})
        for ename, epath in extra.items():   # aday val/calib: karara girmeyen diagnostik
            step(f"{exp['name']}: {ename}", run / f"eval_{ename}" / "metrics.json",
                 ev + [str(REPO / epath), str(run / f"eval_{ename}")], dry)
        if "cand_val" in extra:   # K1 eşikleri aday val'de (rapor)
            step(f"{exp['name']}: K1 eşikleri aday val'de", run / "calibration_k1_candval.json",
                 [py, str(REPO / "scripts" / "calibrate.py"), str(run / "eval_calib" / "rows.jsonl"),
                  str(run / "eval_cand_val" / "rows.jsonl"), str(run / "calibration_k1_candval.json")], dry)
        if "cand_calib" in extra and "cand_val" in extra:   # K2: v1.9 calib + aday calib; ayrı tablo, karara girmez
            step(f"{exp['name']}: kalibrasyon (K2, karara girmez)", run / "calibration_k2.json",
                 [py, str(REPO / "scripts" / "calibrate.py"), str(run / "eval_calib" / "rows.jsonl"),
                  str(run / "eval_cand_val" / "rows.jsonl"), str(run / "calibration_k2.json"),
                  "--extra-calib-rows", str(run / "eval_cand_calib" / "rows.jsonl")], dry)
        bench = REPO / "data" / "benchmarks"
        if bench.exists():   # harici benchmark'lar (scripts/export_benchmarks.py); calib eşikleriyle, benchmark'ta eşik aranmaz
            step(f"{exp['name']}: harici benchmark'lar", run / "eval_external" / "external.json",
                 [py, str(REPO / "scripts" / "eval_external.py"), str(run), str(bench), str(run / "eval_external"),
                  "--calibration", str(run / "calibration.json")], dry)
        for hname, hpath in plan.get("holdouts", {}).items():
            step(f"{exp['name']}: {hname} (eşikler tahminden önce dondurulur)", run / f"holdout_{hname}" / "predictions.jsonl",
                 [py, str(REPO / "scripts" / "holdout_predict.py"), str(run), str(run / "calibration.json"),
                  str(REPO / hpath), str(run / f"holdout_{hname}"), "--name", f"{exp['name']}-{hname}"], dry)
    if not dry:
        sync_to_drive(exp["name"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--only", default="", help="virgülle ayrılmış deney adları (varsayılan: hepsi, plan sırasıyla)")
    ap.add_argument("--stage", type=str, help="yalnızca bu aşamanın deneyleri (ör. 1, 2, p1, pperm)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--extra", default="", help="plandaki eğitim argümanlarının sonuna eklenir (sonraki kazanır), ör. yerel test: "
                    "'--base Qwen/Qwen3.5-0.8B-Base --max_steps 20 --batch 1 --accum 2'")
    args = ap.parse_args()

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    only = [x for x in args.only.split(",") if x]
    exps = [e for e in plan["experiments"] if (not only or e["name"] in only)
            and (args.stage is None or str(e.get("stage")) == args.stage)]
    if not exps:   # ücretli oturumu boşa harcamasın
        log(f"seçilen deney yok (--stage {args.stage!r}, --only {args.only!r}); plandaki aşamalar: "
            f"{sorted({str(e.get('stage')) for e in plan['experiments']})}")
        return 1
    log(f"{len(exps)} deney; Drive {'bağlı' if drive_ok() else 'BAĞLI DEĞİL (yedek alınmayacak)'}: {DRIVE}")
    RUNS.mkdir(parents=True, exist_ok=True)
    for exp in exps:
        if exp.get("train_needed", True):
            restore_from_drive(exp["name"])
            train(exp, plan["train_args"] + shlex.split(args.extra), args.dry_run)
        elif not args.dry_run:
            prepare_checkpoint(exp)
        evaluate(exp, plan, args.dry_run)
        if not args.dry_run:
            upload_hf(exp["name"])
    log("plan bitti")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
