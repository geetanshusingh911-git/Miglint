"""Local Windows service supervisor. Keep the console open until shutdown."""

from pathlib import Path
import os, sys, subprocess as sp, secrets, shutil, time, urllib.request, webbrowser, socket


def run(*command, cwd="."):
    sp.run(command, cwd=cwd, check=True)


def ready(process, url):
    for _ in range(90):
        if process.poll() is not None:
            raise RuntimeError(f"Service exited before {url} was ready")
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(1)
    raise RuntimeError("Startup timeout at " + url)


def main():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("Select Python 3.12 on PATH.")
    for exe in ["node", "npm.cmd", "docker"]:
        if not shutil.which(exe):
            raise RuntimeError("Install Node 22+ and Docker Desktop. Missing " + exe)
    if int(sp.check_output(["node", "-p", "process.versions.node.split('.')[0]"])) < 22:
        raise RuntimeError("Install Node.js 22 or newer.")
    if sp.call(["docker", "info"], stdout=sp.DEVNULL, stderr=sp.DEVNULL):
        raise RuntimeError(
            "Open Docker Desktop in Linux container mode, wait for the engine, then retry."
        )
    for port in (3000, 8000):
        with socket.socket() as s:
            if not s.connect_ex(("127.0.0.1", port)):
                raise RuntimeError(
                    f"Port {port} already in use. Stop the previous instance first."
                )
    env = Path(".env")
    if not env.exists():
        env.write_text(
            "MIGLINT_PASSWORD=" + secrets.token_hex(24) + "\nSEED_ROWS=1000000\n"
        )
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        k, _, v = line.partition("=")
        if k in ("MIGLINT_PASSWORD", "SEED_ROWS", "MIGLINT_DSN"):
            os.environ.setdefault(k, v.strip())
    if not os.getenv("MIGLINT_PASSWORD") or os.getenv("SEED_ROWS") not in (
        "10000",
        "1000000",
    ):
        raise RuntimeError("Check .env password and SEED_ROWS (10000 or 1000000).")
    py = Path(".venv/Scripts/python.exe").resolve()
    if not py.exists():
        run(sys.executable, "-m", "venv", ".venv")
    tmp = py.parents[1] / "tmp"
    tmp.mkdir(exist_ok=True)
    os.environ["TMP"] = os.environ["TEMP"] = str(tmp)
    if not Path(".venv/installed").exists():
        run(py, "-m", "pip", "install", "-e", ".")
        Path(".venv/installed").touch()
    os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
    if not Path("web/node_modules/next").exists():
        run("npm.cmd", "ci", cwd="web")
    if not Path("web/.next/BUILD_ID").exists():
        run("npm.cmd", "run", "build", cwd="web")
    compose = ["docker", "compose", "-f", "simulator/docker-compose.yml"]
    flag = Path(".miglint-stop")
    flag.unlink(missing_ok=True)
    children = []
    try:
        run(*compose, "up", "-d", "--wait", "--wait-timeout", "150")
        children.append(
            sp.Popen(
                [
                    py,
                    "-m",
                    "uvicorn",
                    "api.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ]
            )
        )
        ready(children[-1], "http://127.0.0.1:8000/api/health")
        children.append(
            sp.Popen(
                ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1"],
                cwd="web",
            )
        )
        ready(children[-1], "http://127.0.0.1:3000")
        webbrowser.open("http://127.0.0.1:3000")
        print("Keep this window open. Use Stop MigLint.cmd to shut down.")
        while not flag.exists() and all(p.poll() is None for p in children):
            time.sleep(0.5)
    finally:
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:8000/api/simulator/stop",
                data=b"{}",
                headers={"Content-Type": "application/json"},
            )
            if children and children[0].poll() is None:
                urllib.request.urlopen(req, timeout=2).close()
                time.sleep(2)
        except OSError:
            pass
        for p in reversed(children):
            if p.poll() is None:
                p.terminate()
                p.wait()
        run(*compose, "stop")
        flag.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as error:
        print(error)
        sys.exit(1)
