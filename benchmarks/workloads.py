"""Local-only workloads; all writes happen in a fresh temporary directory."""

import hashlib
import random
import sqlite3
import subprocess as sp
import sys
import tarfile
import tempfile
from pathlib import Path


def build(d):
    units = range(16)
    for i in units:
        (d / f"u{i}.c").write_text(f"int f{i}(void) {{return {i};}}\n")
    (d / "main.c").write_text(
        "\n".join(f"int f{i}(void);" for i in units)
        + "\nint main(void){return ("
        + "+".join(f"f{i}()" for i in units)
        + f")!={sum(units)};}}\n"
    )
    (d / "Makefile").write_text(
        "app: "
        + " ".join(["main.o", *(f"u{i}.o" for i in units)])
        + "\n\t$(CC) $^ -o $@\n"
    )
    sp.run(["make", "-s", "-j2", "app"], cwd=d, check=True)
    sp.run([d / "app"], check=True)
    print("compiled, linked and verified 16 units")


def backup(d):
    rng = random.Random(42)
    src = d / "src"
    src.mkdir()
    expected = {}
    for i in range(256):
        data = rng.randbytes(256 * 1024)
        name = f"{i}.bin"
        (src / name).write_bytes(data)
        expected[name] = hashlib.sha256(data).digest()
    with tarfile.open(d / "backup.tar.gz", "w:gz") as archive:
        for name in sorted(expected):
            archive.add(src / name, arcname=name)
    with tarfile.open(d / "backup.tar.gz") as archive:
        actual = {
            item.name: hashlib.sha256(archive.extractfile(item).read()).digest()
            for item in archive
        }
    assert actual == expected
    print("verified 256 members, 67108864 restored bytes")


def deploy(d):
    for release, status in [("v1", 0), ("v2", 23)]:
        (d / release).mkdir()
        (d / release / "smoke.py").write_text(f"raise SystemExit({status})")

    def activate(version):
        (d / "new").symlink_to(version)
        (d / "new").replace(d / "current")
        print("activate", version, flush=True)

    activate("v1")
    activate("v2")
    rc = sp.run([sys.executable, d / "current/smoke.py"], check=False).returncode
    if rc:
        activate("v1")
    sp.run([sys.executable, d / "current/smoke.py"], check=True)
    print("smoke failed; rollback verified", file=sys.stderr)
    return rc


def data_job(d):
    with sqlite3.connect(d / "warehouse.db") as db:
        db.execute("create table events(bucket int, val int)")
        db.executemany(
            "insert into events values(?,?)", ((i % 97, i) for i in range(2800000))
        )
        rows = list(
            db.execute(
                "select bucket, count(*),sum(val) from events group by bucket order by bucket"
            )
        )
    assert sum(r[2] for r in rows) == 2799999 * 2800000 // 2
    print(f"aggregated 2800000 records into {len(rows)} groups")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        sys.exit(
            {"build": build, "backup": backup, "deploy": deploy, "data": data_job}[
                sys.argv[1]
            ](Path(t))
        )
