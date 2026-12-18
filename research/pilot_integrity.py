"""Verify the post-collection analysis version separately from the prospective input lock."""
from hashlib import sha256
from pathlib import Path
from research.pilot_design import read

MANIFEST = Path("evaluation/pilot_c/analysis_lock.json")


def verify_analysis():
    manifest = read(MANIFEST)
    for path, expected in manifest["files"].items():
        if sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Analysis version mismatch: {path}")
    return manifest


if __name__ == "__main__":
    print("Analysis files verified:", len(verify_analysis()["files"]))
