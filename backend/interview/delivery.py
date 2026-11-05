"""
Pure functions and analytics for delivery tracking (pace, fillers, pauses, thinking time).
Prompt X1: Deterministic delivery metrics per answer and report section.
IMPORTANT: Delivery analytics are strictly informational and NEVER modify any score or headline.
"""

import re
from typing import List, Tuple, Dict, Any, Optional

# Conservative filler lexicon per Prompt X1 specification:
# uh, um, umm, er, erm, hmm, "you know", "I mean", basically, actually, literally
# NOTE: "like" and "so" are explicitly NOT counted as fillers!
CONSERVATIVE_SINGLE_WORD_FILLERS = {
    "uh", "um", "umm", "er", "erm", "hmm", "basically", "actually", "literally"
}

CONSERVATIVE_PHRASE_FILLERS = [
    "you know", "i mean"
]

DELIVERY_CAVEAT = "Speech recognition may drop some filler words, so filler counts can be under-reported."


def words_per_minute(words: int, speech_seconds: float) -> float:
    """Calculates words per minute guarded against zero or negative speech_seconds."""
    if speech_seconds <= 0.0 or words <= 0:
        return 0.0
    return round((float(words) / float(speech_seconds)) * 60.0, 1)


def count_fillers(text: str) -> int:
    """
    Counts conservative fillers in raw transcript text.
    Handles multi-word phrases first, then tokenizes remaining words.
    """
    if not text or not text.strip():
        return 0

    lower_text = text.lower()
    total_count = 0

    # 1. Multi-word phrase matches
    for phrase in CONSERVATIVE_PHRASE_FILLERS:
        pattern = r'\b' + re.escape(phrase) + r'\b'
        matches = re.findall(pattern, lower_text)
        total_count += len(matches)
        # Remove matched phrases to avoid double counting
        lower_text = re.sub(pattern, ' ', lower_text)

    # 2. Single-word filler tokens
    tokens = re.findall(r'\b[a-zA-Z\']+\b', lower_text)
    for token in tokens:
        clean_token = token.strip("'")
        if clean_token in CONSERVATIVE_SINGLE_WORD_FILLERS:
            total_count += 1

    return total_count


def filler_rate_per_100_words(text: str, word_count: Optional[int] = None) -> float:
    """Calculates fillers per 100 words (percentage) of raw transcript."""
    if not text or not text.strip():
        return 0.0

    if word_count is None:
        word_count = len(text.strip().split())

    if word_count <= 0:
        return 0.0

    fillers = count_fillers(text)
    return round((float(fillers) / float(word_count)) * 100.0, 1)


def get_pace_label(wpm: float) -> str:
    """
    Pace label:
    Slow < 110 wpm
    Good 110-160 wpm
    Fast > 160 wpm
    """
    if wpm <= 0.0:
        return "n/a"
    if wpm < 110.0:
        return "Slow"
    if wpm <= 160.0:
        return "Good"
    return "Fast"


def get_duration_label(duration_s: float, is_cross: bool = False) -> str:
    """
    Duration label:
    Main answers: Short < 30 s, Good 30-120 s, Long > 120 s
    Cross answers: Short < 10 s, Good 10-60 s, Long > 60 s
    """
    if duration_s <= 0.0:
        return "n/a"

    if is_cross:
        if duration_s < 10.0:
            return "Short"
        if duration_s <= 60.0:
            return "Good"
        return "Long"
    else:
        if duration_s < 30.0:
            return "Short"
        if duration_s <= 120.0:
            return "Good"
        return "Long"


def get_pause_label(longest_pause_s: float) -> str:
    """Longest pause label (> 4 s => 'long pause', otherwise 'Normal')."""
    if longest_pause_s is None or longest_pause_s < 0.0:
        return "n/a"
    if longest_pause_s > 4.0:
        return "long pause"
    return "Normal"


def calculate_speech_seconds(segments: List[Tuple[float, float]]) -> float:
    """Sums the duration of voiced segments."""
    if not segments:
        return 0.0
    total = sum(max(0.0, end - start) for start, end in segments)
    return round(total, 3)


def calculate_total_seconds(segments: List[Tuple[float, float]]) -> float:
    """Calculates span from first voiced frame to end of last voiced segment."""
    if not segments:
        return 0.0
    first_start = segments[0][0]
    last_end = segments[-1][1]
    return round(max(0.0, last_end - first_start), 3)


def calculate_longest_pause(segments: List[Tuple[float, float]]) -> float:
    """
    Calculates the largest gap between voiced segments inside the answer,
    ignoring the initial thinking pause and the final end-of-speech wait.
    """
    if not segments or len(segments) < 2:
        return 0.0

    max_gap = 0.0
    for i in range(1, len(segments)):
        gap = segments[i][0] - segments[i - 1][1]
        if gap > max_gap:
            max_gap = gap

    return round(max(0.0, max_gap), 3)


