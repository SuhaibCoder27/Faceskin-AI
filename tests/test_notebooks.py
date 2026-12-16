"""All notebooks must be valid JSON with compilable code cells, and the V2 notebook must not touch V1 or the test set."""
import json

import config
import pytest

NOTEBOOKS = sorted((config.BASE_DIR / "training").glob("*.ipynb"))


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_notebook_code_compiles(path):
    nb = json.loads(path.read_text(encoding="utf-8"))
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), path.name, "exec")


def test_v2_notebook_is_separate_and_gated():
    text = (config.BASE_DIR / "training" / "FaceSkin_Acne_V2_Training.ipynb").read_text(encoding="utf-8")
    assert "models/acne" not in text and 'arrays"]["test"' not in text
    assert "acne_v2_candidate" in text and "independent test set" in text


def test_skin_type_notebook_has_no_placeholder():
    text = (config.BASE_DIR / "training" / "FaceSkin_Skin_Type_Training.ipynb").read_text(encoding="utf-8")
    assert "EDIT ME" not in text.replace('assert \\"EDIT ME\\" not in DATASET_NAME', "")
