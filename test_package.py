"""Rules that hold for every example module, checked mechanically.

    python -m pytest -q
"""
import ast
import io
import re
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

import run_all

HERE = Path(__file__).parent
FILES = sorted(HERE.glob("ch[0-9][0-9]_*.py"))
STDLIB = set(sys.stdlib_module_names)
NETWORK = {"socket", "urllib.request", "http.client", "http.server", "requests", "ssl",
           "ftplib", "smtplib"}
MUTABLE = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
MODEL_NAMES = re.compile(r"\b(gpt|claude|gemini|llama|mistral|sonnet|opus|haiku)\b", re.I)


def listing(path):
    found = re.findall(r"# --- listing: (ch\d\d)[^\n]*\n(.*?)\n# --- end", path.read_text(), re.S)
    assert len(found) == 1, f"{path.name}: exactly one listing region expected"
    return found[0]


def test_there_is_one_module_for_each_of_the_90_patterns():
    assert [int(f.name[2:4]) for f in FILES] == list(range(1, 91))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_module_rules(path):
    source = path.read_text()
    tree = ast.parse(source)
    number = int(path.name[2:4])
    assert ast.get_docstring(tree).startswith(f"Ch. {number}. ")
    tag, text = listing(path)
    assert tag == f"ch{number:02d}"
    assert max(map(len, text.splitlines())) <= 88, "a listing line is over 88 columns"
    assert max(map(len, source.splitlines())) <= 99, "a line is over 99 columns"
    assert 5 <= len(text.splitlines()) <= 60, "a listing is 5-60 lines"
    assert not MODEL_NAMES.search(source), "no model is named"
    for node in ast.walk(ast.parse(text)):
        assert not isinstance(node, ast.Assert), "a listing never guards with assert"
    for node in ast.walk(tree):
        names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                 else [node.module] if isinstance(node, ast.ImportFrom) else [])
        for name in names:
            root = name.split(".")[0]
            assert root in STDLIB or root == "common" or re.match(r"ch\d\d_", root), name
            assert name not in NETWORK, f"{name}: examples run offline"
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("time.sleep", "sleep"):
            raise AssertionError("no example sleeps: inject a clock")
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            assert not isinstance(node.value, MUTABLE), "no module-level mutable state"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_demo_is_text_and_reentrant(path):
    module = __import__(path.stem)
    first, second = module.demo(), module.demo()
    assert first and all(isinstance(line, str) for line in first)
    assert first == second, "demo() must give the same output on every call"


def _printed(only=()):
    out = io.StringIO()
    with redirect_stdout(out):
        run_all.main(only)
    return out.getvalue()


def test_output_matches_the_recorded_output():
    assert _printed() == (HERE / "demo_output.txt").read_text()


def test_output_is_the_same_under_python_dash_O():
    run = subprocess.run([sys.executable, "-O", "run_all.py"], cwd=HERE, check=True,
                         capture_output=True, text=True)
    assert run.stdout == (HERE / "demo_output.txt").read_text()


def test_chapters_3_to_8_are_the_listings_printed_in_the_book():
    book = HERE / "book_listings.py"
    if not book.exists():
        book = HERE.parent / "book_listings.py"
    assert book.exists(), "book_listings.py must exist next to or inside examples-90"
    regions = dict(re.findall(r"# --- listing: (ch\d\d)[^\n]*\n(.*?)\n# --- end",
                              book.read_text(), re.S))
    for path in FILES[2:8]:
        tag, text = listing(path)
        assert text.rstrip() == regions[tag].rstrip(), f"{path.name} differs from the book"


def test_the_runner_refuses_a_chapter_that_does_not_exist():
    with pytest.raises(SystemExit, match="91"):
        run_all.main({3, 91})
    run = subprocess.run([sys.executable, "run_all.py", "three"], cwd=HERE,
                         capture_output=True, text=True)
    assert run.returncode != 0 and "python run_all.py 28 63" in run.stderr
