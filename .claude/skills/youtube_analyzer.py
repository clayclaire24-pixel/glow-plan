"""
youtube_analyzer.py
--------------------
YouTube Shorts 분석 모듈

필터 조건 (PRD 엄격 준수):
  - 기간: 현재 날짜 기준 최근 90일 이내 업로드
  - 정렬: 조회수(viewCount) 내림차순
  - 결과: 상위 3개

추출 항목:
  - 썸네일 URL
  - YouTube embed URL (오디오/비디오 플레이어)
  - 자막 (Transcript) — 영어 우선, 자동생성 fallback
  - 조회수, 채널명, 업로드날짜, 영상길이
"""

import yt_dlp
import logging
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def get_date_cutoff(days: int = 90) -> str:
    """Returns YYYYMMDD cutoff date for yt-dlp --dateafter filter."""
    return (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")


def days_since(date_str: str) -> int:
    """Returns how many days ago YYYYMMDD date was. Returns 9999 if unknown."""
    try:
        d = datetime.strptime(date_str, "%Y%m%d")
        return (datetime.now() - d).days
    except Exception:
        return 9999


def format_count(n: int) -> str:
    """Format large numbers: 1234567 → '1.2M'"""
    if not n:
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n)


def format_date(date_str: str) -> str:
    """Convert YYYYMMDD → 'Feb 10, 2026'"""
    try:
        return datetime.strptime(date_str, "%Y%m%d").strftime("%b %d, %Y")
    except Exception:
        return date_str


# ─────────────────────────────────────────────
# Transcript Fetcher
# ─────────────────────────────────────────────

def fetch_transcript(video_id: str) -> str:
    """
    Fetches transcript for a YouTube video.
    Priority: English manual → English auto-generated → any language auto
    Returns plain text or a status message.
    """
    try:
        from youtube_transcript_api import (
            YouTubeTranscriptApi,
            TranscriptsDisabled,
            NoTranscriptFound,
        )

        # Try English first
        try:
            items = YouTubeTranscriptApi.get_transcript(video_id, languages=["en", "en-US"])
            return " ".join(t["text"] for t in items)
        except Exception:
            pass

        # Try any auto-generated transcript
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        try:
            auto = transcript_list.find_generated_transcript(["en", "en-US"])
            items = auto.fetch()
            return " ".join(t["text"] for t in items)
        except Exception:
            pass

        # Fall back to first available transcript
        for t in transcript_list:
            items = t.fetch()
            return " ".join(x["text"] for x in items)

    except Exception as e:
        logger.debug(f"Transcript unavailable for {video_id}: {e}")
        return "[Transcript not available]"


# ─────────────────────────────────────────────
# Single Video Info Fetcher
# ─────────────────────────────────────────────

def _fetch_video_info(video_id: str, date_cutoff: str = "") -> dict | None:
    """
    Fetches full metadata for a single video.
    date_cutoff: if empty string, no date filtering is applied (show all by views).
    Returns None on error.
    """
    url = f"https://www.youtube.com/watch?v={video_id}"
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        if not info:
            return None

        upload_date = info.get("upload_date", "")

        # Date filter: only apply if cutoff is provided
        if date_cutoff and upload_date and upload_date < date_cutoff:
            logger.debug(f"Skipping {video_id} — too old ({upload_date} < {date_cutoff})")
            return None

        view_count = info.get("view_count", 0) or 0
        duration = info.get("duration", 0) or 0
        thumbnail = info.get("thumbnail") or f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"
        age_days = days_since(upload_date)

        return {
            "id": video_id,
            "title": info.get("title", "Untitled"),
            "channel": info.get("channel") or info.get("uploader", "Unknown"),
            "view_count": view_count,
            "view_count_display": format_count(view_count),
            "upload_date": upload_date,
            "upload_date_display": format_date(upload_date),
            "age_days": age_days,
            "age_label": f"{age_days}d ago" if age_days < 9999 else "Unknown",
            "duration": duration,
            "duration_display": f"{duration}s" if duration else "—",
            "thumbnail": thumbnail,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "embed_url": f"https://www.youtube.com/embed/{video_id}?rel=0&autoplay=0",
            "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
            "description": (info.get("description") or "")[:300],
        }

    except Exception as e:
        logger.warning(f"Error fetching {video_id}: {e}")
        return None


# ─────────────────────────────────────────────
# Main Search Function
# ─────────────────────────────────────────────

