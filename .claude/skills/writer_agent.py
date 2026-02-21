"""
writer_agent.py
----------------
Writer 에이전트 — 벤치마크 영상 분석 + 영어 대본 자동 생성

스타일 가이드(my_style.md) 규칙을 완전히 내재화하여 동작:
  - 100% 영어 Voiceover
  - 첫 3초 Hook (A/B/A+B)
  - 컷별 [Visual / Audio / Edit] 형식
  - CapCut 비트 싱크 지침 포함
"""

import re
from datetime import datetime


# ─────────────────────────────────────────────
# Hook Templates (Creator Voice)
# ─────────────────────────────────────────────

HOOKS_BY_TOPIC = {
    "pdrn": [
        "Wait — I put this PDRN gel on before I started driving and my skin was literally GLOWING by the time I parked.",
        "No one warned me that PDRN would change my entire skincare philosophy.",
        "POV: You discover PDRN at 11 PM and proceed to re-evaluate every product in your bathroom.",
    ],
    "mask": [
        "I did a gel mask in the car on the way to dinner and I genuinely got a compliment within 10 minutes of arriving.",
        "This gel mask is what happens when K-beauty scientists take skincare very personally.",
        "Wait — why does this $__ mask work better than my $200 serum?",
    ],
    "routine": [
        "I need to tell you about the 3 products that actually changed my skin — not the ones that promised to.",
        "POV: You simplify your routine down to 3 steps and your skin finally starts cooperating.",
        "The skincare routine that brands don't want you to know about — because it's embarrassingly simple.",
    ],
    "default": [
        "Wait — I need to tell you about this immediately.",
        "POV: You find a skincare product that actually works and you panic about it.",
        "I've been doing this wrong for two years and I'm low-key furious about it.",
    ],
}

# ─────────────────────────────────────────────
# BGM Recommendation Database
# ─────────────────────────────────────────────

BGM_RECOMMENDATIONS = {
    "pdrn": {
        "primary": {
            "track": "\"Love You So\" — King & Queen (Viral TikTok Edit)",
            "style": "Warm, cinematic lo-fi with soft piano keys — matches the glow/luxury feel",
            "search": 'Search TikTok Sounds: "Love You So skincare" or "aesthetic skincare bgm"',
            "bpm": "~90 BPM (relaxed, beats every ~0.7s — good for slow gel application cuts)",
        },
        "alternative": [
            {
                "track": "\"Golden Hour\" — JVKE (Short Edit)",
                "style": "Upbeat, emotional — works for reveal/transformation moments",
                "search": 'TikTok: "golden hour skincare" sound',
            },
            {
                "track": "Soft K-pop instrumental (trending on Reels)",
                "style": "Use any trending Reels audio tagged #skincare — algorithm boost",
                "search": 'Instagram Reels: tap 🎵 → search "skincare" → filter by trending',
            },
            {
                "track": "\"Espresso\" — Sabrina Carpenter (Sped-up)",
                "style": "Playful, fast-paced — use for 15s quick-cut version only",
                "search": 'TikTok: "espresso sped up" — widely used in beauty content',
            },
        ],
        "per_cut": [
            "CUT 1 (HOOK): Drop the beat HERE — silence for 0.5s ASMR, then music kicks in on your impact line",
            "CUT 2 (RELATE): Music plays at 60% volume — VO takes priority",
            "CUT 3 (DEMO): Music slightly louder, let the beat drops sync to your application strokes",
            "CUT 4 (REVEAL): BEAT DROP at the exact reveal moment — maximum impact",
            "CUT 5 (CTA): Music fades to 40% — spoken CTA must be clear",
        ],
    },
    "default": {
        "primary": {
            "track": "Trending Beauty Sound on TikTok (updated weekly)",
            "style": "Soft, aspirational, slight cinematic quality — avoids overshadowing the VO",
            "search": 'TikTok Sounds: search "skincare aesthetic" → sort by Most Used',
            "bpm": "80–100 BPM for demo videos, 110–130 BPM for energetic quick cuts",
        },
        "alternative": [
            {
                "track": "\"Romantic\" — Violin Cover (Lo-fi Edit)",
                "style": "Elegant, European — works well for luxury skincare positioning",
                "search": 'TikTok: "romantic violin skincare" or CapCut music library → "elegant beauty"',
            },
            {
                "track": "\"Ceilings\" — Lizzy McAlpine (Slowed)",
                "style": "Dreamy, introspective — ideal for morning routine or self-care angle",
                "search": 'TikTok: "ceilings slowed" sound',
            },
            {
                "track": "Original trending sound from your benchmark videos",
                "style": "Use the exact same audio as your top-performing benchmark if possible",
                "search": "Open each benchmark video → tap the audio name → 'Use this sound'",
            },
        ],
        "per_cut": [
            "CUT 1 (HOOK): Beat drop or music start synced to your first word",
            "CUT 2 (RELATE): Lower music volume to 50–60% — VO clarity is critical",
            "CUT 3 (DEMO): Raise music back to 70% — let beats guide the cut rhythm",
            "CUT 4 (REVEAL): Loudest music moment — the emotional peak",
            "CUT 5 (CTA): Music fades out — leave silence for spoken CTA to land",
        ],
    },
}

