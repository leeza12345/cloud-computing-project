import os
import socket
from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify(
        message="Hello from the hybrid cloud platform!",
        environment=os.getenv("DEPLOY_ENV", "unknown"),   # private / public
        target=os.getenv("DEPLOY_TARGET", "unknown"),     # aws / azure / kvm ...
        host=socket.gethostname(),
    )

@app.route("/health")
def health():
    return "OK", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)