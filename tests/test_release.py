"""Release gate and archive-content regressions, without building or publishing a release."""

import io
import os
import subprocess as sp
import tarfile
import tempfile
import unittest
from pathlib import Path

from tooling.smoke_package import verify_sdist

ROOT = Path(__file__).resolve().parents[1]


class ReleaseChecks(unittest.TestCase):
    def test_parallel_release_check_orders_build_before_smoke(self):
        # Exercise the actual release-check dependency graph in an isolated
        # directory, replacing expensive recipes with bounded fixture targets.
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "Makefile").write_text((ROOT / "Makefile").read_text() + """
check test:
	@true
build:
	@sleep 0.3; touch built
smoke:
	@test -f built
	@touch smoked
""")
            env = dict(os.environ)
            for name in ("MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "MAKELEVEL", "GNUMAKEFLAGS"):
                env.pop(name, None)
            sp.run(["make", "-j4", "release-check"], cwd=d, env=env,
                   check=True, capture_output=True, timeout=15)
            self.assertTrue((d / "smoked").exists())
            (d / "smoked").unlink()
            # Standalone smoke must inspect existing artifacts, not rebuild them.
            (d / "built").write_text("existing")
            sp.run(["make", "smoke"], cwd=d, env=env, check=True,
                   capture_output=True, timeout=10)
            self.assertTrue((d / "smoked").exists())
            self.assertEqual((d / "built").read_text(), "existing")

    def test_sdist_rejects_unexpected_or_changed_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "MANIFEST.in").write_text("include README.md\n")
            (root / "README.md").write_text("public")
            path = root / "execgear-test.tar.gz"

            def archive(entries):
                with tarfile.open(path, "w:gz") as tar:
                    for name, content in entries:
                        member = tarfile.TarInfo("execgear-test/" + name)
                        if content is None:
                            member.type = tarfile.SYMTYPE
                            member.linkname = "README.md"
                            tar.addfile(member)
                        else:
                            member.size = len(content)
                            tar.addfile(member, io.BytesIO(content))

            valid = [("README.md", b"public"), ("PKG-INFO", b"metadata")]
            archive(valid)
            verify_sdist(path, root)
            for entries in (
                valid + [("docs/private.md", b"private")],
                [("README.md", b"changed")],
                [("README.md", None)],
                valid + [("README.md", b"public")],
                [("PKG-INFO", b"metadata")],
            ):
                with self.subTest(entries=entries):
                    archive(entries)
                    with self.assertRaises(ValueError):
                        verify_sdist(path, root)
