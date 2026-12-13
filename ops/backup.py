"""Fixed application inputs. FORGE requires system installation. AES-GCM archive per application with a separate recovery key."""

import datetime as dt, fcntl, io, json, os, shutil, sqlite3, sys, tarfile, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MOUNT = Path("/mnt/household")
CONFIG = Path("/etc/reserve")
STATE = Path("/opt/reserve")
DB = {
    "reserve": Path("/var/lib/reserve/reserve.db"),
    "forge": Path("/var/lib/shopbrain/workspace.sqlite3"),
}


USER_MODE = "RESERVE_STATE" in os.environ and os.geteuid() != 0
if USER_MODE:
    STATE = Path(os.environ["RESERVE_STATE"])
    MOUNT = Path(os.environ["RESERVE_MOUNT"])
    CONFIG = STATE / "config"
    DB = {"reserve": Path(os.environ["RESERVE_DATA"]) / "reserve.db"}


def mounted():
    return (
        MOUNT.is_mount()
        and MOUNT.stat().st_dev
        == Path("/dev/disk/by-uuid/" + (CONFIG / "uuid").read_text().strip())
        .stat()
        .st_rdev
    )


def snapshot(src, dst):
    from contextlib import closing

    with closing(
        sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)
    ) as a, closing(sqlite3.connect(dst)) as b:
        a.backup(b, pages=128)
        if b.execute("pragma integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("integrity")
        return b.execute("pragma user_version").fetchone()[0]


def retain(names):
    keep = set()
    for fmt, count in [("%Y%m%d", 7), ("%G%V", 4), ("%Y%m", 6)]:
        found = set()
        for n in sorted(names, reverse=True):
            t = dt.datetime.strptime(n[:8], "%Y%m%d").strftime(fmt)
            if t not in found and len(found) < count:
                keep.add(n)
                found.add(t)
    return keep


def decrypt(data, app, key):
    return AESGCM(key).decrypt(data[:12], data[12:], app.encode())


def restore(path, app, key, out):
    with tarfile.open(fileobj=io.BytesIO(decrypt(path.read_bytes(), app, key))) as tar:
        tar.extractall(out, filter="data")
    snapshot(out / "database.sqlite", out / "restored.sqlite")


def ensure_mount():
    if USER_MODE and not MOUNT.is_mount():
        import subprocess

        device = Path("/dev/disk/by-uuid") / (CONFIG / "uuid").read_text().strip()
        if device.is_block_device():
            subprocess.run(
                [
                    "udisksctl",
                    "mount",
                    "--no-user-interaction",
                    "-b",
                    str(device.resolve()),
                ],
                timeout=15,
                check=True,
            )
    if not mounted():
        raise RuntimeError("USB missing or incorrect")


def backup(app, reason):
    ensure_mount()
    # Pin the mounted filesystem even if the device disappears mid-write.
    os.chdir(MOUNT)
    if os.stat(".").st_dev != MOUNT.stat().st_dev or not mounted():
        raise RuntimeError("mount changed")
    folder = Path(app)
    folder.mkdir(exist_ok=True)
    key = (CONFIG / "backup.key").read_bytes()
    now = dt.datetime.now(dt.timezone.utc)
    name = now.strftime("%Y%m%dT%H%M%S%fZ-") + reason + ".aes"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        db = work / "database.sqlite"
        snapshot(DB[app], db)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=1) as tar:
            tar.add(db, "database.sqlite")
            prefix = "shopbrain" if app == "forge" else "reserve"

            def safe(info):
                return None if info.name.endswith("/backup.key") else info

            paths = (
                [CONFIG, STATE / "ops"]
                if USER_MODE
                else [
                    Path("/etc") / prefix,
                    Path("/etc/fstab"),
                    Path("/usr/local/lib") / prefix,
                    *Path("/etc/systemd/system").glob(prefix + "*"),
                    *Path("/etc/systemd/system").glob(
                        "forge-*" if app == "forge" else "reserve@*"
                    ),
                ]
            )
            for path in paths:
                if path.exists():
                    tar.add(path, "system/" + str(path).lstrip("/"), filter=safe)
            tar.addfile(*release_info(prefix))
        nonce = os.urandom(12)
        temp = folder / (name + ".part")
        with temp.open("xb") as f:
            f.write(nonce + AESGCM(key).encrypt(nonce, buf.getvalue(), app.encode()))
            f.flush()
            os.fsync(f.fileno())
        restore(temp, app, key, work / "check")
        temp.rename(folder / name)
        shutil.copyfile(
            (
                STATE / "ops/RECOVERY.md"
                if USER_MODE
                else "/usr/local/lib/reserve/RECOVERY.md"
            ),
            "RECOVERY.md",
        )
        names = {p.name for p in folder.glob("????????T????????????Z-*.aes")}
        for old in names - retain(names) - {name}:
            (folder / old).unlink()
        os.sync()
        return dict(
            file=name, verified=now.isoformat(), free=shutil.disk_usage(".").free
        )


def release_info(prefix):
    data = str(
        ((STATE if USER_MODE else Path("/opt") / prefix) / "current").resolve()
    ).encode()
    info = tarfile.TarInfo("release.txt")
    info.size = len(data)
    return info, io.BytesIO(data)


def run(app, reason):
    with open(STATE / "backup.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        status = STATE / (app + "-backup.json")
        data = json.loads(status.read_text()) if status.exists() else {}
        try:
            data = backup(app, reason)
            data["result"] = "verified"
        except Exception as e:
            data["result"] = "failed " + type(e).__name__
            raise
        finally:
            data["attempt"] = dt.datetime.now(dt.timezone.utc).isoformat()
            temp = status.with_suffix(".tmp")
            temp.write_text(json.dumps(data))
            temp.chmod(0o644)
            temp.replace(status)
            print(app, reason, data, file=sys.stderr, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1] == "mount":
        ensure_mount()
    elif sys.argv[1] == "restore":
        _, _, app, file, key, out = sys.argv
        dest = Path(out)
        dest.mkdir(mode=0o700)
        restore(Path(file), app, Path(key).read_bytes(), dest)
    elif sys.argv[1] == "import":
        run("reserve", "import")
        print("verified", flush=True)
    else:
        failures = []
        for app in DB:
            try:
                run(app, "nightly")
            except Exception as e:
                failures.append(str(e))
        if failures:
            raise RuntimeError(failures)
