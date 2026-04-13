#!/usr/bin/env python3
"""
Viral Short Script Generator
Loads the formula extracted by analyze_shorts.py and generates
new short-form scripts on any topic.
"""

import json
import sys
import re
import argparse
from pathlib import Path

DATA_FILE = "shorts_analysis_data.json"

# ── Template bank ─────────────────────────────────────────────────────────────

HOOK_TEMPLATES = {
    "question": [
        "Did you know {topic} can {benefit}?",
        "Why does {topic} {surprising_fact}?",
        "What happens if you {action_with_topic}?",
    ],
    "shocking": [
        "Nobody tells you the truth about {topic}.",
        "The real reason {topic} {surprising_fact} will shock you.",
        "This changed everything I knew about {topic}.",
    ],
    "problem": [
        "Stop making this mistake with {topic}.",
        "Most people are doing {topic} completely wrong.",
        "You're wasting time on {topic} because of this.",
    ],
    "bold_claim": [
        "This is the only thing you need to know about {topic}.",
        "{topic} changed my life — here's the truth.",
        "The secret about {topic} that experts don't share.",
    ],
    "number_based": [
        "3 things nobody tells you about {topic}.",
        "5 hacks that make {topic} 10x easier.",
        "The 1 mistake everyone makes with {topic}.",
    ],
    "statement": [
        "Here's what I wish I knew about {topic} sooner.",
        "{topic} is not what you think it is.",
        "I tested {topic} for 30 days — here's what happened.",
    ],
}

CTA_BANK = [
    "Follow for more tips like this.",
    "Save this so you don't forget.",
    "Comment below if this helped you.",
    "Share this with someone who needs to hear it.",
    "Like if you learned something new.",
]

BRIDGE_PHRASES = [
    "Here's the thing — ",
    "But wait — ",
    "And the crazy part is — ",
    "Most people don't realize — ",
    "The truth is — ",
]

CLOSE_PHRASES = [
    "Once you know this, you can't unsee it.",
    "Try this today and see the difference.",
    "This one change makes everything easier.",
    "That's the secret nobody talks about.",
    "Now you know what most people don't.",
]


# ── Generator ─────────────────────────────────────────────────────────────────

def load_formula() -> dict:
    if not Path(DATA_FILE).exists():
        print(f"[warn] {DATA_FILE} not found — using default formula.")
        return {
            "best_hook_type":      "question",
            "optimal_word_count":  80,
            "optimal_you_density": 5.0,
            "top_triggers":        [["curiosity", 10], ["fomo", 8], ["social_proof", 6]],
            "cta_usage_rate":      70,
            "top_power_words":     ["secret", "hack", "truth", "proven", "stop"],
        }
    with open(DATA_FILE) as f:
        data = json.load(f)
    return data.get("formula", {})


def pick(lst: list, index: int = 0):
    return lst[index % len(lst)]


def build_body(topic: str, formula: dict, benefit: str, tone: str) -> list[str]:
    """Build the middle section of the script."""
    trigger_order = [t[0] for t in formula.get("top_triggers", [])]
    power_words = formula.get("top_power_words", ["secret", "proven"])

    lines = []

    # Curiosity bridge
    if "curiosity" in trigger_order[:2]:
        pw = power_words[0] if power_words else "secret"
        lines.append(f"The {pw} is that {topic} works completely differently than you've been told.")

    # Social proof
    if "social_proof" in trigger_order[:3]:
        lines.append(f"Thousands of people have already used this to {benefit}.")

    # Core value / meat of the script
    lines.append(f"{pick(BRIDGE_PHRASES)}{topic} has one key principle most people miss.")
    lines.append(f"When you understand it, you can finally {benefit} — without the usual struggle.")

    # FOMO / urgency
    if "fomo" in trigger_order[:3] or "urgency" in trigger_order[:3]:
        lines.append(f"And right now is the best time to start, because everyone else is still stuck.")

    return lines


