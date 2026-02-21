#!/usr/bin/env python3
"""
Web server for controlling the Weather Dashboard.
Runs on the Raspberry Pi and provides a browser UI for managing the display.
"""

import json
import subprocess
import time
from pathlib import Path

from flask import Flask, request, jsonify, redirect, url_for

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / "config.json"

app = Flask(__name__)


def load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return json.load(f)


def save_config(cfg: dict):
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=4)
        f.write("\n")


def git_info() -> dict:
    """Get current git commit info."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=SCRIPT_DIR, text=True, timeout=5
        ).strip()
        message = subprocess.check_output(
            ["git", "log", "-1", "--pretty=%s"],
            cwd=SCRIPT_DIR, text=True, timeout=5
        ).strip()
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=SCRIPT_DIR, text=True, timeout=5
        ).strip()
        return {"commit": commit, "message": message, "branch": branch}
    except Exception:
        return {"commit": "unknown", "message": "", "branch": "unknown"}


def git_pull() -> str:
    """Run git pull and return output."""
    result = subprocess.run(
        ["git", "pull", "origin", "main"],
        cwd=SCRIPT_DIR, capture_output=True, text=True, timeout=30
    )
    return result.stdout + result.stderr


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Weather Dashboard</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0f172a; color: #e2e8f0;
    min-height: 100vh; padding: 16px;
  }
  h1 { font-size: 1.4rem; margin-bottom: 16px; color: #f8fafc; }
  h2 { font-size: 1.1rem; margin-bottom: 8px; color: #94a3b8; }
  .card {
    background: #1e293b; border-radius: 12px; padding: 16px;
    margin-bottom: 12px;
  }
  .grid { display: grid; gap: 8px; }
  label { font-size: 0.85rem; color: #94a3b8; display: block; margin-bottom: 4px; }
  input, select {
    width: 100%; padding: 8px 12px; border-radius: 8px;
    border: 1px solid #334155; background: #0f172a; color: #e2e8f0;
    font-size: 0.95rem;
  }
  button, .btn {
    display: inline-block; padding: 10px 20px; border-radius: 8px;
    border: none; font-size: 0.95rem; cursor: pointer;
    font-weight: 600; text-align: center; width: 100%;
    margin-top: 8px;
  }
  .btn-primary { background: #3b82f6; color: #fff; }
  .btn-primary:hover { background: #2563eb; }
  .btn-green { background: #22c55e; color: #fff; }
  .btn-green:hover { background: #16a34a; }
  .btn-amber { background: #f59e0b; color: #000; }
  .btn-amber:hover { background: #d97706; }
  .status { font-size: 0.8rem; color: #64748b; margin-top: 8px; }
  .mono { font-family: monospace; font-size: 0.85rem; }
  .flash {
    background: #164e63; border: 1px solid #22d3ee; border-radius: 8px;
    padding: 10px 14px; margin-bottom: 12px; font-size: 0.9rem;
  }
  .flash.error { background: #4c1d1d; border-color: #f87171; }
  pre {
    background: #0f172a; padding: 8px; border-radius: 6px;
    overflow-x: auto; font-size: 0.8rem; margin-top: 8px;
  }
</style>
</head>
<body>
<h1>Weather Dashboard</h1>

{{FLASH}}

<div class="card">
  <h2>Display Mode</h2>
  <form method="POST" action="/mode">
    <select name="mode">
      <option value="weather" {{SEL_WEATHER}}>Weather Dashboard</option>
    </select>
    <button type="submit" class="btn btn-primary">Set Mode</button>
  </form>
  <div class="status">Current: {{CURRENT_MODE}}</div>
</div>

<div class="card">
  <h2>Configuration</h2>
  <form method="POST" action="/config">
    <div class="grid">
      <div>
        <label>Location Name</label>
        <input name="location_name" value="{{LOCATION_NAME}}">
      </div>
      <div>
        <label>Latitude</label>
        <input name="latitude" type="number" step="any" value="{{LATITUDE}}">
      </div>
      <div>
        <label>Longitude</label>
        <input name="longitude" type="number" step="any" value="{{LONGITUDE}}">
      </div>
      <div>
        <label>Units</label>
        <select name="units">
          <option value="metric" {{SEL_METRIC}}>Metric (C, m/s)</option>
          <option value="imperial" {{SEL_IMPERIAL}}>Imperial (F, mph)</option>
        </select>
      </div>
    </div>
    <button type="submit" class="btn btn-primary">Save Config</button>
  </form>
</div>

<div class="card">
  <h2>Software Update</h2>
  <div class="mono">
    Branch: {{GIT_BRANCH}} | Commit: {{GIT_COMMIT}}<br>
    {{GIT_MESSAGE}}
  </div>
  <form method="POST" action="/update">
    <button type="submit" class="btn btn-green">Pull Latest from GitHub</button>
  </form>
</div>

<div class="card">
  <h2>Actions</h2>
  <form method="POST" action="/restart-display">
    <button type="submit" class="btn btn-amber">Refresh Display Now</button>
  </form>
</div>

</body>
</html>"""


