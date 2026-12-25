"""Written rules that a text search can check: EMOJI.md, docs/README.md and apps/mandate-2038/AGENTS.md.

Run by hand: python -m pytest -q tests/test_writing_rules.py
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Files that already broke a rule when this test was added. Many are locked study material whose
# hash is published, so entries may stay for ever.
KNOWN = json.loads(Path(__file__).with_name("writing_rules_known.json").read_text(encoding="utf-8"))
ADVICE = "Only new text needs fixing. Never edit a file named in writing_rules_known.json to satisfy this test: it may be locked by a published hash."

EMOJI = re.compile("[\U0001F000-\U0001FAFF\uFE0F\u231A\u231B\u23E9-\u23EC\u23F0\u23F3\u2614\u2615\u26A1\u2705\u2728\u274C\u274E\u2753-\u2755\u2757\u2795-\u2797\u2B50\u2B55]")
HOME_PATH = re.compile(r"(?<![\w.])/(?:Users|home)/(?!user\b|you\b|name\b|username\b)[a-z][\w-]*/")
# EMOJI.md allows a limited set here.
GAME = ("games/", "gamma/game/")


def _files(*patterns, at_least):
    names = subprocess.run(["git", "ls-files", "-z", "--", *patterns], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    files = [name for name in names if name and (ROOT / name).is_file()]
    # CI checks out only part of the repository; a short list must not pass as a clean one.
    assert len(files) >= at_least, f"only {len(files)} files are checked out"
    return files


def _matching(files, pattern):
    return [name for name in files if pattern.search((ROOT / name).read_text(encoding="utf-8", errors="replace"))]


def test_no_new_file_has_an_emoji():
    assert EMOJI.search("done \u2705") and not EMOJI.search("\u2713 \u2192 \u25cf")
    files = [name for name in _files("*.md", "*.py", "*.js", "*.mjs", "*.sh", at_least=1000) if not name.startswith(GAME)]
    assert sorted(set(_matching(files, EMOJI)) - set(KNOWN["emoji"])) == [], ADVICE


def test_no_new_readme_has_a_machine_path():
    assert HOME_PATH.search("cd /Users/ada/gamma") and not HOME_PATH.search("cd docs/home/ada")
    files = _files("README.md", "**/README.md", at_least=100)
    assert sorted(set(_matching(files, HOME_PATH)) - set(KNOWN["machinePaths"])) == [], ADVICE


def test_mandate_2038_has_no_framework():
    for name in _files("apps/mandate-2038/package.json", at_least=1):
        package = json.loads((ROOT / name).read_text(encoding="utf-8"))
        assert not package.get("dependencies"), f"{name}: the guide asks for browser-native JavaScript unless the user chooses a framework"
