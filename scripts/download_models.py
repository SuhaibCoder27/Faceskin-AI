"""Download the small pre-trained face models and the frontend libraries.

Run once:  python scripts/download_models.py
Everything is free. After this the application works without internet.
"""
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

CDN = "https://cdn.jsdelivr.net/npm"
VENDOR = config.BASE_DIR / "static" / "vendor"

FILES = {
    # OpenCV Zoo YuNet face detector (MIT licence)
    config.YUNET_MODEL:
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
        "face_detection_yunet/face_detection_yunet_2023mar.onnx",
    # MediaPipe Face Landmarker (Apache 2.0)
    config.LANDMARK_MODEL:
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
        "face_landmarker/float16/1/face_landmarker.task",
    VENDOR / "bootstrap.min.css": f"{CDN}/bootstrap@5.3.3/dist/css/bootstrap.min.css",
    VENDOR / "bootstrap.bundle.min.js": f"{CDN}/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
    VENDOR / "bootstrap-icons.min.css": f"{CDN}/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css",
    VENDOR / "fonts" / "bootstrap-icons.woff2": f"{CDN}/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff2",
    VENDOR / "fonts" / "bootstrap-icons.woff": f"{CDN}/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff",
    VENDOR / "chart.umd.js": f"{CDN}/chart.js@4.4.6/dist/chart.umd.js",
}


def download(path: Path, url: str) -> bool:
    if path.exists() and path.stat().st_size > 1000:
        print(f"ok       {path.name} (already present)")
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "faceskin-setup"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        path.write_bytes(data)
    except OSError as error:
        print(f"FAILED   {path.name}: {error}")
        return False
    print(f"saved    {path.name} ({len(data) / 1024:.0f} KB)")
    return True


if __name__ == "__main__":
    results = [download(path, url) for path, url in FILES.items()]
    sys.exit(0 if all(results) else 1)
