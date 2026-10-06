import subprocess, time
print(time.strftime("%H:%M:%S"), subprocess.run("nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader",
      shell=True, capture_output=True, text=True).stdout.strip())
