from pathlib import Path
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
DATA = ROOT / "data"
REPORT = ROOT / "reports"


def write(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf8",
    )


def read(path):
    return json.loads(path.read_text(encoding="utf8"))
