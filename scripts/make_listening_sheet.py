#!/usr/bin/env python3
"""
scripts/make_listening_sheet.py

Generates:
1. data/tts_samples/listen_key.json: Blind mapping of Voice A, B, C... to actual voice IDs
2. data/tts_samples/blind/: Audio files renamed to blind filenames (e.g. voice_A_s1.wav)
   so that viewing source code or network tabs does not leak the voice identity.
3. data/tts_samples/listen.html: Interactive blind listening & rating evaluation sheet
   with rating controls (1-5), notes fields, localStorage auto-save, and "Export my ratings" button.
"""

import os
import sys
import json
import shutil
import random

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAMPLES_DIR = os.path.join(BASE_DIR, "data", "tts_samples")
BLIND_DIR = os.path.join(SAMPLES_DIR, "blind")
KEY_FILE = os.path.join(SAMPLES_DIR, "listen_key.json")
HTML_FILE = os.path.join(SAMPLES_DIR, "listen.html")

# The 14 candidate and baseline voices
VOICES = [
    {"id": "af_heart", "engine": "kokoro", "gender": "female", "accent": "American", "type": "candidate"},
    {"id": "af_bella", "engine": "kokoro", "gender": "female", "accent": "American", "type": "candidate"},
    {"id": "af_sarah", "engine": "kokoro", "gender": "female", "accent": "American", "type": "candidate"},
    {"id": "am_fenrir", "engine": "kokoro", "gender": "male", "accent": "American", "type": "candidate"},
    {"id": "am_michael", "engine": "kokoro", "gender": "male", "accent": "American", "type": "candidate"},
    {"id": "bm_george", "engine": "kokoro", "gender": "male", "accent": "British", "type": "candidate"},
    {"id": "hf_alpha", "engine": "kokoro", "gender": "female", "accent": "Hindi/Indian", "type": "candidate"},
    {"id": "hf_beta", "engine": "kokoro", "gender": "female", "accent": "Hindi/Indian", "type": "candidate"},
    {"id": "hm_omega", "engine": "kokoro", "gender": "male", "accent": "Hindi/Indian", "type": "candidate"},
    {"id": "hm_psi", "engine": "kokoro", "gender": "male", "accent": "Hindi/Indian", "type": "candidate"},
    {"id": "en-IN-NeerjaNeural", "engine": "edge-tts", "gender": "female", "accent": "Indian English", "type": "baseline"},
    {"id": "en-IN-PrabhatNeural", "engine": "edge-tts", "gender": "male", "accent": "Indian English", "type": "baseline"},
    {"id": "hi-IN-SwaraNeural", "engine": "edge-tts", "gender": "female", "accent": "Hindi", "type": "baseline"},
    {"id": "hi-IN-MadhurNeural", "engine": "edge-tts", "gender": "male", "accent": "Hindi", "type": "baseline"}
]

SENTENCES = [
    {
        "id": "s1_intro",
        "title": "Sentence 1: Introduction & Greetings",
        "text": "Welcome to your interview today. Let us start with a quick introduction about your background."
    },
    {
        "id": "s2_technical",
        "title": "Sentence 2: Technical Problem Solving",
        "text": "How do you handle a critical production outage when engineering and support disagree on the root cause?"
    },
    {
        "id": "s3_metrics",
        "title": "Sentence 3: Numbers, Currency (₹) & Metrics",
        "text": "In the last quarter, we improved our SLA from 85% to 98% and saved ₹15,00,000 across 3 key accounts."
    },
    {
        "id": "s4_hinglish_roman",
        "title": "Sentence 4: Hinglish in Roman Script",
        "text": "Aapne customer complaints ko kaise handle kiya jab system down tha aur team under pressure thi?"
    },
    {
        "id": "s5_hindi_devanagari",
        "title": "Sentence 5: Hindi in Devanagari Script",
        "text": "नमस्ते, आज के इंटरव्यू में आपका स्वागत है। क्या आप अपने पिछले प्रोजेक्ट के बारे में विस्तार से बता सकते हैं?"
    }
]

