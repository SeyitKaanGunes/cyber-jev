"""Harici değerlendirme benchmark'larını indirir (Alperen'in cyberjev/benchmarks.py yükleyicisinin beklediği düzende).

Alperen'in teslim paketinde sabitlenmiş sürüm listesi (reports/source_audit.json) yok; bu yüzden her kaynağın güncel
commit'i indirilir ve kimliği <root>/data/raw/benchmark_revisions.json'a yazılır (sonradan aynı sürüm yeniden indirilebilir).
Gated / erişilemeyen kaynaklar atlanır ve raporlanır. WildGuardTest gated'dir: erişim onaylı HF_TOKEN gerekir.

Kullanım: python scripts/fetch_benchmarks.py data/v1.9
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SOURCES = {
    # ad: (HF dataset reposu, indirilecek dosya kalıpları)
    "notinject": ("leolee99/NotInject", ["*NotInject_*"]),
    "atbench": ("AI45Research/ATBench", ["ATBench/test.json", "ATBench500/test.json"]),
    "deepset": ("deepset/prompt-injections", ["data/*.parquet"]),
    "jackhhao": ("jackhhao/jailbreak-classification", ["default/jailbreak_dataset_full.csv", "*.csv"]),
    "turkish": ("3nesdeniz/turkish-conversation-prompt-injection", ["data/*.parquet"]),
    "mcphunt": ("mcphunt-benchmark/mcphunt-agent-traces", ["main/*.json"]),
    "tracesafe": ("CyCraftAI/TraceSafe", ["golden_*.jsonl"]),
    "wildguardmix": ("allenai/wildguardmix", ["test/*.parquet"]),
}


def main() -> int:
    from huggingface_hub import HfApi, snapshot_download

    root = Path(sys.argv[1])
    raw = root / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    revisions, skipped = {}, {}
    for name, (repo, patterns) in SOURCES.items():
        try:
            sha = api.dataset_info(repo).sha
            snapshot_download(repo, repo_type="dataset", revision=sha, allow_patterns=patterns, local_dir=raw / name)
            files = sorted(str(p.relative_to(raw / name)) for p in (raw / name).rglob("*") if p.is_file() and ".cache" not in p.parts)
            revisions[name] = {"repo": repo, "revision": sha, "files": files}
            print(f"{name:12s} {sha[:12]} {len(files)} dosya")
        except Exception as e:  # gated, yok ya da erişim reddi
            skipped[name] = f"{type(e).__name__}: {str(e)[:160]}"
            print(f"{name:12s} ATLANDI: {skipped[name]}")
    rj = root / "third_party" / "R-Judge"
    if not rj.exists():
        subprocess.run(["git", "clone", "-q", "https://github.com/Lordog/R-Judge", str(rj)], check=False)
    if rj.exists():
        revisions["rjudge"] = {"repo": "github.com/Lordog/R-Judge",
                               "revision": subprocess.check_output(["git", "-C", str(rj), "rev-parse", "HEAD"], text=True).strip()}
    (raw / "benchmark_revisions.json").write_text(json.dumps({"revisions": revisions, "skipped": skipped}, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
