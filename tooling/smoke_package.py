"""Verify built artifacts and an installed wheel without touching user state."""

import argparse
import json
import os
import subprocess as sp
import sys
import tarfile
import tempfile
import venv
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"__init__.py", "__main__.py", "cli.py", "control.py", "jobs.py", "results.py", "state.py", "supervisor.py"}


def sdist_source_files(root=ROOT):
    # The manifest is an explicit list, never a recursive wildcard over local files.
    files = set()
    for line in (root / "MANIFEST.in").read_text().splitlines():
        if line.startswith("include "):
            files.update(line.split()[1:])
        elif line.strip():
            raise ValueError("unexpected source manifest directive")
    return files


def verify_sdist(path, root=ROOT):
    expected = sdist_source_files(root)
    generated = {"PKG-INFO", "setup.cfg"} | {
        "execgear.egg-info/" + name for name in (
            "PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt",
            "requires.txt", "top_level.txt",
        )
    }
    allowed = expected | generated
    directories = {str(parent) for name in allowed for parent in PurePosixPath(name).parents}
    seen = set()
    prefix = path.name.removesuffix(".tar.gz")
    with tarfile.open(path) as archive:
        for item in archive.getmembers():
            parts = PurePosixPath(item.name).parts
            if not parts or parts[0] != prefix or ".." in parts:
                raise ValueError("unexpected sdist path: " + item.name)
            relative = str(PurePosixPath(*parts[1:]))
            if item.isdir() and relative in directories:
                continue
            if not item.isfile() or relative not in allowed or relative in seen:
                raise ValueError("unexpected or duplicate sdist member: " + item.name)
            seen.add(relative)
            if relative in expected:
                with archive.extractfile(item) as stream:
                    if stream.read() != (root / relative).read_bytes():
                        raise ValueError("sdist source mismatch: " + relative)
    if missing := expected - seen:
        raise ValueError("missing sdist files: " + ", ".join(sorted(missing)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    wheels = sorted(args.dist.glob("execgear-*.whl"))
    sdists = sorted(args.dist.glob("execgear-*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit("expected exactly one ExecGear wheel and source distribution")
    with zipfile.ZipFile(wheels[0]) as z:
        names = set(z.namelist())
        modules = {n.split("/", 1)[1] for n in names if n.startswith("execgear/")}
        if modules != ALLOWED or any(not (n.startswith("execgear/") or ".dist-info/" in n) for n in names):
            raise SystemExit("unexpected wheel contents")
    verify_sdist(sdists[0])
    print("Source distribution contents: PASS (explicit source manifest)")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        # Rebuild the sdist offline with the already installed development backend.
        rebuilt = d / "rebuilt"
        rebuilt.mkdir()
        sp.run([sys.executable, "-m", "pip", "wheel", "--no-index", "--no-deps",
                "--no-build-isolation", "--wheel-dir", rebuilt, sdists[0].resolve()],
               cwd=d, check=True, timeout=90)
        rebuilt_wheels = list(rebuilt.glob("execgear-*.whl"))
        if len(rebuilt_wheels) != 1:
            raise RuntimeError("sdist did not build one ExecGear wheel")
        with zipfile.ZipFile(wheels[0]) as original, zipfile.ZipFile(rebuilt_wheels[0]) as rebuilt_zip:
            for name in ALLOWED:
                path = "execgear/" + name
                if original.read(path) != rebuilt_zip.read(path):
                    raise RuntimeError("sdist wheel module mismatch: " + path)
        print("Source distribution rebuild: PASS (module payloads identical)")
        venv.EnvBuilder(with_pip=True).create(d / "venv")
        python = d / "venv/bin/python"
        cli = d / "venv/bin/execgear"
        env = dict(os.environ, EXECGEAR_HOME=str(d / "state"))
        env.pop("PYTHONPATH", None)
        sp.run([python, "-m", "pip", "install", "--no-index", "--no-deps", wheels[0].resolve()],
               cwd=d, env=env, check=True, timeout=60)
        print(sp.check_output([cli, "--version"], cwd=d, env=env, text=True, timeout=10).strip())
        for rc in (0, 47):
            p = sp.run([cli, "run", "--timeout", "5", "--", python, "-c",
                        f'print("package smoke");raise SystemExit({rc})'], check=False,
                       cwd=d, env=env, capture_output=True, timeout=15)
            if p.returncode != rc:
                raise RuntimeError(f"unexpected installed exit: {p.returncode}: {p.stderr!r}")
            receipt = json.loads(p.stdout)
            if receipt["returncode"] != rc or Path(receipt["log"]).read_bytes() != b"package smoke\n":
                raise RuntimeError("installed receipt/log mismatch")
        print("Installed wheel smoke: PASS (success and failure)")


if __name__ == "__main__":
    main()
