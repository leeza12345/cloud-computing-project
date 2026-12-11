import os
import socket
from flask import Flask, render_template, request

app = Flask(__name__)

BOOKS = {
    "Mystery": "Murder on the Orient Express by Agatha Christie",
    "Romance": "Pride and Prejudice by Jane Austen",
    "Fantasy": "The Cruel Prince by Holly Black",
}

@app.route("/", methods=["GET", "POST"])
def home():
    name = None
    genre = None
    book = None

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        genre = request.form.get("genre", "")
        book = BOOKS.get(genre)

    return render_template(
        "index.html",
        name=name,
        genre=genre,
        book=book,
        genres=list(BOOKS.keys()),
        environment=os.getenv("DEPLOY_ENV", "unknown"),
        target=os.getenv("DEPLOY_TARGET", "unknown"),
        host=socket.gethostname(),
    )

@app.route("/health")
def health():
    return "OK", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)