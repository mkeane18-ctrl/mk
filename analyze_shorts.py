#!/usr/bin/env python3
"""
YouTube Shorts Viral Formula Analyzer
Fetches Shorts from a channel, extracts transcripts, and identifies viral patterns.
"""

import json
import re
import sys
import subprocess
from collections import Counter, defaultdict
from datetime import datetime

# ── dependencies ──────────────────────────────────────────────────────────────
try:
    from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
except ImportError:
    sys.exit("Run: pip install yt-dlp youtube-transcript-api --break-system-packages")

# ── constants ─────────────────────────────────────────────────────────────────
POWER_WORDS = [
    "secret", "hack", "trick", "proven", "instantly", "shocking", "surprising",
    "never", "always", "every", "most", "best", "worst", "only", "free",
    "easy", "simple", "fast", "quick", "powerful", "ultimate", "real", "truth",
    "hidden", "mistake", "wrong", "dangerous", "warning", "avoid", "stop",
    "start", "finally", "actually", "literally", "insane", "crazy", "massive",
    "huge", "incredible", "amazing", "unbelievable", "viral", "guaranteed",
]

CTA_PHRASES = [
    "follow", "subscribe", "like", "comment", "share", "save", "bookmark",
    "click", "watch", "check out", "link in bio", "swipe up", "tap", "hit the",
    "don't miss", "turn on", "notification", "part 2", "next video",
]

PSYCH_TRIGGERS = {
    "fomo":         ["before it's too late", "limited", "running out", "last chance",
                     "don't miss", "everyone", "going viral", "trending", "now"],
    "social_proof": ["everyone", "millions", "thousands", "people are", "most people",
                     "studies show", "research", "experts", "scientists", "doctors"],
    "curiosity":    ["you won't believe", "wait for it", "but here's the thing",
                     "plot twist", "the reason why", "that's why", "here's why",
                     "most people don't know", "secret", "hidden", "unknown"],
    "urgency":      ["right now", "today", "immediately", "asap", "hurry",
                     "don't wait", "stop wasting", "you need to"],
    "authority":    ["i've been", "years of", "expert", "professional", "certified",
                     "tested", "proven", "i learned", "i discovered", "after studying"],
}

HOOK_PATTERNS = {
    "question":        r"^(what|why|how|when|where|who|can|do|did|are|is|have|would|could|should)\b.+\?",
    "shocking":        r"\b(you won't believe|shocking|unbelievable|crazy|insane|nobody tells you|they don't want you)\b",
    "problem":         r"\b(stop|don't|avoid|never|mistake|wrong|problem|issue|fix|struggling|failing|losing)\b",
    "bold_claim":      r"\b(this changed|this is why|the real reason|the truth about|the secret|game changer|life changing)\b",
    "number_based":    r"^\s*\d+\s+(things|ways|reasons|tips|hacks|secrets|steps|mistakes|facts)",
}


# ── helpers ───────────────────────────────────────────────────────────────────

def run_ytdlp(args: list[str]) -> dict | list | None:
    """Run yt-dlp with --dump-json and return parsed output."""
    cmd = ["yt-dlp", "--dump-json", "--no-warnings", "--quiet"] + args
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        lines = [l.strip() for l in result.stdout.splitlines() if l.strip()]
        if not lines:
            return None
        if len(lines) == 1:
            return json.loads(lines[0])
        return [json.loads(l) for l in lines]
    except Exception as e:
        print(f"  [yt-dlp error] {e}", file=sys.stderr)
        return None


def fetch_shorts(channel_url: str, max_videos: int = 50) -> list[dict]:
    """Fetch up to max_videos Shorts from the channel."""
    print(f"\n[1/4] Fetching Shorts from: {channel_url}")

    # Try /shorts playlist first, then fall back to full channel with filter
    shorts_url = channel_url.rstrip("/") + "/shorts"
    cmd_args = [
        "--playlist-end", str(max_videos),
        "--match-filter", "duration<=180",
        "--extractor-args", "youtube:skip=dash,hls",
        shorts_url,
    ]
    data = run_ytdlp(cmd_args)

    if not data:
        print("  /shorts playlist empty – retrying with channel root …")
        cmd_args[-1] = channel_url
        data = run_ytdlp(cmd_args)

    if not data:
        sys.exit("  Could not fetch any videos. Check the channel URL and try again.")

    videos = data if isinstance(data, list) else [data]
    result = []
    for v in videos:
        duration = v.get("duration") or 0
        if duration > 180:          # skip anything > 3 min
            continue
        result.append({
            "id":       v.get("id", ""),
            "title":    v.get("title", ""),
            "views":    v.get("view_count") or 0,
            "duration": duration,
            "url":      v.get("webpage_url", ""),
            "upload_date": v.get("upload_date", ""),
        })

    result.sort(key=lambda x: x["views"], reverse=True)
    print(f"  Found {len(result)} Shorts (sorted by views).")
    return result


