import os
import sys
import time
import asyncio
import argparse

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import sounddevice as sd
import soundfile as sf
from backend.config import load_settings
from backend.audio.stt import GroqSTTAdapter
from backend.audio.tts import EdgeTTSAdapter
from backend.llm.client import MultiProviderLLMClient
from backend.llm.sentence_splitter import stream_sentences
from backend.llm.reasoning import strip_reasoning

async def run_streaming_pipeline(mode="en", audio_file=None):
    settings = load_settings()
    stt_adapter = GroqSTTAdapter(settings=settings)
    llm_client = MultiProviderLLMClient(settings=settings)
    tts_adapter = EdgeTTSAdapter(settings=settings)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)

    if mode == "hi":
        mode_label = "HINGLISH"
        suggested_phrase = "Mera backend development mein 3 saal ka experience hai, mostly Python aur database optimization pe kaam kiya hai."
        system_prompt = (
            "You are an encouraging technical interviewer in a live voice conversation. "
            "Respond in natural, friendly Hinglish. "
            "STRICT LIMIT: Exactly 1 or 2 short sentences (maximum 25 words). "
            "Acknowledge their point and ask one sharp follow-up question."
        )
        voice = settings.tts_voice_hi
        in_wav = os.path.join(data_dir, "stream_test_hi.wav")
    else:
        mode_label = "ENGLISH (INDIAN ACCENT)"
        suggested_phrase = "I have five years of experience in backend development building scalable REST APIs with Python and FastAPI."
        system_prompt = (
            "You are an expert technical interviewer in a live voice conversation. "
            "Respond in crisp, professional English. "
            "STRICT LIMIT: Exactly 1 or 2 short sentences (maximum 25 words). "
            "Acknowledge their point and ask one sharp follow-up question."
        )
        voice = settings.tts_voice_en
        in_wav = os.path.join(data_dir, "stream_test_en.wav")

    # Step 1: Obtain Audio
    if audio_file and os.path.exists(audio_file):
        in_wav = audio_file
        print(f"\n[Using existing audio file: {in_wav}]")
    else:
        print("\n" + "=" * 65)
        print(f">>> PHASE 1 STREAMING LOOP TEST: {mode_label} <<<")
        print("=" * 65)
        print(f"Suggested sentence to speak:\n\"{suggested_phrase}\"")
        print("-" * 65)

        for i in range(3, 0, -1):
            print(f"Recording in {i}...")
            time.sleep(1)

        print("\n" + "*" * 65)
        print(f"[*** SPEAK NOW ({mode_label}) - 5 SECONDS ***]")
        print("*" * 65 + "\n")

        duration = 5
        samplerate = 16000
        recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='float32')
        sd.wait()
        print("[✔] Audio capture complete.")
        sf.write(in_wav, recording.flatten(), samplerate)

    # BENCHMARK START: End of speech
    t_end_of_speech = time.perf_counter()

    # Stage 1: Speech-to-Text
    t0_stt = time.perf_counter()
    stt_res = stt_adapter.transcribe(in_wav)
    t_stt = time.perf_counter() - t0_stt

    if not stt_res.is_speech_detected:
        print(f"[STT Error] {stt_res.error}")
        return None

    print(f"\n[Stage 1: STT]      {t_stt:.2f}s | Heard: \"{stt_res.transcript}\"")

    # Stage 2 & 3: Streaming LLM + Pipelined Sentence-by-Sentence TTS
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": stt_res.transcript}
    ]

    t0_llm_stream = time.perf_counter()
    raw_token_generator = llm_client.generate_stream(messages, max_tokens=80)
    sentence_generator = stream_sentences(raw_token_generator)

    sentences = []
    first_sentence_time = None
    time_to_first_audio = None
    audio_paths = []

    s_idx = 0
    for sentence in sentence_generator:
        clean_sentence = strip_reasoning(sentence)
        if not clean_sentence:
            continue

        s_idx += 1
        sentences.append(clean_sentence)
        t_sentence_ready = time.perf_counter() - t_end_of_speech

        if s_idx == 1:
            first_sentence_time = t_sentence_ready
            print(f"[Stage 2: LLM S1]   {first_sentence_time:.2f}s from end of speech | S1: \"{clean_sentence}\"")

        # Synthesize this sentence immediately
        out_s_mp3 = os.path.join(data_dir, f"stream_{mode}_s{s_idx}.mp3")
        t0_tts_s = time.perf_counter()
        tts_res = await tts_adapter.synthesize(clean_sentence, voice=voice, output_path=out_s_mp3)
        t_tts_s = time.perf_counter() - t0_tts_s
        audio_paths.append(out_s_mp3)

        if s_idx == 1:
            # Play first sentence audio immediately
            time_to_first_audio = time.perf_counter() - t_end_of_speech
            print(f"[Stage 3: TTS S1]   {t_tts_s:.2f}s synthesis | First audio ready at {time_to_first_audio:.2f}s")
            try:
                os.startfile(out_s_mp3)
                print(f"[Playback]          Started playing Sentence 1 immediately!")
            except Exception as e:
                print(f"Could not open media player: {e}")
        else:
            print(f"[Stage 3: TTS S{s_idx}]   {t_tts_s:.2f}s synthesis | S{s_idx}: \"{clean_sentence}\"")

    t_total_turnaround = time.perf_counter() - t_end_of_speech

    print("\n" + "=" * 65)
    print(f"STREAMING LATENCY REPORT: {mode_label}")
    print("=" * 65)
    print(f"STT Latency:                {t_stt:.2f}s")
    if first_sentence_time is not None:
        print(f"LLM S1 Formed at:           {first_sentence_time:.2f}s (from end of speech)")
    if time_to_first_audio is not None:
        print(f"TIME TO FIRST AUDIO (TTFA): {time_to_first_audio:.2f}s (Target: < 2.5s)")
    print(f"Full Turn Completion:       {t_total_turnaround:.2f}s")
    print(f"Full AI Response ({len(sentences)} sentences): \"{' '.join(sentences)}\"")
    print("-" * 65)

    if time_to_first_audio is not None:
        if time_to_first_audio <= 2.5:
            print(f"[PASS] TTFA is {time_to_first_audio:.2f}s — WELL UNDER the 2.5s target!")
        else:
            print(f"[INFO] TTFA is {time_to_first_audio:.2f}s (exceeds 2.5s by {time_to_first_audio - 2.5:.2f}s).")
    print("=" * 65)

    return {
        "mode": mode_label,
        "stt_time": t_stt,
        "ttfa": time_to_first_audio,
        "total_time": t_total_turnaround,
        "user_said": stt_res.transcript,
        "ai_replied": " ".join(sentences)
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["en", "hi"], default="en")
    parser.add_argument("--audio", default=None, help="Path to pre-recorded wav file if testing without mic")
    args = parser.parse_args()
    asyncio.run(run_streaming_pipeline(args.lang, args.audio))