def render_page(flash=""):
    cfg = load_config()
    git = git_info()

    mode = cfg.get("display_mode", "weather")

    html = HTML_TEMPLATE
    html = html.replace("{{FLASH}}", flash)
    html = html.replace("{{CURRENT_MODE}}", mode)
    html = html.replace("{{SEL_WEATHER}}", 'selected' if mode == "weather" else "")
    html = html.replace("{{LOCATION_NAME}}", cfg.get("location_name", ""))
    html = html.replace("{{LATITUDE}}", str(cfg.get("latitude", "")))
    html = html.replace("{{LONGITUDE}}", str(cfg.get("longitude", "")))
    html = html.replace("{{SEL_METRIC}}", 'selected' if cfg.get("units") == "metric" else "")
    html = html.replace("{{SEL_IMPERIAL}}", 'selected' if cfg.get("units") == "imperial" else "")
    html = html.replace("{{GIT_BRANCH}}", git["branch"])
    html = html.replace("{{GIT_COMMIT}}", git["commit"])
    html = html.replace("{{GIT_MESSAGE}}", git["message"])

    return html


@app.route("/")
def index():
    return render_page()


@app.route("/mode", methods=["POST"])
def set_mode():
    mode = request.form.get("mode", "weather")
    cfg = load_config()
    cfg["display_mode"] = mode
    save_config(cfg)
    return render_page(flash=f'<div class="flash">Display mode set to: {mode}</div>')


@app.route("/config", methods=["POST"])
def set_config():
    cfg = load_config()
    cfg["location_name"] = request.form.get("location_name", cfg.get("location_name", ""))
    try:
        cfg["latitude"] = float(request.form.get("latitude", cfg.get("latitude")))
        cfg["longitude"] = float(request.form.get("longitude", cfg.get("longitude")))
    except (ValueError, TypeError):
        return render_page(flash='<div class="flash error">Invalid latitude/longitude values.</div>')
    cfg["units"] = request.form.get("units", cfg.get("units", "metric"))
    save_config(cfg)
    return render_page(flash='<div class="flash">Configuration saved.</div>')


@app.route("/update", methods=["POST"])
def update():
    output = git_pull()
    return render_page(flash=f'<div class="flash">Git pull complete:<pre>{output}</pre></div>')


@app.route("/restart-display", methods=["POST"])
def restart_display():
    try:
        venv_python = SCRIPT_DIR / "venv" / "bin" / "python"
        dashboard_script = SCRIPT_DIR / "weather_dashboard.py"
        subprocess.Popen(
            [str(venv_python), str(dashboard_script)],
            cwd=SCRIPT_DIR
        )
        msg = "Display refresh triggered."
    except Exception as e:
        msg = f"Error: {e}"
    return render_page(flash=f'<div class="flash">{msg}</div>')


@app.route("/status")
def status():
    cfg = load_config()
    git = git_info()
    cache_path = cfg.get("cache_file", "/tmp/weather_cache.json")
    try:
        with open(cache_path) as f:
            cache = json.load(f)
        last_fetch = cache.get("fetched_at", 0)
        age_min = (time.time() - last_fetch) / 60
        weather_status = f"Cache age: {age_min:.0f} min"
    except Exception:
        weather_status = "No cache"

    return jsonify({
        "mode": cfg.get("display_mode", "weather"),
        "location": cfg.get("location_name", ""),
        "git": git,
        "weather_cache": weather_status,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