def get_transcript(video_id: str) -> str | None:
    """Return plain-text transcript or None."""
    try:
        entries = YouTubeTranscriptApi.get_transcript(video_id)
        return " ".join(e["text"] for e in entries).lower()
    except (TranscriptsDisabled, NoTranscriptFound):
        return None
    except Exception:
        return None


def detect_hook_type(text: str) -> str:
    first_sentence = text.split(".")[0][:200].lower()
    for hook_type, pattern in HOOK_PATTERNS.items():
        if re.search(pattern, first_sentence, re.IGNORECASE):
            return hook_type
    return "statement"


def analyze_transcript(text: str) -> dict:
    words = text.split()
    sentences = re.split(r"[.!?]+", text)
    sentences = [s.strip() for s in sentences if s.strip()]

    # Power words
    found_power = [w for w in POWER_WORDS if re.search(rf"\b{re.escape(w)}\b", text)]

    # CTAs
    found_ctas = [p for p in CTA_PHRASES if p in text]

    # "you" usage (direct address)
    you_count = len(re.findall(r"\byou\b", text))

    # Psychological triggers
    triggers = {}
    for trigger, phrases in PSYCH_TRIGGERS.items():
        hits = sum(1 for p in phrases if p in text)
        triggers[trigger] = hits

    # Hook type from first 200 chars
    hook = detect_hook_type(text[:200])

    avg_sentence_len = (len(words) / len(sentences)) if sentences else 0

    return {
        "word_count":        len(words),
        "sentence_count":    len(sentences),
        "avg_sentence_len":  round(avg_sentence_len, 1),
        "you_count":         you_count,
        "you_density":       round(you_count / max(len(words), 1) * 100, 1),
        "power_words":       found_power,
        "power_word_count":  len(found_power),
        "ctas":              found_ctas,
        "cta_count":         len(found_ctas),
        "has_cta":           len(found_ctas) > 0,
        "hook_type":         hook,
        "triggers":          triggers,
        "text_preview":      text[:300],
    }


def identify_viral_formula(analyzed: list[dict]) -> dict:
    """Compare top-25% vs bottom-75% to extract the viral formula."""
    if not analyzed:
        return {}

    cutoff = max(1, len(analyzed) // 4)
    top = analyzed[:cutoff]
    rest = analyzed[cutoff:]

    def avg(lst, key):
        vals = [x[key] for x in lst if x.get(key) is not None]
        return round(sum(vals) / len(vals), 1) if vals else 0

    # Hook type distribution in top quartile
    hook_counter = Counter(v["analysis"]["hook_type"] for v in top)
    best_hook = hook_counter.most_common(1)[0][0] if hook_counter else "unknown"

    # Trigger totals
    trigger_totals = defaultdict(int)
    for v in top:
        for t, count in v["analysis"]["triggers"].items():
            trigger_totals[t] += count
    top_triggers = sorted(trigger_totals.items(), key=lambda x: x[1], reverse=True)

    # CTA usage rate
    cta_rate = round(sum(1 for v in top if v["analysis"]["has_cta"]) / len(top) * 100)

    # Power words across top videos
    pw_counter = Counter()
    for v in top:
        pw_counter.update(v["analysis"]["power_words"])
    top_power_words = [w for w, _ in pw_counter.most_common(10)]

    return {
        "top_quartile_size":      cutoff,
        "total_analyzed":         len(analyzed),
        "best_hook_type":         best_hook,
        "hook_distribution":      dict(hook_counter),
        "optimal_word_count":     avg(top, "word_count_val"),
        "avg_word_count_rest":    avg(rest, "word_count_val"),
        "optimal_you_density":    avg(top, "you_density_val"),
        "top_triggers":           top_triggers,
        "cta_usage_rate":         cta_rate,
        "top_power_words":        top_power_words,
    }


def fmt_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)


