"""Download and unzip the Zippto Night Owl dataset into data/raw/.

The raw data is not committed to the repo; run this once before run_pipeline.py.
"""
import io
import urllib.request
import zipfile
from pathlib import Path

URL = "https://github.com/neeraj0786/aiopen-r2-datasets/releases/download/v1/zippto_night_owl_v1.zip"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"downloading {URL}")
    with urllib.request.urlopen(URL) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        zf.extractall(RAW_DIR)
    print("files:", sorted(p.name for p in RAW_DIR.iterdir()))


if __name__ == "__main__":
    main()
