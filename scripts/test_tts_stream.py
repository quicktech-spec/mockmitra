import asyncio
import sys
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.audio.streaming_tts import StreamingTTSManager

async def main():
    mgr = StreamingTTSManager()
    print("Starting stream...")
    count = 0
    async for c in mgr.stream_audio_for_text("Hello, welcome to the interview."):
        count += 1
        print(f"Chunk {count}: {len(c['audio_bytes'])} bytes")
        if count >= 3:
            break
    print("Done!")

if __name__ == "__main__":
    asyncio.run(main())
