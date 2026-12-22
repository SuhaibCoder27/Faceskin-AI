"""Central settings for FaceSkin AI.

All paths are built from this file's folder, so the project can be moved
anywhere without editing code. Secrets come from environment variables.
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ---- Folders ----
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
DATASETS_DIR = BASE_DIR / "datasets"
INSTANCE_DIR = BASE_DIR / "instance"          # generated files (SQLite database)

YUNET_MODEL = MODELS_DIR / "face_detection" / "yunet_2023mar.onnx"
LANDMARK_MODEL = MODELS_DIR / "face_detection" / "face_landmarker.task"
SKIN_MODEL_DIR = MODELS_DIR / "skin_type"
ACNE_MODEL_DIR = MODELS_DIR / "acne"
ACNE_V2_DIR = MODELS_DIR / "experimental" / "acne_v2_candidate"   # experimental, never the default
FOOD_CSV = DATA_DIR / "food_data.csv"
GI_CSV = DATA_DIR / "gi_values.csv"       # optional, licensed GI values
FOOD_DB = INSTANCE_DIR / "faceskin.db"

# ---- Web application ----
SECRET_KEY = os.getenv("FACESKIN_SECRET_KEY") or secrets.token_hex(32)
DEBUG = os.getenv("FACESKIN_DEBUG", "0") == "1"
# Developer-only side-by-side check of the Acne V2 candidate. Off unless this is exactly "1".
# V2 never replaces V1 and never feeds the recommendations.
EXPERIMENTAL_ACNE_V2 = os.getenv("FACESKIN_EXPERIMENTAL_ACNE_V2", "0") == "1"
HOST = os.getenv("FACESKIN_HOST", "127.0.0.1")
PORT = int(os.getenv("FACESKIN_PORT", "5000"))

# ---- Upload safety ----
MAX_UPLOAD_MB = int(os.getenv("FACESKIN_MAX_UPLOAD_MB", "8"))
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_IMAGE_PIXELS = 40_000_000     # reject "decompression bomb" images
MAX_IMAGE_SIDE = 1280             # larger photos are scaled down

# ---- Privacy ----
SESSION_TTL_MINUTES = 30          # results are removed from memory after this
MAX_SESSIONS = 100

# ---- Image quality thresholds ----
# These were chosen for this prototype. They are not clinical standards and
# should be re-tuned after testing with more photos and skin tones.
FACE_SCORE_THRESHOLD = 0.80       # YuNet detector confidence
MIN_FACE_WIDTH = 180              # pixels
BLUR_THRESHOLD = 45.0             # variance of Laplacian on a 256 px face crop
DARK_MEAN = 45                    # mean grey level below this = too dark
DARK_P95 = 90                     # brightest 5% below this = under-exposed
BRIGHT_MEAN = 215
CLIPPED_FRACTION = 0.20           # share of pure-white pixels allowed
MAX_YAW_RATIO = 0.35              # how far the head may be turned

# ---- Model predictions ----
CONFIDENCE_THRESHOLD = 0.60       # below this the result is shown as "uncertain"
