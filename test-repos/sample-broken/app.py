"""Broken sample app — references a non-existent module to test retry logic."""
from flask import Flask
# This import will fail if the Dockerfile doesn't handle it
import nonexistent_package_xyz

app = Flask(__name__)

@app.route("/")
def home():
    return "Hello"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
