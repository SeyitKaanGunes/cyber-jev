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
                      ignore_patterns=["resume/*", "eval/*"], commit_message=f"{name}: adaptör + head")
    log(f"{name}: HF Hub'a yüklendi ({repo}/{name})")


def train(exp: dict, train_args: list[str], dry: bool) -> None:
    run = RUNS / exp["name"]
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


def evaluate(exp: dict, val: str, dry: bool) -> None:
    out = RUNS / exp["name"] / "eval"
    if (out / "metrics.json").exists():
        log(f"{exp['name']}: değerlendirme zaten bitmiş")
        return
    cmd = [sys.executable, str(REPO / "scripts" / "evaluate.py"), str(RUNS / exp["name"]), str(REPO / val), str(out)]
    if exp.get("eval_group"):
        cmd += ["--group", exp["eval_group"]]
    log(f"{exp['name']}: değerlendirme\n  " + " ".join(cmd))
    if dry:
        return
    subprocess.run(cmd, cwd=REPO, check=False)   # başarısız kayıt sayısı metrics.json'da; planı durdurmaz
    sync_to_drive(exp["name"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--only", default="", help="virgülle ayrılmış deney adları (varsayılan: hepsi, plan sırasıyla)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--extra", default="", help="plandaki eğitim argümanlarının sonuna eklenir (sonraki kazanır), ör. yerel test: "
                    "'--base Qwen/Qwen3.5-0.8B-Base --max_steps 20 --batch 1 --accum 2'")
    args = ap.parse_args()

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    only = [x for x in args.only.split(",") if x]
    exps = [e for e in plan["experiments"] if not only or e["name"] in only]
    log(f"{len(exps)} deney; Drive {'bağlı' if drive_ok() else 'BAĞLI DEĞİL (yedek alınmayacak)'}: {DRIVE}")
    RUNS.mkdir(parents=True, exist_ok=True)
    for exp in exps:
        restore_from_drive(exp["name"])
        train(exp, plan["train_args"] + shlex.split(args.extra), args.dry_run)
        evaluate(exp, plan["val"], args.dry_run)
        if not args.dry_run:
            upload_hf(exp["name"])
    log("plan bitti")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