ASMR_HOOKS = {
    "gel": "*(ASMR: Translucent gel being pressed from the tube — catches the car window light, slight squelch sound)*",
    "cream": "*(ASMR: Rich cream being swirled in a jar — the drag of the spatula against glass)*",
    "serum": "*(ASMR: Dropper releasing serum onto fingertip — soft plop sound, fluid catching light)*",
    "default": "*(ASMR: Product texture being revealed — close-up, natural light, satisfying sound)*",
}


# ─────────────────────────────────────────────
# Pattern Extraction from Benchmark Videos
# ─────────────────────────────────────────────

def _detect_hook_type(title: str, transcript: str) -> str:
    """Detect hook pattern used in a video."""
    t = (title + " " + transcript).lower()
    if any(w in t for w in ["pov:", "pov "]):
        return "POV narrative"
    if any(w in t for w in ["asmr", "satisfying", "texture", "sound"]):
        return "ASMR/sensory"
    if any(w in t for w in ["wait", "i need to tell you", "no one"]):
        return "revelation/impact"
    if any(w in t for w in ["this changed", "game changer", "life changing"]):
        return "transformation"
    return "direct statement"


def _detect_setting(title: str, transcript: str, description: str) -> str:
    """Detect shooting setting from video metadata."""
    combined = (title + " " + transcript + " " + description).lower()
    if any(w in combined for w in ["car", "driving", "parked", "commute", "uber"]):
        return "car"
    if any(w in combined for w in ["vanity", "mirror", "desk", "bathroom", "sink"]):
        return "vanity"
    return "unspecified"


def extract_patterns(videos: list[dict]) -> dict:
    """
    Analyze benchmark videos and extract actionable patterns.
    Returns a structured insights dict used by the Writer.
    """
    if not videos:
        return {
            "hook_types": ["impact statement"],
            "common_settings": ["car"],
            "avg_duration": 30,
            "winning_elements": [],
            "top_hook_lines": [],
            "dominant_hook": "revelation/impact",
        }

    hook_types = []
    settings = []
    durations = []
    top_hooks = []
    elements = []

    for vid in videos:
        title = vid.get("title", "")
        transcript = vid.get("transcript", "")
        description = vid.get("description", "")
        duration = vid.get("duration", 30) or 30

        hook_types.append(_detect_hook_type(title, transcript))
        settings.append(_detect_setting(title, transcript, description))
        durations.append(duration)

        # Extract first line of transcript as observed hook
        first_line = transcript.split(".")[0].strip() if transcript else ""
        if first_line and first_line != "[Transcript not available]":
            top_hooks.append(first_line[:120])

        # Detect common content elements
        combined = (title + " " + transcript).lower()
        if any(w in combined for w in ["$", "price", "affordable", "cheap", "under"]):
            elements.append("price-anchor")
        if any(w in combined for w in ["before", "after", "transform", "glow up"]):
            elements.append("before-after")
        if any(w in combined for w in ["k-beauty", "korean", "k beauty"]):
            elements.append("k-beauty-angle")
        if any(w in combined for w in ["pdrn", "retinol", "niacinamide", "vitamin c", "ceramide"]):
            elements.append("ingredient-education")
        if any(w in combined for w in ["routine", "step", "steps"]):
            elements.append("routine-format")

    avg_dur = int(sum(durations) / max(len(durations), 1))
    dominant_hook = max(set(hook_types), key=hook_types.count) if hook_types else "impact statement"

    return {
        "hook_types": hook_types,
        "common_settings": list(set(settings)),
        "avg_duration": avg_dur,
        "winning_elements": list(set(elements)),
        "top_hook_lines": top_hooks[:3],
        "dominant_hook": dominant_hook,
    }


