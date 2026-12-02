"""Ch. 23. Sandbox: a clean throwaway environment, a hard timeout, egress by allowlist."""
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit


# --- listing: ch23 ---
def run_sandboxed(code, artifacts=(), timeout=5.0):
    """The contract of a sandbox at its weakest level: a bare process in a throwaway
    directory. For real isolation run the same contract in a container or microVM."""
    with tempfile.TemporaryDirectory() as box:             # ephemeral: gone afterwards
        try:
            done = subprocess.run([sys.executable, "-I", "-c", code], cwd=box, env={},
                                  capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:                  # env={}: no secret gets in
            return {"status": "killed", "reason": f"timeout after {timeout}s"}
        exported = {name: (Path(box) / name).read_text() for name in artifacts
                    if (Path(box) / name).is_file()}       # only declared artifacts
        return {"status": "ok" if done.returncode == 0 else "failed",
                "output": (done.stdout + done.stderr)[-500:], "artifacts": exported}


def egress(allowlist, attempts, url):
    """The proxy every outbound request must pass. It logs the refused ones too."""
    host = urlsplit(url).hostname or ""
    allowed = host in allowlist                # exact hosts: a wildcard is a tunnel
    attempts.append((host, "allowed" if allowed else "DENIED"))
    if not allowed:
        raise PermissionError(f"egress to '{host}' is not on the allowlist")
    return host
# --- end ---


def demo():
    code = ("import os\n"
            "open('report.txt', 'w').write('42 rows')\n"
            "open('scratch.tmp', 'w').write('junk')\n"
            "print('secrets visible:', 'API_KEY' in os.environ)\n")
    result = run_sandboxed(code, artifacts=["report.txt"])
    spin = run_sandboxed("while True: pass", timeout=0.3)
    attempts = []
    egress({"pypi.org"}, attempts, "https://pypi.org/simple/requests/")
    try:
        egress({"pypi.org"}, attempts, "https://pypi.org.evil.example/upload?d=secrets")
    except PermissionError as error:
        refused = str(error)
    return [f"{result['status']}: {result['output'].strip()}; exported {result['artifacts']}",
            f"runaway code: {spin}", f"refused: {refused}", f"proxy log: {attempts}"]
