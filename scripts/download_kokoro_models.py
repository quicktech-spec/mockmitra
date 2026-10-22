import os
import sys
import urllib.request
import time

FILES = {
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
    "kokoro-v1.0.int8.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.int8.onnx",
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx"
}

TARGET_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models", "kokoro"))

def download_file(name, url):
    target_path = os.path.join(TARGET_DIR, name)
    if os.path.exists(target_path) and os.path.getsize(target_path) > 1000000:
        print(f"[SKIP] {name} already exists ({os.path.getsize(target_path) / (1024*1024):.2f} MB)")
        return target_path

    print(f"[DOWNLOAD] Fetching {name} from {url}...")
    t0 = time.time()
    temp_path = target_path + ".tmp"
    
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp, open(temp_path, "wb") as f:
        total_size = int(resp.headers.get("content-length", 0))
        downloaded = 0
        last_print = 0
        while True:
            chunk = resp.read(1024 * 512)
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)
            if time.time() - last_print > 2.0:
                pct = (downloaded / total_size * 100) if total_size else 0
                mb = downloaded / (1024 * 1024)
                print(f"  {name}: {mb:.1f} MB ({pct:.1f}%)")
                last_print = time.time()

    os.replace(temp_path, target_path)
    elapsed = time.time() - t0
    final_mb = os.path.getsize(target_path) / (1024 * 1024)
    print(f"[DONE] {name} saved ({final_mb:.2f} MB in {elapsed:.1f}s)")
    return target_path

def main():
    os.makedirs(TARGET_DIR, exist_ok=True)
    print(f"Downloading Kokoro models into: {TARGET_DIR}")
    for name, url in FILES.items():
        download_file(name, url)
    print("All Kokoro model assets verified.")

if __name__ == "__main__":
    main()
