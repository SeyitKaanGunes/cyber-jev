"""Colab kernel'inde: /content/part_* dosyalarını sırayla birleştirip /content/cyberjev.tgz yapar, SHA-256 doğrular."""
import glob, hashlib, os
parts = sorted(glob.glob("/content/part_*"))
with open("/content/cyberjev.tgz", "wb") as out:
    for p in parts:
        out.write(open(p, "rb").read())
h = hashlib.sha256(open("/content/cyberjev.tgz", "rb").read()).hexdigest()
expected = os.environ.get("SHA", "")
print(len(parts), "parça;", os.path.getsize("/content/cyberjev.tgz"), "bayt;", "SHA OK" if h == expected else f"SHA UYUŞMUYOR {h}")
