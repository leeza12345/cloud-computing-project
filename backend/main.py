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
KEY = (ROOT / "server" / ".vagrant" / "machines" / "cloud-server-1"
       / "virtualbox" / "private_key")
HOST, PORT, USER = "127.0.0.1", 2222, "vagrant"

app = FastAPI()


class Choice(BaseModel):
    server: Literal["public", "private"]
    firewall: Literal["allow", "deny"]
    hypervisor: Literal["virtualbox", "hyperv"]


def run(client, cmd):
    _, out, err = client.exec_command(cmd)
    code = out.channel.recv_exit_status()
    return code, out.read().decode().strip(), err.read().decode().strip()


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/apply")
def apply(choice: Choice):
    if choice.server == "public":
        return {"ok": False, "message":
                "Public server isnt connected yet..."}
    if choice.hypervisor == "hyperv":
        return {"ok": False, "message":
                "No Hyper-V server is set up yet. Choose VirtualBox for now."}

    # 1. Update the single source of truth for firewall rules
    data = yaml.safe_load(RULES.read_text())
    for rule in data["rules"]:
        if rule["name"] == "book-app":
            rule["action"] = choice.firewall
    RULES.write_text(yaml.safe_dump(data, sort_keys=False))

    # 2. Connect to the server
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, port=PORT, username=USER,
                       key_filename=str(KEY), timeout=10)
    except Exception as e:
        return {"ok": False, "message":
                f"Could not connect to the server: {e}. "
                "Is the VM running? Check with 'vagrant status'."}

    # 3. Send the rules and apply them
    try:
        sftp = client.open_sftp()
        sftp.put(str(RULES), "/tmp/firewall-rules.yaml")
        sftp.put(str(APPLY), "/tmp/apply_firewall.py")
        sftp.close()

        code, out, err = run(
            client,
            "sudo python3 /tmp/apply_firewall.py /tmp/firewall-rules.yaml")
        if code != 0:
            return {"ok": False, "message": "Connected, but applying the "
                    "firewall failed.", "details": err or out}

        _, hostname, _ = run(client, "hostname")
        _, status, _ = run(client, "sudo ufw status numbered")
    finally:
        client.close()

    return {
        "ok": True,
        "message": f"Connected successfully:) to {hostname} (VirtualBox, "
                   f"private). Port 5000 is now {choice.firewall.upper()}!!",
        "details": status,
    }