"""Run every example offline and print what it prints.

    python run_all.py            # all 90
    python run_all.py 28 63      # chapters 28 and 63 only
"""
import importlib
import pathlib
import sys

HERE = pathlib.Path(__file__).parent


def modules(only=()):
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    names = sorted(p.stem for p in HERE.glob("ch[0-9][0-9]_*.py"))
    return [importlib.import_module(n) for n in names if not only or int(n[2:4]) in only]


def main(only=(), out=print):
    found = modules(only)
    missing = sorted(set(only) - {int(module.__name__[2:4]) for module in found})
    if missing:
        raise SystemExit(f"no example for chapter(s) {missing}: the book has 1-90")
    for module in found:
        out(module.__doc__.splitlines()[0])
        for line in module.demo():
            out("  " + line)


if __name__ == "__main__":
    if not all(argument.isdigit() for argument in sys.argv[1:]):
        raise SystemExit(__doc__)
    main({int(argument) for argument in sys.argv[1:]})