def make_listening_sheet():
    os.makedirs(BLIND_DIR, exist_ok=True)

    # Fixed seed for deterministic blind mapping across runs
    rng = random.Random(20261022)
    shuffled_voices = list(VOICES)
    rng.shuffle(shuffled_voices)

    blind_labels = [chr(ord('A') + i) for i in range(len(shuffled_voices))]
    key_mapping = {}

    for label_char, voice_info in zip(blind_labels, shuffled_voices):
        voice_label = f"Voice {label_char}"
        voice_id = voice_info["id"]

        key_mapping[voice_label] = {
            "voice_id": voice_id,
            "engine": voice_info["engine"],
            "gender": voice_info["gender"],
            "accent": voice_info["accent"],
            "type": voice_info["type"]
        }

        # Copy audio samples to blind directory with sanitized blind names
        ext = ".mp3" if voice_info["engine"] == "edge-tts" else ".wav"
        for s in SENTENCES:
            s_id = s["id"]
            src_name = f"{voice_id}_{s_id}.mp3" if ext == ".mp3" else f"{voice_id}_{s_id}.wav"
            src_path = os.path.join(SAMPLES_DIR, src_name)

            blind_name = f"voice_{label_char}_{s_id}{ext}"
            dst_path = os.path.join(BLIND_DIR, blind_name)

            if os.path.exists(src_path):
                shutil.copyfile(src_path, dst_path)

    # Save blind key
    with open(KEY_FILE, "w", encoding="utf-8") as f:
        json.dump(key_mapping, f, indent=2, ensure_ascii=False)
    print(f"Blind key mapping saved to: {KEY_FILE} (DO NOT share with human evaluators before rating!)")

    # Generate HTML
    html_content = generate_html(blind_labels, SENTENCES)
    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"Interactive listening sheet saved to: {HTML_FILE}")

