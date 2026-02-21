"""
app.py
-------
Flask 대시보드 서버 — 글로벌 뷰티 숏폼 기획 에이전트

Routes:
  GET  /           → 대시보드 메인 페이지
  POST /analyze    → YouTube 검색 + 대본 생성 (JSON API)
  POST /download   → 기획서 HTML 다운로드

Usage:
  python app.py
  → http://localhost:5100
"""

import os
import sys
import json
import io
import logging
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_file

# ── Path setup ──────────────────────────────────────────────────────────────
SKILLS_DIR = Path(__file__).parent
sys.path.insert(0, str(SKILLS_DIR))

from youtube_analyzer import search_beauty_shorts
from writer_agent import generate_content_plan

# ── Flask setup ──────────────────────────────────────────────────────────────
TEMPLATE_DIR = SKILLS_DIR / "templates"
app = Flask(__name__, template_folder=str(TEMPLATE_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    """
    Accept: { "concept": "PDRN 겔 마스크 차 안에서 바르기" }
    Return: { "videos": [...], "content_plan": {...}, "error": null }
    """
    data = request.get_json(silent=True) or {}
    concept = (data.get("concept") or "").strip()

    if not concept:
        return jsonify({"error": "concept field is required", "videos": [], "content_plan": None}), 400

    logger.info(f"[/analyze] concept='{concept}'")

    try:
        # Step 1: Search YouTube Shorts — no date filter, sorted by view count
        logger.info("Searching YouTube Shorts...")
        videos = search_beauty_shorts(concept, days=0, max_results=3)
        logger.info(f"Found {len(videos)} videos")

        # Step 2: Generate content plan
        logger.info("Generating content plan...")
        content_plan = generate_content_plan(concept, videos)
        logger.info("Content plan ready")

        return jsonify({
            "videos": videos,
            "content_plan": content_plan,
            "error": None,
        })

    except Exception as e:
        logger.exception(f"Analysis failed: {e}")
        return jsonify({
            "error": str(e),
            "videos": [],
            "content_plan": None,
        }), 500


@app.route("/download", methods=["POST"])
def download():
    """
    Accept: { "html": "<full HTML string>", "filename": "optional-name.html" }
    Return: HTML file download
    """
    data = request.get_json(silent=True) or {}
    html_content = data.get("html", "")
    filename = data.get("filename") or f"beauty_brief_{datetime.now().strftime('%Y%m%d_%H%M')}.html"

    if not html_content:
        return jsonify({"error": "No HTML content provided"}), 400

    buffer = io.BytesIO(html_content.encode("utf-8"))
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="text/html",
    )


@app.route("/health")
def health():
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5100))
    print(f"""
╔══════════════════════════════════════════════════╗
║  ✨  GLOW PLAN — Beauty Shorts Planner           ║
║  http://localhost:{port}                           ║
║                                                  ║
║  Concept 입력 → YouTube 분석 → 대본 자동 생성    ║
╚══════════════════════════════════════════════════╝
""")
    app.run(host="0.0.0.0", port=port, debug=False)
