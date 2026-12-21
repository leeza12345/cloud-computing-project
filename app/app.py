import os
import shutil
import socket
import subprocess
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)


def _run_optional(cmd):
    if not shutil.which(cmd[0]):
        return None
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
        out = (res.stdout or res.stderr or "").strip()
        return out or None
    except Exception:
        return None


@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")


@app.route("/api/apply", methods=["POST"])
def api_apply():
    data = request.get_json(silent=True) or {}
    server = data.get("server", "private")
    firewall = data.get("firewall", "deny")
    hypervisor = data.get("hypervisor", "virtualbox")

    if hypervisor == "hyperv":
        return jsonify({
            "ok": False,
            "message": "No Hyper-V server is set up yet. Choose VirtualBox.",
            "details": ""
        }), 400

    hostname = socket.gethostname()
    deploy_env = os.getenv("DEPLOY_ENV", "unknown")
    deploy_target = os.getenv("DEPLOY_TARGET", "unknown")

    ufw_status = _run_optional(["ufw", "status"])
    details_parts = [
        f"Host: {hostname}",
        f"DEPLOY_ENV: {deploy_env}",
        f"DEPLOY_TARGET: {deploy_target}",
    ]
    if ufw_status:
        details_parts.append(ufw_status)

    return jsonify({
        "ok": True,
        "message": f"Connected to {hostname} ({server}). Firewall is {firewall.upper()} ({hypervisor}).",
        "details": "\n".join(details_parts),
    }), 200


@app.route("/health")
def health():
    return "OK", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)