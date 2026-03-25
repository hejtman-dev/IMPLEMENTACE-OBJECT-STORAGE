from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from flask import Flask, Response, flash, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

API_BASE_URL = os.getenv("STORAGE_API_URL", "http://127.0.0.1:8000")
DEFAULT_USER_ID = "anonymous"


def current_user_id() -> str:
    return session.get("user_id", DEFAULT_USER_ID)


def api_headers(*, include_json: bool = False) -> dict[str, str]:
    headers = {"X-User-Id": current_user_id()}
    if include_json:
        headers["Content-Type"] = "application/json"
    return headers


def api_request(path: str, *, method: str = "GET", data: bytes | None = None, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
    request_headers = headers or {}
    req = urllib.request.Request(
        f"{API_BASE_URL}{path}",
        data=data,
        headers=request_headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def get_files() -> list[dict[str, Any]]:
    status_code, payload = api_request("/files", headers=api_headers())
    if status_code != 200:
        return []
    return json.loads(payload.decode("utf-8"))


@app.get("/")
def index() -> str:
    files = get_files()
    return render_template(
        "index.html",
        files=files,
        user_id=current_user_id(),
        api_base_url=API_BASE_URL,
    )


@app.post("/user")
def set_user() -> Response:
    user_id = request.form.get("user_id", "").strip() or DEFAULT_USER_ID
    session["user_id"] = user_id
    flash(f"Active user switched to '{user_id}'.", "success")
    return redirect(url_for("index"))


@app.post("/upload")
def upload() -> Response:
    uploaded_file = request.files.get("file")
    if uploaded_file is None or uploaded_file.filename == "":
        flash("Choose a file before uploading.", "error")
        return redirect(url_for("index"))

    boundary = "----FlaskStorageBoundary"
    file_bytes = uploaded_file.read()
    filename = uploaded_file.filename
    content_type = uploaded_file.mimetype or "application/octet-stream"

    body = (
        f"--{boundary}\r\n".encode("utf-8")
        + f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("utf-8")
        + f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
        + file_bytes
        + f"\r\n--{boundary}--\r\n".encode("utf-8")
    )

    headers = api_headers()
    headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    status_code, payload = api_request("/files/upload", method="POST", data=body, headers=headers)

    if status_code != 201:
        flash(f"Upload failed: {payload.decode('utf-8')}", "error")
        return redirect(url_for("index"))

    result = json.loads(payload.decode("utf-8"))
    flash(f"Uploaded '{result['filename']}' successfully.", "success")
    return redirect(url_for("index"))


@app.get("/download/<file_id>")
def download(file_id: str) -> Response:
    status_code, payload = api_request(f"/files/{file_id}", headers=api_headers())
    if status_code != 200:
        flash("Download failed.", "error")
        return redirect(url_for("index"))

    file_record = next((item for item in get_files() if item["id"] == file_id), None)
    download_name = file_record["filename"] if file_record else file_id
    return Response(
        payload,
        mimetype="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


@app.post("/delete/<file_id>")
def delete(file_id: str) -> Response:
    status_code, payload = api_request(f"/files/{file_id}", method="DELETE", headers=api_headers())
    if status_code != 200:
        flash(f"Delete failed: {payload.decode('utf-8')}", "error")
        return redirect(url_for("index"))

    flash("File deleted.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