# ─────────────────────────────────────────────
# Concept Parser
# ─────────────────────────────────────────────

def _parse_concept(concept: str) -> dict:
    """
    Parse Korean or English concept string into structured data.
    Detects product type, setting, and content angle.
    """
    c = concept.lower()

    # Product type detection
    product_key = "default"
    product_name = "the product"
    if "pdrn" in c:
        product_key = "pdrn"
        product_name = "PDRN gel"
    elif "mask" in c or "마스크" in concept:
        product_key = "mask"
        product_name = "gel mask"
    elif "routine" in c or "루틴" in concept:
        product_key = "routine"
        product_name = "skincare routine"

    # Product texture type for ASMR hook
    texture_key = "default"
    if any(w in c for w in ["gel", "겔", "serum", "essence"]):
        texture_key = "gel"
    elif any(w in c for w in ["cream", "크림", "moisturizer"]):
        texture_key = "cream"
    elif any(w in c for w in ["serum", "세럼", "essence", "에센스"]):
        texture_key = "serum"

    # Setting detection
    setting = "car"
    if any(w in c for w in ["car", "차", "driving", "commute"]):
        setting = "car"
    elif any(w in c for w in ["vanity", "화장대", "desk", "bathroom"]):
        setting = "vanity"

    # English content title
    title_map = {
        "pdrn": "PDRN Gel Mask — Quick Car Glow-Up",
        "mask": "Gel Mask In The Car — 10-Minute Skin Transformation",
        "routine": "My Simplified 3-Step Car Skincare Routine",
        "default": concept[:60],
    }

    return {
        "product_key": product_key,
        "product_name": product_name,
        "texture_key": texture_key,
        "setting": setting,
        "english_title": title_map.get(product_key, concept),
        "setting_description": (
            "Car interior — sun visor light, natural daylight through windshield"
            if setting == "car"
            else "Vanity table — ring light, minimal product spread"
        ),
        "setting_context": "car sun visor light" if setting == "car" else "ring light",
    }


# ─────────────────────────────────────────────
# Script Generator
# ─────────────────────────────────────────────

def _generate_30s_script(parsed: dict, patterns: dict) -> list[dict]:
    """Generate a 30-second script with 5 cuts."""
    p = parsed
    prod = p["product_name"]
    setting_ctx = p["setting_context"]
    setting_desc = p["setting_description"]

    hook_a = HOOKS_BY_TOPIC.get(p["product_key"], HOOKS_BY_TOPIC["default"])[0]
    hook_b = ASMR_HOOKS.get(p["texture_key"], ASMR_HOOKS["default"])

    return [
        {
            "number": 1,
            "label": "HOOK",
            "timecode": "0:00–0:03",
            "visual": f"Extreme close-up of {prod} being gently pressed from its tube — translucent gel catching the {setting_ctx}. Camera is macro-close, every texture detail visible.",
            "audio": hook_a,
            "edit": f"Hold on texture for 0.5s of ASMR silence → hard cut to face on the first beat drop. {hook_b}",
        },
        {
            "number": 2,
            "label": "RELATE",
            "timecode": "0:03–0:09",
            "visual": f"Pull back to show creator in the {p['setting']} — casual, relatable. Maybe glancing at the product. {setting_desc}.",
            "audio": '"I\'ve been puffy and dull all week. This is my 10-minute version of a spa day."',
            "edit": "Jump cut on 'spa day' to product shot. Beat sync on the cut.",
        },
        {
            "number": 3,
            "label": "DEMO",
            "timecode": "0:09–0:21",
            "visual": f"Application sequence: product on fingertips → pressed onto forehead → patted onto cheeks → under-eye area. Skin immediately dewy. Close-ups catching the {setting_ctx}.",
            "audio": '"PDRN — Polydeoxyribonucleotide — it\'s literally DNA repair technology that was originally developed for wound healing. K-beauty discovered it for skin regeneration and honestly? It shows."',
            "edit": "Beat-sync cuts on each application stroke. Use 0.5x slow-mo on the moment the gel sinks into skin. Text overlay: 'PDRN = DNA REPAIR TECH' in cream font on beat.",
        },
        {
            "number": 4,
            "label": "REVEAL",
            "timecode": "0:21–0:26",
            "visual": "Same angle, same lighting — skin visibly more glowy, pores look refined, slight natural flush. Creator touches cheek with fingertip, smiles slightly.",
            "audio": '"I arrived at my destination. My skin did NOT."',
            "edit": "Smash cut reveal — freeze frame on glowing skin for 1 second → product held up to camera.",
        },
        {
            "number": 5,
            "label": "CTA",
            "timecode": "0:26–0:30",
            "visual": f"Product shaken gently toward camera. Clean background ({setting_desc}).",
            "audio": '"Link in bio. Thank me later."',
            "edit": "Text overlay: 'PDRN GEL MASK → BIO LINK ↑' fades in on final beat. Hold for 2 frames then end.",
        },
    ]


