"""Check relative Markdown links in the public product tree."""

import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^\s)]+)\)")


def main():
    missing = []
    paths = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md"), *ROOT.glob("integrations/**/*.md"),
             *ROOT.glob("benchmarks/*.md"), *ROOT.glob(".github/*.md")]
    for path in paths:
        for target in LINK.findall(path.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("#"):
                continue
            dest = unquote(target.split("#", 1)[0])
            if dest and not (path.parent / dest).exists():
                missing.append(f"{path.relative_to(ROOT)}: {target}")
    if missing:
        raise SystemExit("Broken documentation links:\n" + "\n".join(missing))
    print(f"Checked relative links in {len(paths)} Markdown files")


if __name__ == "__main__":
    main()
