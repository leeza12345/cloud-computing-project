import ipaddress
import subprocess
import sys

import yaml

rules = yaml.safe_load(open(sys.argv[1]))["rules"]


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


for r in rules:
    name = r.get("name", "unnamed")
    if not 1 <= int(r["port"]) <= 65535:
        sys.exit(f"Rule '{name}': port must be 1-65535")
    if r["protocol"] not in ("tcp", "udp"):
        sys.exit(f"Rule '{name}': protocol must be tcp or udp")
    if r["action"] not in ("allow", "deny"):
        sys.exit(f"Rule '{name}': action must be allow or deny")
    ipaddress.ip_network(r["source"])

# Safety check: never lock yourself out of the server
if not any(r["port"] == 22 and r["protocol"] == "tcp" and r["action"] == "allow"
           for r in rules):
    sys.exit("Refusing to apply: no rule allows SSH (tcp 22). You would be locked out.")

run(["ufw", "--force", "reset"])
run(["ufw", "default", "deny", "incoming"])
run(["ufw", "default", "allow", "outgoing"])

for r in rules:
    src = "any" if r["source"] == "0.0.0.0/0" else r["source"]
    run(["ufw", r["action"], "from", src, "to", "any",
         "port", str(r["port"]), "proto", r["protocol"],
         "comment", r.get("name", "rule")])

run(["ufw", "--force", "enable"])
run(["ufw", "status", "numbered"])