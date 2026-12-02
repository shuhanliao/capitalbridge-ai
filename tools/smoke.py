"""Boot the distributed local entry point and exercise the report path."""

import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen


def main():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-m", "capitalbridge", "--port", str(port)]
    with subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
        try:
            for _ in range(65):
                if child.poll() is not None:
                    raise RuntimeError("CapitalBridge exited before listening.")
                try:
                    with urlopen(base + "/healthz", timeout=0.5) as reply:
                        assert json.load(reply)["status"] == "ok"
                    break
                except OSError:
                    time.sleep(0.15)
            else:
                raise RuntimeError("CapitalBridge did not start.")
            with urlopen(base + "/", timeout=3) as reply:
                assert b"The Home Depot" in reply.read()
            with urlopen(base + "/report.json?case=low&preset=downside&shock=275", timeout=3) as reply:
                assert "attachment" in reply.headers["Content-Disposition"]
                report = json.load(reply)
                assert report["analysis"]["case"]["id"] == "low"
                assert report["analysis"]["inputs"]["shock"] == 275
                assert report["analysis"]["credit"]["stressed_coverage"] < 4.2
            with urlopen(base + "/report.html?case=low&preset=downside&shock=275", timeout=3) as reply:
                assert b"275.00bp" in reply.read()
            print(f"Local launch, Home Depot view, Lowe’s scenario and both exports passed on {sys.platform}.")
        finally:
            if child.poll() is None:
                child.terminate()
            try:
                output, _ = child.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                output, _ = child.communicate()
            if output:
                print(output.strip())


if __name__ == "__main__":
    main()
