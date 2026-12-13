"""Installed separately from the release. Never execute fetched Python as root."""

import datetime, fcntl, json, os, shutil, subprocess, tarfile, time, urllib.request
from pathlib import Path
from backup import run, DB, STATE, snapshot, CONFIG, USER_MODE

os.chdir(STATE)
current = STATE / "current"
db = DB["reserve"]
gate = STATE / "maintenance"
status = STATE / "deploy.json"
previous = STATE / "previous.sqlite"


def call(*args, **kw):
    if USER_MODE:
        if args[0] == "systemctl":
            args = (
                "systemctl",
                "--user",
                *[x for x in args[1:] if x != "reserve-link.service"],
            )
        if args[0] == "systemd-run":
            args = ("/usr/bin/python3", "-B", "-m", "unittest", "-v", "test_core")
            kw["cwd"] = STATE / "releases" / git("rev-parse", "FETCH_HEAD")
        if args[0] == "runuser":
            args = args[4:]
    return subprocess.check_output(args, timeout=150, **kw).decode().strip()


def git(*args):
    return call("git", "--git-dir=repository.git", *args)


def switch(path):
    tmp = STATE / "pending"
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(path)
    tmp.replace(current)


def healthy(sha):
    for _ in range(20):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8775/health", timeout=2) as r:
                if json.load(r)["commit"] == sha:
                    return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("health failed")


def deploy(info):
    if USER_MODE and Path("/opt/reserve/current").exists():
        raise RuntimeError("System installation active")
    if gate.exists():
        raise RuntimeError("unfinished deployment, inspect maintenance")
    git("fetch", "--quiet", "origin", "refs/heads/main")
    sha = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
    old = current.resolve() if current.exists() else None
    if old and old.name == sha:
        healthy(sha)
        return "current"
    if old:
        git("merge-base", "--is-ancestor", old.name, sha)
    if "VERSION" not in git("ls-tree", "--name-only", sha).splitlines():
        return "awaiting Core"
    path = STATE / "releases" / sha
    if path.exists():
        shutil.rmtree(path)
    path.mkdir()
    call("git", "--git-dir=repository.git", "archive", "-o", "candidate.tar", sha)
    with tarfile.open("candidate.tar") as tar:
        if any(not (m.isfile() or m.isdir()) for m in tar):
            raise ValueError("links")
        tar.extractall(path, filter="data")
    call(
        "systemd-run",
        "--quiet",
        "--wait",
        "--collect",
        "-p",
        "DynamicUser=yes",
        "-p",
        "PrivateNetwork=yes",
        "-p",
        "PrivateTmp=yes",
        "-p",
        "MemoryMax=220M",
        "-p",
        "WorkingDirectory=" + str(path),
        "/usr/bin/python3",
        "-B",
        "-m",
        "unittest",
        "-v",
        "test_core",
    )
    schema = int((path / "VERSION").read_text().split()[1])
    gate.touch()
    try:
        call("systemctl", "stop", "reserve.service", "reserve-link.service")
        existed = db.exists()

        def ownership():
            if USER_MODE:
                return
            for file in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
                if file.exists() and not file.is_symlink():
                    shutil.chown(file, "reserve", "reserve")

        previous.unlink(missing_ok=True)
        if existed:
            version = snapshot(db, previous)
            ownership()
            previous.chmod(0o600)
            if schema != version:
                run("reserve", "migration")
                ownership()
        try:
            call(
                "runuser",
                "-u",
                "reserve",
                "--",
                "/usr/bin/python3",
                "-B",
                str(path / "core.py"),
            )
            switch(path)
            call("systemctl", "start", "reserve.service")
            healthy(sha)
        except Exception:
            call("systemctl", "stop", "reserve.service")
            if existed:
                snapshot(previous, db)
                ownership()
            if old:
                switch(old)
                call("systemctl", "start", "reserve.service")
                healthy(old.name)
            else:
                current.unlink(missing_ok=True)
            raise
        if not existed:
            call("systemctl", "start", "--no-block", "reserve-backup.service")
        info.update(commit=sha, activated=now())
        return "deployed"
    finally:
        if current.exists():
            call("systemctl", "start", "reserve.service")
            healthy(current.resolve().name)
            gate.unlink()
            if not USER_MODE and (CONFIG / "link.env").exists():
                call("systemctl", "start", "reserve-link.service")
        else:
            gate.unlink()


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


if __name__ == "__main__":
    with open("deploy.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        info = json.loads(status.read_text()) if status.exists() else {}
        info["result"] = "failed"
        try:
            info["result"] = deploy(info)
        finally:
            info["checked"] = now()
            temp = status.with_suffix(".tmp")
            temp.write_text(json.dumps(info))
            temp.replace(status)
            print(info)