def analyze_delivery_metrics(
    segments: Optional[List[Tuple[float, float]]] = None,
    raw_text: str = "",
    thinking_time_s: float = 0.0,
    is_cross: bool = False,
    override_speech_s: Optional[float] = None,
    override_total_s: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Synthesizes delivery metrics for a single answer turn.
    Guarantees non-crashing execution on any boundary or empty input.
    """
    segments = segments or []
    words = len(raw_text.strip().split()) if raw_text and raw_text.strip() else 0

    if override_speech_s is not None and override_speech_s > 0.0:
        speech_s = round(float(override_speech_s), 3)
    else:
        speech_s = calculate_speech_seconds(segments)

    if override_total_s is not None and override_total_s > 0.0:
        total_s = round(float(override_total_s), 3)
    else:
        total_s = calculate_total_seconds(segments)
        if total_s < speech_s:
            total_s = speech_s

    # Longest pause strictly inside the answer segments
    longest_pause = calculate_longest_pause(segments)

    # WPM calculation
    wpm = words_per_minute(words, speech_s)

    # Filler rate
    fillers = count_fillers(raw_text)
    filler_rate = filler_rate_per_100_words(raw_text, words)

    # Labels
    pace_lbl = get_pace_label(wpm) if speech_s > 0.0 else "n/a"
    dur_lbl = get_duration_label(total_s, is_cross=is_cross) if total_s > 0.0 else "n/a"
    pause_lbl = get_pause_label(longest_pause) if speech_s > 0.0 else "n/a"

    return {
        "speech_seconds": speech_s,
        "total_seconds": total_s,
        "word_count": words,
        "thinking_time_s": round(max(0.0, float(thinking_time_s)), 2),
        "longest_pause_s": longest_pause,
        "words_per_minute": wpm,
        "filler_rate": filler_rate,
        "filler_count": fillers,
        "pace_label": pace_lbl,
        "duration_label": dur_lbl,
        "pause_label": pause_lbl,
        "segments": segments,
        "is_cross": is_cross,
    }


def generate_delivery_coaching(delivery_summary: List[Dict[str, Any]]) -> List[str]:
    """
    Produces at most 3 deterministic coaching lines based on delivery metrics.
    """
    if not delivery_summary:
        return []

    lines = []
    # Collect valid answered entries
    valid_entries = [
        d for d in delivery_summary
        if isinstance(d, dict) and d.get("speech_seconds") is not None and (d.get("speech_seconds") or 0.0) > 0.0
    ]

    if not valid_entries:
        return []

    # 1. Fast pace check
    fast_turns = [d for d in valid_entries if d.get("pace_label") == "Fast"]
    if fast_turns:
        fastest = max(fast_turns, key=lambda x: x.get("words_per_minute") or 0.0)
        q_num = fastest.get("question_number") or fastest.get("question_label") or "an answer"
        wpm_val = fastest.get("words_per_minute", 0.0)
        lines.append(f"Your pace was fast in Q{q_num} ({wpm_val:.0f} wpm). Aim for 110–160 wpm to ensure clarity.")
    else:
        # Slow pace check
        slow_turns = [d for d in valid_entries if d.get("pace_label") == "Slow"]
        if slow_turns:
            slowest = min(slow_turns, key=lambda x: x.get("words_per_minute") or 999.0)
            q_num = slowest.get("question_number") or slowest.get("question_label") or "an answer"
            wpm_val = slowest.get("words_per_minute", 0.0)
            lines.append(f"Your pace was slow in Q{q_num} ({wpm_val:.0f} wpm). Aim for 110–160 wpm to maintain conversational momentum.")

    # 2. Long pause check (> 4s inside speech)
    pause_turns = [d for d in valid_entries if (d.get("longest_pause_s") or 0.0) > 4.0]
    if pause_turns and len(lines) < 3:
        biggest_pause = max(pause_turns, key=lambda x: x.get("longest_pause_s") or 0.0)
        q_num = biggest_pause.get("question_number") or biggest_pause.get("question_label") or "an answer"
        lp_val = biggest_pause.get("longest_pause_s", 0.0)
        lines.append(f"You had a long pause in Q{q_num} ({lp_val:.1f}s). Use smooth filler-free transitions to structure your thoughts.")

    # 3. Filler rate check (> 5% rate)
    filler_turns = [d for d in valid_entries if (d.get("filler_rate") or 0.0) > 5.0]
    if filler_turns and len(lines) < 3:
        highest_filler = max(filler_turns, key=lambda x: x.get("filler_rate") or 0.0)
        q_num = highest_filler.get("question_number") or highest_filler.get("question_label") or "an answer"
        fr_val = highest_filler.get("filler_rate", 0.0)
        lines.append(f"Your filler rate was elevated in Q{q_num} ({fr_val:.1f}%). Practice comfortable silence instead of verbal placeholders.")

    # 4. Duration check (Short main answers)
    if len(lines) < 3:
        short_main = [
            d for d in valid_entries
            if not d.get("is_cross") and d.get("duration_label") == "Short"
        ]
        if short_main:
            shortest = min(short_main, key=lambda x: x.get("total_seconds") or 0.0)
            q_num = shortest.get("question_number") or shortest.get("question_label") or "an answer"
            dur_val = shortest.get("total_seconds") or shortest.get("speech_seconds") or 0.0
            lines.append(f"Your answer in Q{q_num} was concise ({dur_val:.1f}s). Aim for 30–120 seconds on main questions to provide deeper evidence.")

    # 5. Fallback positive coaching if everything was solid
    if not lines and valid_entries:
        avg_wpm = sum(d.get("words_per_minute", 0.0) for d in valid_entries) / len(valid_entries)
        lines.append(f"Consistent pacing and fluent speech delivery throughout your interview (average {avg_wpm:.0f} wpm).")

    return lines[:3]