def _generate_60s_script(parsed: dict, patterns: dict) -> list[dict]:
    """Generate a 60-second script with 6 cuts."""
    p = parsed
    prod = p["product_name"]
    setting_ctx = p["setting_context"]
    setting_desc = p["setting_description"]

    hook_a = HOOKS_BY_TOPIC.get(p["product_key"], HOOKS_BY_TOPIC["default"])[0]
    hook_b = ASMR_HOOKS.get(p["texture_key"], ASMR_HOOKS["default"])

    return [
        {
            "number": 1,
            "label": "HOOK",
            "timecode": "0:00–0:03",
            "visual": f"Extreme macro close-up of {prod} texture — translucent gel catching the {setting_ctx}.",
            "audio": hook_a,
            "edit": f"0.5s ASMR hold → hard cut to face on beat. {hook_b}",
        },
        {
            "number": 2,
            "label": "CONTEXT",
            "timecode": "0:03–0:10",
            "visual": f"Wide shot in the {p['setting']} — creator in real life, product in hand. {setting_desc}.",
            "audio": '"Okay so I\'m running late, I haven\'t slept enough, and I need my skin to cooperate. This is where PDRN comes in."',
            "edit": "Jump cuts between product and face. Beat sync.",
        },
        {
            "number": 3,
            "label": "EDUCATION",
            "timecode": "0:10–0:25",
            "visual": "Close-ups of product label and texture. Text overlays appear with key facts.",
            "audio": '"PDRN stands for Polydeoxyribonucleotide — it\'s a fragment of DNA that signals your skin cells to repair and regenerate. Originally used in regenerative medicine. K-beauty caught on, and now it\'s in this gel."',
            "edit": "Hold longer on educational moments — 2-3 second beats. Text: 'PDRN = CELLULAR REPAIR' then 'Originally: wound healing medicine' then 'Now: your glow routine'.",
        },
        {
            "number": 4,
            "label": "DEMO",
            "timecode": "0:25–0:45",
            "visual": "Full application sequence — methodical, satisfying. Each area of the face shown in close-up. Gel absorbs quickly, no white cast.",
            "audio": '"Watch how fast this absorbs — no white cast, no tackiness, just that glass-skin finish. I\'m applying it over my toner, before my moisturizer. The layers matter."',
            "edit": "Beat sync on every application stroke. 0.5x slow-mo on 'glass-skin finish' line. Multiple angles.",
        },
        {
            "number": 5,
            "label": "REVEAL",
            "timecode": "0:45–0:55",
            "visual": "Before/after side by side — or just the 'after' face, glowing, natural. Creator checks reflection.",
            "audio": '"This is 20 minutes later. I walked into my meeting looking like I slept 10 hours. I did not."',
            "edit": "Smash cut to reveal. Optional: split screen. Freeze on the 'after' for 2 seconds.",
        },
        {
            "number": 6,
            "label": "CTA",
            "timecode": "0:55–1:00",
            "visual": "Product held toward camera, creator pointing upward (toward bio link).",
            "audio": '"It\'s in my bio. You deserve this."',
            "edit": "Text: 'PDRN GEL → BIO LINK ↑'. Final beat, fade to black.",
        },
    ]


# ─────────────────────────────────────────────
# Shooting Notes Generator
# ─────────────────────────────────────────────