def generate_script(topic: str, benefit: str, formula: dict, tone: str = "friendly") -> str:
    hook_type  = formula.get("best_hook_type", "question")
    word_target = int(formula.get("optimal_word_count") or 80)
    add_cta     = (formula.get("cta_usage_rate") or 70) >= 50

    # 1. Hook
    hook_tmpl = pick(HOOK_TEMPLATES.get(hook_type, HOOK_TEMPLATES["statement"]))
    hook = hook_tmpl.format(
        topic=topic,
        benefit=benefit,
        surprising_fact="works better than you think",
        action_with_topic=f"use {topic} every day",
    )

    # 2. Body
    body_lines = build_body(topic, formula, benefit, tone)

    # 3. Close
    close = pick(CLOSE_PHRASES)

    # 4. CTA
    cta = pick(CTA_BANK) if add_cta else ""

    # Assemble
    parts = [hook] + body_lines + [close]
    if cta:
        parts.append(cta)

    script = " ".join(parts)

    # Word-count tuning — trim if way over target
    words = script.split()
    if len(words) > word_target * 1.3:
        words = words[:word_target]
        script = " ".join(words) + "…"

    return script


def annotated_script(topic: str, benefit: str, formula: dict) -> str:
    hook_type  = formula.get("best_hook_type", "question")
    word_target = int(formula.get("optimal_word_count") or 80)
    add_cta     = (formula.get("cta_usage_rate") or 70) >= 50
    top_trigger = (formula.get("top_triggers") or [["curiosity"]])[0][0]

    hook_tmpl = pick(HOOK_TEMPLATES.get(hook_type, HOOK_TEMPLATES["statement"]))
    hook = hook_tmpl.format(
        topic=topic,
        benefit=benefit,
        surprising_fact="works better than you think",
        action_with_topic=f"use {topic} every day",
    )

    body_lines = build_body(topic, formula, benefit, tone="friendly")
    close      = pick(CLOSE_PHRASES)
    cta        = pick(CTA_BANK) if add_cta else ""

    out = [
        "=" * 60,
        f"  VIRAL SHORT SCRIPT — Topic: {topic}",
        "=" * 60,
        "",
        f"[HOOK — {hook_type.upper()} type]",
        hook,
        "",
        f"[BODY — leading trigger: {top_trigger.upper()}]",
    ]
    for line in body_lines:
        out.append(line)
    out += [
        "",
        "[CLOSE]",
        close,
    ]
    if cta:
        out += ["", "[CTA]", cta]

    out += [
        "",
        "-" * 60,
        f"Target word count: ~{word_target} words",
        f"Estimated script words: {len(' '.join([hook]+body_lines+[close]+([] if not cta else [cta])).split())}",
        "=" * 60,
    ]
    return "\n".join(out)


# ── CLI ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate viral Shorts scripts from extracted formula.")
    parser.add_argument("topic",   help="Main topic of the Short (e.g. 'cold showers')")
    parser.add_argument("benefit", nargs="?", default="see real results",
                        help="The benefit or outcome (e.g. 'lose weight faster')")
    parser.add_argument("--count", type=int, default=1, help="Number of script variations to generate")
    parser.add_argument("--plain", action="store_true", help="Output plain script without annotations")
    args = parser.parse_args()

    formula = load_formula()

    if args.plain:
        for i in range(args.count):
            if args.count > 1:
                print(f"\n--- Variation {i+1} ---\n")
            # Rotate templates by offset
            for lst in HOOK_TEMPLATES.values():
                lst[:] = lst[1:] + [lst[0]]
            print(generate_script(args.topic, args.benefit, formula))
    else:
        for i in range(args.count):
            if args.count > 1:
                print(f"\n\n{'#'*60}\n  VARIATION {i+1}\n{'#'*60}")
            for lst in HOOK_TEMPLATES.values():
                lst[:] = lst[1:] + [lst[0]]
            print(annotated_script(args.topic, args.benefit, formula))


if __name__ == "__main__":
    main()
