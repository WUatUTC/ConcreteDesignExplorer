"""Regression guard for distinct Streamlit shear pages and compatible entry point."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_shear_page_signature_accepts_mode():
    source = (ROOT / "pages" / "shear_workflows.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    fn = next(node for node in tree.body
              if isinstance(node, ast.FunctionDef) and node.name == "shear_page")
    names = [arg.arg for arg in fn.args.args]
    assert "mat" in names and "mode" in names


def test_navigation_imports_new_shear_workflows_module():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = [node for node in tree.body
               if isinstance(node, ast.ImportFrom) and node.module == "pages.shear_workflows"]
    assert len(imports) == 1
    assert "shear_page" in [alias.name for alias in imports[0].names]
    assert 'mode="analysis"' in source
    assert 'mode="design"' in source
