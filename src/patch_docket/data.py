"""Download and verify the public, CC BY 4.0 JIT change dataset.

Never commit raw parquet or author identifiers. The on-disk manifest records
the precise file hash and collection time for reproducibility.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

DATASET_ID = "amazeng-co/git-jit-defects"
REVISION = os.getenv("PATCH_DOCKET_DATASET_REVISION", "main")
SOURCE_URL = f"https://huggingface.co/datasets/{DATASET_ID}/resolve/{REVISION}/commits.parquet"
LICENSE = "CC-BY-4.0"
MAX_BYTES = 100 * 1024 * 1024


def download_dataset(destination: Path, url: str = SOURCE_URL,
                     expected_sha256: str | None = None) -> dict:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_suffix(destination.suffix + ".partial")
    digest = hashlib.sha256()
    size = 0
    # Never append to an interrupted earlier download: it would corrupt SHA256.
    temp.unlink(missing_ok=True)
    try:
        with requests.get(url, stream=True, timeout=(15, 120), allow_redirects=True) as response, temp.open("wb") as output:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("Download exceeds safety size limit")
                digest.update(chunk)
                output.write(chunk)
        if size < 1024:
            raise ValueError("Download is suspiciously small; no dataset saved")
        if expected_sha256 and digest.hexdigest().lower() != expected_sha256.lower():
            raise ValueError(
                "Source dataset SHA256 mismatch: training must not silently "
                "switch to a different historical corpus"
            )
        temp.replace(destination)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    manifest = {
        "dataset": DATASET_ID,
        "source_url": url,
        "license": LICENSE,
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "bytes": size,
        "sha256": digest.hexdigest(),
        "expected_sha256": expected_sha256,
        "notes": "SZZ weak labels; bug-inducing is not equivalent to CI failure or dependency impact.",
    }
    destination.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Acquire the labeled JIT dataset")
    parser.add_argument("--output", default="data/raw/commits.parquet", type=Path)
    parser.add_argument("--url", default=SOURCE_URL)
    parser.add_argument("--expected-sha256",
                        help="Fail rather than train if upstream dataset content changes")
    args = parser.parse_args(argv)
    print(json.dumps(download_dataset(args.output, args.url, args.expected_sha256), indent=2))


if __name__ == "__main__":
    main()
