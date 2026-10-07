"""Colab kernel'inde çalışır: komut satırında PATTERN geçen süreçleri sonlandırır."""
import os, subprocess
pat = os.environ["PATTERN"]
print(subprocess.run(["pkill", "-f", pat], capture_output=True).returncode, "->", pat)
print(subprocess.run(f"pgrep -af '{pat}' | grep -v pgrep | head", shell=True, capture_output=True, text=True).stdout or "kalan süreç yok")
