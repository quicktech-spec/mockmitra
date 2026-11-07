import subprocess
import glob
import sys

files_forward = sorted(glob.glob("tests/**/test_*.py", recursive=True))
files_reverse = list(reversed(files_forward))

cmd = [
    r".venv\Scripts\pytest.exe",
    "-m", "not live and not e2e",
    "--disable-socket",
    "--allow-hosts=127.0.0.1,localhost",
    "-v",
] + files_reverse

p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for line in p.stdout:
    sys.stdout.write(line)
    sys.stdout.flush()
p.wait()
