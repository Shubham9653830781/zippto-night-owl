"""Download and unzip the Zippto Night Owl dataset into data/raw/.

The raw data is not committed to the repo; run this once before run_pipeline.py.
The organisers moved the dataset during Round 2 (v1.1 adds only questions.md and a README;
the data files are byte-for-byte the same as v1), so we try the current link first.
If a local zip is given (ZIPPTO_ZIP=path/to/zip), it is used instead of downloading.
"""
import io
import os
import urllib.request
import zipfile
from pathlib import Path

URLS = [
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip",  # current (v1.1)
    "https://github.com/neeraj0786/aiopen-r2-datasets/releases/download/v1/zippto_night_owl_v1.zip",  # original v1
]
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
EXPECTED = {"orders.csv", "customers.csv", "stores.csv", "riders.csv", "experiment_assignment.csv",
            "cost_sheet.json", "cost_rider_by_hour.csv"}


def fetch() -> bytes:
    local = os.environ.get("ZIPPTO_ZIP")
    if local:
        print(f"using local zip {local}")
        return Path(local).read_bytes()
    errors = []
    for url in URLS:
        try:
            print(f"downloading {url}")
            with urllib.request.urlopen(url, timeout=120) as resp:
                return resp.read()
        except Exception as exc:  # try the next source
            errors.append(f"{url}: {exc}")
    raise RuntimeError("could not download the dataset:\n" + "\n".join(errors))


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(fetch())) as zf:
        zf.extractall(RAW_DIR)
    found = {p.name for p in RAW_DIR.iterdir()}
    missing = EXPECTED - found
    if missing:
        raise RuntimeError(f"dataset is missing files: {sorted(missing)}")
    print("files:", sorted(found))


if __name__ == "__main__":
    main()