def _shooting_notes(parsed: dict, duration: int) -> dict:
    setting = parsed["setting"]

    props = [
        f"{parsed['product_name'].title()} (hero product — clean, no smudges)",
        "Microfiber cloth or clean hands for application",
        "Optional: 1–2 supporting skincare products for B-roll spread",
    ]

    if setting == "car":
        lighting = "Natural light through windshield (golden hour preferred) or park in a spot with soft indirect light. Sun visor down = beautiful diffused fill light."
        location = "Parked car — driver's seat. Clean dashboard, no clutter visible."
        props.append("Car mirror for reflection shots (optional)")
    else:
        lighting = "Ring light at 45° angle, warm white temperature. Avoid overhead fluorescent."
        location = "Vanity table — minimal product spread, clean background."
        props.append("Ring light or softbox")

    capcut_notes = [
        "Import beat track FIRST — mark every beat drop with a timeline marker",
        "Align each CUT to a marker — watch the preview in 0.5x to verify",
        f"Slow-mo (0.5x) on: texture close-up, gel-on-skin moment{'s' if duration >= 60 else ''}",
        "Text overlays: Playfair Display or similar serif font, cream/white color",
        "Export: 1080×1920 (9:16), 30fps, highest quality for TikTok/Reels",
        "Auto-captions: enabled, review for accuracy on product/ingredient names",
    ]

    return {
        "location": location,
        "lighting": lighting,
        "props": props,
        "key_shots": [
            "Hero texture shot (macro, 3–5 seconds of raw footage)",
            "Face reaction — pre-application (tired, unfiltered)",
            "Application sequence (close-up, each area separately)",
            "Gel-meets-skin moment (absorption, macro)",
            "After glow — same angle as opening face shot",
            "Product held toward camera (clean background)",
        ],
        "capcut_notes": capcut_notes,
    }


# ─────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────

def generate_content_plan(concept: str, videos: list[dict]) -> dict:
    """
    Generate a complete content brief from a concept + benchmark videos.

    Args:
        concept:  Creator's idea string (Korean or English)
        videos:   Output from youtube_analyzer.search_beauty_shorts()

    Returns:
        Structured dict with all fields needed by the dashboard template.
    """
    parsed = _parse_concept(concept)
    patterns = extract_patterns(videos)

    # Choose duration: prefer 30s, bump to 60s if benchmarks suggest it
    avg_dur = patterns.get("avg_duration", 30)
    duration = 60 if avg_dur >= 50 else 30

    # Select hook options
    hooks = HOOKS_BY_TOPIC.get(parsed["product_key"], HOOKS_BY_TOPIC["default"])
    hook_a = hooks[0]
    hook_a_alt = hooks[1] if len(hooks) > 1 else hooks[0]
    hook_b = ASMR_HOOKS.get(parsed["texture_key"], ASMR_HOOKS["default"])

    # Generate script cuts
    if duration == 60:
        cuts = _generate_60s_script(parsed, patterns)
    else:
        cuts = _generate_30s_script(parsed, patterns)

    shooting = _shooting_notes(parsed, duration)

    # Benchmark analysis summary
    benchmark_summary = {
        "videos_analyzed": len(videos),
        "avg_duration_observed": f"{patterns['avg_duration']}s",
        "dominant_hook_style": patterns["dominant_hook"],
        "winning_elements": patterns["winning_elements"],
        "top_observed_hooks": patterns["top_hook_lines"],
        "recommended_settings": patterns["common_settings"],
    }

    # BGM recommendation
    bgm = BGM_RECOMMENDATIONS.get(parsed["product_key"], BGM_RECOMMENDATIONS["default"])

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "concept": concept,
        "english_title": parsed["english_title"],
        "benchmark_analysis": benchmark_summary,
        "strategy": {
            "hook_type": "A+B",
            "platform": "TikTok / Instagram Reels / YouTube Shorts",
            "duration": f"{duration}s",
            "setting": parsed["setting_description"],
            "content_pillar": "Product Demo + Ingredient Education",
        },
        "hooks": {
            "hook_a": hook_a,
            "hook_a_alt": hook_a_alt,
            "hook_b": hook_b,
        },
        "cuts": cuts,
        "shooting_notes": shooting,
        "bgm": bgm,
        "checklist": [
            "Hook lands within the first 3 seconds",
            f"'{parsed['product_name'].upper()}' name mentioned at least twice",
            "English VO is clear, warm, and enthusiastic",
            "Every cut is synced to a beat marker in CapCut",
            "0.5x slow-mo applied to texture/application close-up",
            "BGM imported into CapCut before cutting — beat markers set",
            "Auto-captions reviewed — ingredient names correct",
            "Bio link mentioned in CTA",
            "Caption includes: product name + key ingredient + 3–5 hashtags",
            "Thumbnail captures the most scroll-stopping frame (usually hook close-up)",
            "Posted during peak hours: 6–9 PM local time",
        ],
    }
