"""List English text literals in the Python modules that are not fully translated (static audit of the code)."""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from modules import i18n  # noqa: E402
from translation_coverage import fully  # noqa: E402

FILES = sorted((ROOT / "modules").glob("*.py")) + [ROOT / "app.py", ROOT / "accounts.py"]
SKIP = re.compile(r"^(SELECT|http|/|\.|%|<|#)|[_{}\\=]|\.py$|^\w+\(|^[a-z_]+$")


def literals():
    for path in FILES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = {id(n.body[0].value) for n in ast.walk(tree)
                      if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
                      and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        for node in ast.walk(tree):
            if id(node) in docstrings:
                continue
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = node.value.strip()
                if len(text) > 8 and " " in text and re.match(r"^[A-Z]", text) and not SKIP.search(text) and not text.startswith(("Run ", "Used ")):
                    yield path.name, node.lineno, text


def main():
    seen = {}
    for name, line, text in literals():
        seen.setdefault(text, (name, line))
    todo = [(f, l, t) for t, (f, l) in seen.items() if not fully(t, "ta")]
    print(len(seen), "literals;", len(todo), "not fully translated in Tamil")
    for f, l, t in sorted(todo):
        print(f"{f}:{l}: {t[:200]}")


if __name__ == "__main__":
    main()
