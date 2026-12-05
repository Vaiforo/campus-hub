import random
import time
from threading import Lock

from flask import Flask, jsonify, request

app = Flask(__name__)

posts = [
    {"id": 1, "author": "Admin", "title": "First Post", "content": "Hype Rocks!"},
    {"id": 2, "author": "User1", "title": "Another One", "content": "Totally agree"},
]
next_id = 3
posts_lock = Lock()


@app.get("/posts")
def get_posts():
    with posts_lock:
        snapshot = posts.copy()
    return jsonify(snapshot)


@app.get("/posts/<int:post_id>")
def get_post(post_id):
    with posts_lock:
        post = next((post for post in posts if post["id"] == post_id), None)
    if post is None:
        return jsonify({"error": "Post not found"}), 404

    time.sleep(random.uniform(0.1, 0.3))
    return jsonify(post)


@app.post("/posts")
def create_post():
    global next_id
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "title" not in data or "author" not in data:
        return jsonify({"error": "Bad"}), 400

    time.sleep(random.uniform(0.5, 1.5))
    with posts_lock:
        post = {
            "id": next_id,
            "author": data["author"],
            "title": data["title"],
            "content": data.get("content", ""),
        }
        posts.append(post)
        next_id += 1
    return jsonify(post), 201
