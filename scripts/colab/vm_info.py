import subprocess
print(subprocess.run("free -g | head -2; df -h /content | tail -1; nproc; du -sh /root/.cache/huggingface 2>/dev/null",
                     shell=True, capture_output=True, text=True).stdout)