def generate_report(channel_url: str, videos: list[dict], analyzed: list[dict], formula: dict) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = []

    # ── Header ────────────────────────────────────────────────────────────────
    lines += [
        "# YouTube Shorts Viral Formula Report",
        f"> Generated: {now}  |  Channel: {channel_url}",
        "",
        "---",
        "",
        "## Channel Statistics",
        "",
        f"- **Total Shorts fetched:** {len(videos)}",
        f"- **Transcripts analyzed:** {len(analyzed)}",
        f"- **Top video views:** {fmt_num(videos[0]['views']) if videos else 'N/A'}",
        f"- **Median views:** {fmt_num(sorted([v['views'] for v in videos])[len(videos)//2]) if videos else 'N/A'}",
        "",
    ]

    # ── Viral Formula ─────────────────────────────────────────────────────────
    lines += [
        "## The Viral Formula",
        "",
        "### Hook Strategy",
        f"- **Best performing hook type:** `{formula.get('best_hook_type', 'N/A')}`",
        f"- **Hook distribution (top 25%):** {formula.get('hook_distribution', {})}",
        "",
        "### Script Structure",
        f"- **Optimal word count:** ~{formula.get('optimal_word_count', 'N/A')} words",
        f"  *(average for bottom 75%: ~{formula.get('avg_word_count_rest', 'N/A')} words)*",
        f"- **Optimal 'you' density:** {formula.get('optimal_you_density', 'N/A')}% of words",
        "",
        "### Psychological Triggers (ranked by frequency in top 25%)",
        "",
    ]
    for trigger, count in formula.get("top_triggers", []):
        lines.append(f"  {count}. **{trigger.upper()}** — score: {count}")
    lines.append("")

    lines += [
        "### CTA Usage",
        f"- **{formula.get('cta_usage_rate', 'N/A')}%** of top-performing videos include a call-to-action",
        "",
        "### Top Power Words",
        "",
        "  " + ", ".join(f"`{w}`" for w in formula.get("top_power_words", [])),
        "",
        "---",
        "",
    ]

    # ── Top 5 Video Breakdowns ────────────────────────────────────────────────
    lines += ["## Top 5 Video Breakdowns", ""]
    for i, v in enumerate(analyzed[:5], 1):
        a = v["analysis"]
        lines += [
            f"### {i}. {v['title']}",
            f"- **Views:** {fmt_num(v['views'])}  |  **Duration:** {v['duration']}s",
            f"- **Hook type:** `{a['hook_type']}`",
            f"- **Word count:** {a['word_count']}  |  Avg sentence: {a['avg_sentence_len']} words",
            f"- **'You' density:** {a['you_density']}%",
            f"- **Power words used:** {', '.join(a['power_words'][:8]) or 'none'}",
            f"- **CTAs:** {', '.join(a['ctas']) or 'none'}",
            f"- **Triggers:** {', '.join(k for k,c in a['triggers'].items() if c > 0)}",
            "",
            f"> **Script preview:** _{a['text_preview'][:200]}…_",
            "",
        ]

    # ── Script Creation Guidelines ────────────────────────────────────────────
    lines += [
        "---",
        "",
        "## Script Creation Guidelines",
        "",
        f"Based on the analysis of this channel's top-performing Shorts:",
        "",
        f"1. **Open with a `{formula.get('best_hook_type', 'question')}` hook** in the first 3 seconds.",
        f"2. **Target ~{formula.get('optimal_word_count', 80)} words** — tighter scripts outperform longer ones.",
        f"3. **Use 'you' frequently** (aim for {formula.get('optimal_you_density', 5)}% density) to create direct address.",
        f"4. **Lead with the strongest trigger:** {formula.get('top_triggers', [['curiosity']])[0][0].upper()}.",
        f"5. **{'Always include' if (formula.get('cta_usage_rate') or 0) > 60 else 'Consider including'} a CTA** ({formula.get('cta_usage_rate', 'N/A')}% of top videos do).",
        f"6. **Sprinkle power words:** {', '.join((formula.get('top_power_words') or ['secret','hack','truth'])[:5])}.",
        "",
        "---",
        "",
        "*Report generated by analyze_shorts.py*",
    ]

    return "\n".join(lines)


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_shorts.py <channel_url>")
        print("Example: python analyze_shorts.py https://www.youtube.com/@MrBeast")
        sys.exit(1)

    channel_url = sys.argv[1]

    # 1. Fetch Shorts
    videos = fetch_shorts(channel_url, max_videos=50)

    # 2. Get transcripts for top 25
    print(f"\n[2/4] Fetching transcripts for top {min(25, len(videos))} videos …")
    analyzed = []
    for i, v in enumerate(videos[:25], 1):
        transcript = get_transcript(v["id"])
        status = "OK" if transcript else "no transcript"
        print(f"  [{i:02d}/25] {v['title'][:55]:<55} {fmt_num(v['views'])} views  [{status}]")
        if transcript:
            a = analyze_transcript(transcript)
            analyzed.append({
                **v,
                "analysis":      a,
                "word_count_val": a["word_count"],
                "you_density_val": a["you_density"],
            })

    if not analyzed:
        sys.exit("No transcripts could be fetched (they may be disabled for this channel).")

    print(f"\n  Successfully analyzed {len(analyzed)} transcripts.")

    # 3. Extract viral formula
    print("\n[3/4] Extracting viral formula …")
    formula = identify_viral_formula(analyzed)

    # 4. Generate report
    print("\n[4/4] Generating report …")
    report = generate_report(channel_url, videos, analyzed, formula)

    report_path = "shorts_viral_report.md"
    with open(report_path, "w") as f:
        f.write(report)

    print(f"\n  Report saved to: {report_path}")
    print("\n" + "=" * 70)
    print(report)

    # Also save raw data for the generator script
    data_path = "shorts_analysis_data.json"
    with open(data_path, "w") as f:
        json.dump({
            "channel_url": channel_url,
            "videos": videos,
            "analyzed": analyzed,
            "formula": formula,
        }, f, indent=2)
    print(f"\n  Raw data saved to: {data_path}")


if __name__ == "__main__":
    main()
