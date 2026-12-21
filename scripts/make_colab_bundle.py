"""Zip the code the Colab notebooks need into faceskin_colab.zip.

    python scripts/make_colab_bundle.py

Upload the zip to the folder "FaceSkin" in your Google Drive. It contains no
photos, datasets or personal data.

    python scripts/make_colab_bundle.py --stage C:/Users/<you>/FaceSkin_Colab_Upload

also copies the zip and both notebooks into one folder, so everything to upload is in one place.
"""
import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ["config.py", "modules/*.py", "training/*.py", "data/acne_label_map.json",
           "models/face_detection/yunet_2023mar.onnx",
           "evaluation/acne/test_predictions.csv"]   # V1 answers, for the one paired final comparison


def main(output: Path = ROOT / "faceskin_colab.zip") -> Path:
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for pattern in INCLUDE:
            files = sorted(ROOT.glob(pattern))
            if not files:
                raise SystemExit(f"Missing: {pattern}. Run scripts/download_models.py first.")
            for path in files:
                archive.write(path, path.relative_to(ROOT).as_posix())
    print(f"wrote {output} ({output.stat().st_size / 1024:.0f} KB)")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", type=Path, help="folder to collect the upload files in")
    options = parser.parse_args()
    bundle = main()
    if options.stage:
        options.stage.mkdir(parents=True, exist_ok=True)
        shutil.copy(bundle, options.stage / bundle.name)
        for notebook in sorted((ROOT / "training").glob("*.ipynb")):
            shutil.copy(notebook, options.stage / notebook.name)
        print("upload folder:", options.stage, sorted(p.name for p in options.stage.iterdir()))