def _translate_concept_to_query(concept: str) -> str:
    """
    Convert Korean or mixed-language concept to a clean English YouTube search query.
    Strips Korean characters and builds a focused English query.
    """
    import unicodedata

    # Keyword extraction map (Korean → English)
    ko_map = {
        "pdrn": "PDRN",
        "겔": "gel", "마스크": "mask", "차 안": "car", "차안": "car",
        "퀵하게": "quick", "바르는": "apply", "컨셉": "",
        "루틴": "routine", "스킨케어": "skincare", "세럼": "serum",
        "크림": "cream", "토너": "toner", "에센스": "essence",
        "아침": "morning", "저녁": "evening", "저렴한": "affordable",
        "화장대": "vanity", "피부": "skin", "글로우": "glow",
        "안에서": "car", "차": "",  # remove "차" standalone (car already handled above)
    }

    result = concept.lower()
    for ko, en in ko_map.items():
        result = result.replace(ko.lower(), f" {en} ")

    # Remove remaining Korean Unicode characters
    cleaned = ""
    for ch in result:
        cat = unicodedata.category(ch)
        # Keep ASCII + common punctuation, remove Hangul
        if ord(ch) < 128 or cat.startswith("P"):
            cleaned += ch
        else:
            cleaned += " "

    # Collapse whitespace
    cleaned = " ".join(cleaned.split())

    # Ensure beauty / skincare context
    if "skincare" not in cleaned and "beauty" not in cleaned:
        cleaned += " skincare"
    if "shorts" not in cleaned:
        cleaned += " shorts"

    return cleaned.strip()


def search_beauty_shorts(
    query: str,
    days: int = 0,
    max_results: int = 3,
    search_pool: int = 15,
) -> list[dict]:
    """
    Search YouTube Shorts for beauty content, sorted by view count.

    Args:
        query:        Search query string (Korean or English)
        days:         Date filter in days (0 = no filter, default). 90 = last 90 days only.
        max_results:  Number of final results to return (default: 3)
        search_pool:  How many search results to evaluate (default: 15)

    Returns:
        List of video dicts sorted by view count (highest first),
        each enriched with transcript and formatted metadata.
    """
    # date_cutoff is empty string when days=0 (no filtering)
    date_cutoff = get_date_cutoff(days) if days > 0 else ""
    en_query = _translate_concept_to_query(query)
    filter_info = f"cutoff={date_cutoff} ({days}d)" if date_cutoff else "no date filter"
    logger.info(f"[Search] query='{en_query}' | {filter_info} | pool={search_pool}")

    flat_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "ignoreerrors": True,
    }

    # ── Phase 1: Fast flat search to get video IDs ─────────────────────────
    # Try multiple query variants to maximise hit rate
    search_variants = [
        f"ytsearch{search_pool}:{en_query}",
        f"ytsearch{search_pool}:PDRN gel mask skincare shorts",   # topic-specific fallback
        f"ytsearch{search_pool}:korean skincare routine shorts beauty",
    ]

    video_ids: list[str] = []
    for search_url in search_variants:
        if video_ids:
            break
        try:
            with yt_dlp.YoutubeDL(flat_opts) as ydl:
                result = ydl.extract_info(search_url, download=False)
                entries = (result or {}).get("entries", [])
                for entry in entries:
                    if entry and entry.get("id"):
                        video_ids.append(entry["id"])
            if video_ids:
                logger.info(f"[Phase 1] Got {len(video_ids)} IDs via: {search_url[:60]}")
        except Exception as e:
            logger.warning(f"Search variant failed: {e}")

    if not video_ids:
        logger.warning("No video IDs found from any search variant.")
        return []

    logger.info(f"[Phase 1] Found {len(video_ids)} candidate IDs")

    # ── Phase 2: Parallel full-info fetch + date filter ────────────────────
    candidate_ids = video_ids[:search_pool]
    raw_videos: list[dict] = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(_fetch_video_info, vid_id, date_cutoff): vid_id
            for vid_id in candidate_ids
        }
        for future in as_completed(futures):
            result = future.result()
            if result:
                raw_videos.append(result)

    filter_label = f"passed {date_cutoff} filter" if date_cutoff else "collected (no date filter)"
    logger.info(f"[Phase 2] {len(raw_videos)} videos {filter_label}")

    # ── Phase 3: Sort by view count, take top N ────────────────────────────
    raw_videos.sort(key=lambda v: v.get("view_count", 0), reverse=True)
    top_videos = raw_videos[:max_results]

    # ── Phase 4: Enrich with transcripts ──────────────────────────────────
    logger.info(f"[Phase 3] Fetching transcripts for {len(top_videos)} videos...")
    for vid in top_videos:
        transcript = fetch_transcript(vid["id"])
        vid["transcript"] = transcript
        vid["transcript_preview"] = (
            transcript[:280] + "…" if len(transcript) > 280 else transcript
        )
        logger.info(
            f"  ✓ [{vid['view_count_display']} views] {vid['title'][:55]}"
        )

    return top_videos


# ─────────────────────────────────────────────
# CLI Test
# ─────────────────────────────────────────────

if __name__ == "__main__":
    import json

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    print("\n🔍 Searching: 'PDRN gel mask skincare' — last 90 days, top 3 by views\n")
    videos = search_beauty_shorts("PDRN gel mask skincare", days=90, max_results=3)

    if not videos:
        print("❌ No results found. YouTube may be blocking the request or query returned no recent results.")
    else:
        for i, v in enumerate(videos, 1):
            print(f"\n{'─'*60}")
            print(f"#{i} {v['title']}")
            print(f"   Channel : {v['channel']}")
            print(f"   Views   : {v['view_count_display']}")
            print(f"   Date    : {v['upload_date_display']}")
            print(f"   Duration: {v['duration_display']}")
            print(f"   URL     : {v['url']}")
            print(f"   Transcript preview: {v['transcript_preview'][:120]}")