def generate_html(blind_labels, sentences):
    voice_cards_html = ""
    for label in blind_labels:
        voice_cards_html += f"""
        <div class="voice-row" data-voice="Voice {label}">
          <div class="voice-header">
            <span class="voice-tag">Voice {label}</span>
            <div class="rating-group" data-voice="Voice {label}">
              <label><input type="radio" name="rate_Voice_{label}" value="1"> 1 (Poor)</label>
              <label><input type="radio" name="rate_Voice_{label}" value="2"> 2</label>
              <label><input type="radio" name="rate_Voice_{label}" value="3"> 3 (Average)</label>
              <label><input type="radio" name="rate_Voice_{label}" value="4"> 4</label>
              <label><input type="radio" name="rate_Voice_{label}" value="5"> 5 (Excellent)</label>
            </div>
          </div>
          <div class="audio-grid">
        """
        for s in sentences:
            s_id = s["id"]
            wav_path = f"blind/voice_{label}_{s_id}.wav"
            mp3_path = f"blind/voice_{label}_{s_id}.mp3"
            audio_src = mp3_path if os.path.exists(os.path.join(BLIND_DIR, f"voice_{label}_{s_id}.mp3")) else wav_path

            voice_cards_html += f"""
            <div class="audio-cell">
              <span class="sentence-mini-label">{s['id'].split('_')[0].upper()}</span>
              <audio controls preload="none" src="{audio_src}"></audio>
            </div>
            """
        voice_cards_html += f"""
          </div>
          <div class="notes-row">
            <input type="text" class="voice-note" id="note_Voice_{label}" placeholder="Qualitative notes for Voice {label} (clarity, naturalness, cadence, glitches)...">
          </div>
        </div>
        """

    sentences_legend = "".join(f"<li><strong>{s['id'].split('_')[0].upper()}:</strong> {s['text']}</li>" for s in sentences)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI Interviewer - Blind Voice Evaluation Sheet</title>
  <style>
    :root {{
      --bg: #0f172a;
      --card-bg: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --primary: #38bdf8;
      --accent: #818cf8;
      --success: #34d399;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
    body {{ background: var(--bg); color: var(--text); padding: 24px; line-height: 1.5; }}
    .container {{ max-width: 1200px; margin: 0 auto; }}
    header {{ margin-bottom: 24px; border-bottom: 1px solid var(--border); padding-bottom: 16px; display: flex; justify-content: space-between; align-items: flex-start; }}
    h1 {{ font-size: 24px; font-weight: 700; color: #fff; }}
    p.subtitle {{ color: var(--text-muted); font-size: 14px; margin-top: 4px; }}
    .actions {{ display: flex; gap: 12px; }}
    .btn {{ background: var(--primary); color: #000; border: none; padding: 10px 18px; border-radius: 6px; font-weight: 600; cursor: pointer; transition: all 0.2s; font-size: 14px; }}
    .btn:hover {{ background: #7dd3fc; }}
    .btn-secondary {{ background: #475569; color: #fff; }}
    .btn-secondary:hover {{ background: #64748b; }}
    .legend-card {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px; padding: 16px; margin-bottom: 24px; }}
    .legend-card h3 {{ font-size: 16px; margin-bottom: 8px; color: var(--accent); }}
    .legend-card ul {{ list-style: none; display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--text-muted); }}
    .legend-card li strong {{ color: var(--text); }}
    .voice-row {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
    .voice-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 8px; }}
    .voice-tag {{ font-size: 18px; font-weight: 700; color: var(--primary); background: rgba(56, 189, 248, 0.1); padding: 4px 12px; border-radius: 4px; border: 1px solid rgba(56, 189, 248, 0.2); }}
    .rating-group {{ display: flex; gap: 16px; align-items: center; font-size: 13px; color: var(--text-muted); }}
    .rating-group label {{ cursor: pointer; display: flex; align-items: center; gap: 4px; }}
    .audio-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 12px; }}
    .audio-cell {{ background: #0b1120; padding: 8px; border-radius: 6px; border: 1px solid var(--border); }}
    .sentence-mini-label {{ font-size: 11px; font-weight: 600; color: var(--accent); display: block; margin-bottom: 4px; text-transform: uppercase; }}
    audio {{ width: 100%; height: 32px; filter: invert(0.9) hue-rotate(180deg); }}
    .notes-row input {{ width: 100%; background: #0b1120; border: 1px solid var(--border); border-radius: 6px; padding: 8px 12px; color: #fff; font-size: 13px; }}
    .notes-row input:focus {{ outline: none; border-color: var(--primary); }}
    .toast {{ position: fixed; bottom: 20px; right: 20px; background: var(--success); color: #000; padding: 12px 20px; border-radius: 6px; font-weight: 600; font-size: 14px; display: none; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>Blind Voice Evaluation Sheet</h1>
        <p class="subtitle">Blind listener test across 14 voice candidates (Kokoro & Edge-TTS). Rate each voice 1–5 and provide qualitative notes.</p>
      </div>
      <div class="actions">
        <button class="btn btn-secondary" onclick="resetForm()">Reset Form</button>
        <button class="btn" id="exportBtn" onclick="exportRatings()">Export My Ratings</button>
      </div>
    </header>

    <div class="legend-card">
      <h3>Sentences Evaluated:</h3>
      <ul>{sentences_legend}</ul>
    </div>

    <div id="voicesContainer">
      {voice_cards_html}
    </div>

    <div class="toast" id="toast">Ratings exported successfully!</div>
  </div>

  <script>
    const STORAGE_KEY = "ai_interviewer_tts_ratings";

    function loadSaved() {{
      const saved = localStorage.getItem(STORAGE_KEY);
      if (!saved) return;
      try {{
        const data = JSON.parse(saved);
        if (data.ratings) {{
          for (const [voice, val] of Object.entries(data.ratings)) {{
            if (val.score) {{
              const r = document.querySelector(`input[name="rate_${{voice.replace(' ', '_')}}"][value="${{val.score}}"]`);
              if (r) r.checked = true;
            }}
            if (val.note) {{
              const noteEl = document.getElementById(`note_${{voice.replace(' ', '_')}}`);
              if (noteEl) noteEl.value = val.note;
            }}
          }}
        }}
      }} catch(e) {{}}
    }}

    function saveState() {{
      const state = collectRatings();
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    }}

    function collectRatings() {{
      const result = {{
        evaluator: "human",
        timestamp: new Date().toISOString(),
        ratings: {{}}
      }};
      const rows = document.querySelectorAll('.voice-row');
      rows.forEach(row => {{
        const voice = row.getAttribute('data-voice');
        const checked = row.querySelector(`input[name="rate_${{voice.replace(' ', '_')}}"]:checked`);
        const noteEl = document.getElementById(`note_${{voice.replace(' ', '_')}}`);
        result.ratings[voice] = {{
          score: checked ? parseInt(checked.value) : null,
          note: noteEl ? noteEl.value.trim() : ""
        }};
      }});
      return result;
    }}

    function exportRatings() {{
      const data = collectRatings();
      const blob = new Blob([JSON.stringify(data, null, 2)], {{ type: 'application/json' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'ratings.json';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      const toast = document.getElementById('toast');
      toast.style.display = 'block';
      setTimeout(() => toast.style.display = 'none', 3000);
    }}

    function resetForm() {{
      if (confirm('Clear all ratings and notes?')) {{
        localStorage.removeItem(STORAGE_KEY);
        location.reload();
      }}
    }}

    document.querySelectorAll('input').forEach(el => {{
      el.addEventListener('change', saveState);
      el.addEventListener('input', saveState);
    }});

    window.addEventListener('DOMContentLoaded', loadSaved);
  </script>
</body>
</html>
"""
    return html

if __name__ == "__main__":
    make_listening_sheet()
