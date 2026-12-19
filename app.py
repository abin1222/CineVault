from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
THUMB_DIR = BASE_DIR / "thumbnails"
DB_PATH = BASE_DIR / "cinevault.db"
MAX_UPLOAD_MB = int(os.environ.get("CINEVAULT_MAX_UPLOAD_MB", "2048"))
ALLOWED_EXTENSIONS = {
    ".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mpg", ".mpeg",
    ".mts", ".m2ts", ".wmv", ".3gp"
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
UPLOAD_DIR.mkdir(exist_ok=True)
THUMB_DIR.mkdir(exist_ok=True)


def db():
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS clips (
            id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            duration REAL,
            width INTEGER,
            height INTEGER,
            codec TEXT,
            fps TEXT,
            thumbnail TEXT,
            tags TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def probe_video(path: Path) -> dict[str, Any]:
    """Read basic media metadata when ffprobe is installed; otherwise return empty metadata."""
    if not shutil.which("ffprobe"):
        return {}
    command = [
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_name,width,height,r_frame_rate,codec_type",
        "-of", "json", str(path)
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=True)
        data = json.loads(result.stdout or "{}")
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), {})
        duration = float(data.get("format", {}).get("duration", 0) or 0)
        fps = video.get("r_frame_rate", "")
        if "/" in fps:
            numerator, denominator = fps.split("/", 1)
            try:
                fps = f"{float(numerator) / float(denominator):.2f} fps" if float(denominator) else ""
            except ValueError:
                pass
        return {
            "duration": duration or None,
            "width": video.get("width"),
            "height": video.get("height"),
            "codec": video.get("codec_name"),
            "fps": fps or None,
        }
    except (subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        return {}


def make_thumbnail(source: Path, clip_id: str) -> str | None:
    if not shutil.which("ffmpeg"):
        return None
    target_name = f"{clip_id}.jpg"
    target = THUMB_DIR / target_name
    command = [
        "ffmpeg", "-y", "-ss", "00:00:01", "-i", str(source),
        "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "4", str(target)
    ]
    try:
        subprocess.run(command, capture_output=True, timeout=60, check=True)
        return target_name if target.exists() else None
    except subprocess.SubprocessError:
        return None


def clip_to_dict(row):
    item = dict(row)
    item["tags"] = [tag.strip() for tag in item["tags"].split(",") if tag.strip()]
    return item


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/clips")
def list_clips():
    query = request.args.get("q", "").strip().lower()
    tag = request.args.get("tag", "").strip().lower()
    conn = db()
    rows = conn.execute("SELECT * FROM clips ORDER BY created_at DESC").fetchall()
    conn.close()
    clips = [clip_to_dict(row) for row in rows]
    if query:
        clips = [
            c for c in clips
            if query in c["filename"].lower()
            or query in c["notes"].lower()
            or any(query in t.lower() for t in c["tags"])
        ]
    if tag:
        clips = [c for c in clips if any(tag == t.lower() for t in c["tags"])]
    return jsonify(clips)


@app.post("/api/clips")
def upload_clip():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Choose a video file first."}), 400

    original_name = secure_filename(uploaded.filename)
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({"error": f"Unsupported file type: {extension or 'unknown'}"}), 415

    clip_id = str(uuid.uuid4())
    stored_name = f"{clip_id}{extension}"
    destination = UPLOAD_DIR / stored_name
    uploaded.save(destination)

    try:
        hasher = hashlib.sha256()
        with destination.open("rb") as media_file:
            for chunk in iter(lambda: media_file.read(1024 * 1024), b""):
                hasher.update(chunk)
        digest = hasher.hexdigest()
        metadata = probe_video(destination)
        thumbnail = make_thumbnail(destination, clip_id)
        now = datetime.now(timezone.utc).isoformat()
        conn = db()
        conn.execute("""
            INSERT INTO clips
            (id, filename, stored_name, file_size, duration, width, height, codec, fps,
             thumbnail, tags, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?)
        """, (
            clip_id, original_name, stored_name, destination.stat().st_size,
            metadata.get("duration"), metadata.get("width"), metadata.get("height"),
            metadata.get("codec"), metadata.get("fps"), thumbnail, now
        ))
        conn.commit()
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
        conn.close()
        result = clip_to_dict(row)
        result["sha256"] = digest
        return jsonify(result), 201
    except Exception:
        destination.unlink(missing_ok=True)
        raise


@app.patch("/api/clips/<clip_id>")
def update_clip(clip_id):
    payload = request.get_json(silent=True) or {}
    tags = payload.get("tags", [])
    if isinstance(tags, str):
        tags = [part.strip() for part in tags.split(",")]
    tags = [str(t).strip()[:40] for t in tags if str(t).strip()]
    tags_string = ",".join(dict.fromkeys(tags))
    notes = str(payload.get("notes", ""))[:5000]

    conn = db()
    cursor = conn.execute(
        "UPDATE clips SET tags = ?, notes = ? WHERE id = ?",
        (tags_string, notes, clip_id)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    conn.close()
    if cursor.rowcount == 0:
        return jsonify({"error": "Clip not found."}), 404
    return jsonify(clip_to_dict(row))


@app.delete("/api/clips/<clip_id>")
def delete_clip(clip_id):
    conn = db()
    row = conn.execute("SELECT stored_name, thumbnail FROM clips WHERE id = ?", (clip_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Clip not found."}), 404
    conn.execute("DELETE FROM clips WHERE id = ?", (clip_id,))
    conn.commit()
    conn.close()
    (UPLOAD_DIR / row["stored_name"]).unlink(missing_ok=True)
    if row["thumbnail"]:
        (THUMB_DIR / row["thumbnail"]).unlink(missing_ok=True)
    return jsonify({"ok": True})


@app.get("/media/<path:filename>")
def media(filename):
    return send_from_directory(UPLOAD_DIR, filename, as_attachment=False)


@app.get("/thumbnails/<path:filename>")
def thumbnail(filename):
    return send_from_directory(THUMB_DIR, filename, as_attachment=False)


@app.get("/api/stats")
def stats():
    conn = db()
    row = conn.execute("""
        SELECT COUNT(*) AS clips, COALESCE(SUM(file_size), 0) AS bytes,
               COALESCE(SUM(duration), 0) AS seconds
        FROM clips
    """).fetchone()
    conn.close()
    return jsonify(dict(row))


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": f"File exceeds the {MAX_UPLOAD_MB} MB upload limit."}), 413


if __name__ == "__main__":
    db().close()
    app.run(host="127.0.0.1", port=5000, debug=True)
