import hashlib, os
p = os.environ["FILE"]; print(p, hashlib.sha256(open(p, "rb").read()).hexdigest())
