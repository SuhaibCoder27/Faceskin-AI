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


def test_e7_notebook_is_validation_only_never_exports_and_uses_existing_experiments():
    from training import acne_v2
    path = config.BASE_DIR / "training" / "FaceSkin_Acne_E7_Weighted_Ordinal.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert 'arrays"]["test"' not in code and "test_predictions" not in code and ".save(" not in code
    assert "models/acne" not in code and "acne_v2_candidate" not in code
    assert 'RESULTS = DRIVE / "acne_e7_experiments"' in code            # new folder; earlier records are not written to
    assert 'SEEDS = (42, 7, 123)' in code
    assert acne_v2.STAGES["e7"] == ["E0_baseline_V1_recipe", "E6_ordinal_severity", "E7_weighted_ordinal_severity"]
    for name in acne_v2.STAGES["e7"]:
        assert name in code and name in acne_v2.EXPERIMENTS
