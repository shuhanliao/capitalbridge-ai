"""Verify the local product using a fresh environment and approved wheel bytes."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


def run(command, log, env):
    with log.open("w", encoding="utf-8") as output:
        subprocess.run(command, stdout=output, stderr=subprocess.STDOUT, cwd=ROOT, env=env, check=True)


def wheel_hashes(folder):
    supported = {}
    for line in (ROOT / "tools" / "wheelhouse-sha256.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(None, 1)
        supported[name] = digest
    checked = {}
    for path in folder.rglob("*.whl"):
        digest = sha256(path.read_bytes()).hexdigest()
        if supported.get(path.name) != digest:
            raise ValueError(f"Wheel is outside the approved bundle or has changed: {path.name}")
        checked[path.name] = digest
    if not checked:
        raise ValueError("No dependency wheels to validate.")
    return checked


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="Evidence directory")
    cli.add_argument("--wheelhouse", type=Path, help="Use local wheels directly")
    args = cli.parse_args()
    if sys.version_info[:2] != (3, 12):
        cli.error("This delivery uses CPython 3.12.")
    evidence = args.out.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    revision = os.environ.get("GITHUB_SHA", "")
    env = {**os.environ, "PYTHONUTF8": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
    with TemporaryDirectory(prefix="capitalbridge-acceptance-") as temporary:
        work = Path(temporary)
        wheels = args.wheelhouse.resolve() if args.wheelhouse else work / "wheelhouse"
        if not args.wheelhouse:
            run([sys.executable, "-m", "pip", "download", "--only-binary=:all:",
                 "--dest", str(wheels), "-r", "requirements.lock"], evidence / "01-wheel-download.log", env)
        verified = wheel_hashes(wheels)
        venv = work / "venv"
        run([sys.executable, "-m", "venv", str(venv)], evidence / "02-create-environment.log", env)
        python = str(venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
        run([python, "-m", "pip", "install", "--no-index", "--find-links", str(wheels), "-r", "requirements.lock"],
            evidence / "03-offline-install.log", env)
        run([python, "-m", "pip", "check"], evidence / "04-dependency-check.log", env)
        run([python, "-m", "unittest", "discover", "-s", "tests", "-v"], evidence / "05-unit-tests.log", env)
        run([python, "tools/smoke.py"], evidence / "06-local-launch-and-export.log", env)
        run([python, "tools/replay.py", "--out", str(evidence / "replay")], evidence / "07-replay.log", env)
    record = {
        "version": "0.1.0",
        "revision": revision,
        "start_utc": started,
        "finish_utc": datetime.now(timezone.utc).isoformat(),
        "runner": os.environ.get("RUNNER_OS", "local"),
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "wheel_sha256": verified,
        "checks": ["approved wheel hashes", "fresh offline dependency installation", "unit tests",
                   "localhost launch and HTML/JSON exports", "Decimal reference replay"],
        "result": "pass",
    }
    (evidence / "acceptance.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
