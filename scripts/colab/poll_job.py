"""Colab kernel'inde çalışır (colab exec -f): arka plandaki işin durumu ve log'un son satırları."""
import os
import subprocess

log = os.environ.get("LOG", "/content/job.log")
n = os.environ.get("TAIL", "25")
pid = open(log + ".pid").read().strip() if os.path.exists(log + ".pid") else ""
alive = bool(pid) and subprocess.run(["kill", "-0", pid], capture_output=True).returncode == 0
print("DURUM:", "çalışıyor" if alive else "bitti")
print(subprocess.run(f"tail -n {n} {log}", shell=True, capture_output=True, text=True).stdout)
print(subprocess.run("nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader", shell=True,
                     capture_output=True, text=True).stdout)
