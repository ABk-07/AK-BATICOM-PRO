import getpass,hashlib,secrets
from pathlib import Path
p=getpass.getpass("Code secret (12 caracteres minimum): ")
if len(p)<12: raise SystemExit("12 caracteres minimum")
s=secrets.token_bytes(16);h=hashlib.pbkdf2_hmac("sha256",p.encode(),s,600000)
d=Path(".streamlit");d.mkdir(exist_ok=True)
(d/"secrets.toml").write_text(f'password_salt = "{s.hex()}"\npassword_hash = "{h.hex()}"\n')
print("Code enregistre")
