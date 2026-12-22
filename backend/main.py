import subprocess
from pathlib import Path
from typing import Literal

import paramiko
import yaml
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "firewall-rules.yaml"
APPLY = ROOT / "firewall" / "apply_firewall.py"
TF_DIR = ROOT / "terraform"
VM_KEY = (ROOT / "server" / ".vagrant" / "machines" / "cloud-server-1"
          / "virtualbox" / "private_key")
AWS_KEY = TF_DIR / "aws_key"

app = FastAPI()


class Choice(BaseModel):
    server: Literal["public", "private"]
    firewall: Literal["allow", "deny"]
    hypervisor: Literal["virtualbox", "hyperv"]


def ec2_ip():
    try:
        r = subprocess.run(["terraform", "output", "-raw", "public_ip"],
                           cwd=TF_DIR, capture_output=True, text=True, timeout=30)
        ip = r.stdout.strip()
        return ip if r.returncode == 0 and ip else None
    except Exception:
        return None


def run(client, cmd):
    _, out, err = client.exec_command(cmd)
    code = out.channel.recv_exit_status()
    return code, out.read().decode().strip(), err.read().decode().strip()


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/apply")
def apply(choice: Choice):
    if choice.hypervisor == "hyperv":
        return {"ok": False, "message":
                "No Hyper-V server is set up yet. Choose VirtualBox."}

    if choice.server == "private":
        host, port, user, key = "127.0.0.1", 2222, "vagrant", VM_KEY
        label = "the VirtualBox VM (private)"
    else:
        ip = ec2_ip()
        if not ip:
            return {"ok": False, "message":
                    "Could not find the AWS server. Run 'terraform apply' "
                    "in the terraform folder first."}
        host, port, user, key = ip, 22, "ubuntu", AWS_KEY
        label = f"AWS EC2 {ip} (public)"

    if not key.exists():
        return {"ok": False, "message": f"SSH key not found: {key}"}

    # doing the update of single source of truth  for firewall rules
    data = yaml.safe_load(RULES.read_text())
    for rule in data["rules"]:
        if rule["name"] == "book-app":
            rule["action"] = choice.firewall
    RULES.write_text(yaml.safe_dump(data, sort_keys=False))

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, port=port, username=user,
                       key_filename=str(key), timeout=15)
    except Exception as e:
        return {"ok": False, "message":
                f"Could not connect to {label}: {e}"}

    try:
        run(client, "cloud-init status --wait || true")
        sftp = client.open_sftp()
        sftp.put(str(RULES), "/tmp/firewall-rules.yaml")
        sftp.put(str(APPLY), "/tmp/apply_firewall.py")
        sftp.close()

        code, out, err = run(
            client,
            "sudo python3 /tmp/apply_firewall.py /tmp/firewall-rules.yaml")
        if code != 0:
            return {"ok": False,
                    "message": f"Connected to {label}, but the firewall "
                               "could not be applied.",
                    "details": err or out}

        _, hostname, _ = run(client, "hostname")
        _, status, _ = run(client, "sudo ufw status numbered")
        _, apps, _ = run(
            client, "sudo docker ps --format '{{.Names}} {{.Status}}'")
    finally:
        client.close()

    return {
        "ok": True,
        "message": f"Connected to {hostname} on {label}. Port 5000 is now "
                   f"{choice.firewall.upper()}.",
        "details": f"Running containers: {apps or 'none'}\n\n{status}",
    }
    