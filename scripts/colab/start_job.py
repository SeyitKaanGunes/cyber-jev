"""Colab kernel'inde çalışır (colab exec -f): repo arşivini açar ve verilen bash komutunu arka planda başlatır.

Ortam değişkenleri (colab exec --env): JOB = çalıştırılacak komut, LOG = log dosyası.
İş nohup ile çalışır; exec bağlantısı koparsa durmaz. İzlemek için poll_job.py.
"""
import os
import subprocess

job = os.environ["JOB"]
log = os.environ.get("LOG", "/content/job.log")
if os.environ.get("UNPACK", "1") != "0":   # UNPACK=0: VM'deki kodu olduğu gibi bırak (sonradan yüklenen tek dosyaları ezmesin)
    subprocess.run("mkdir -p /content/cyber_jev && tar xzf /content/cyberjev.tgz -C /content/cyber_jev", shell=True, check=True)
subprocess.Popen(f"nohup bash -c {job!r} > {log} 2>&1 & echo $! > {log}.pid", shell=True)
print(f"başladı: {job} -> {log}")
