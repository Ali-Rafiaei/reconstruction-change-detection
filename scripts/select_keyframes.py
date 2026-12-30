# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml"]
# ///
"""Copy every Nth cam0 frame of a EuRoC sequence and write its intrinsics for COLMAP.

Usage: uv run --script scripts/select_keyframes.py <mav0 folder> <output folder> [--step 10]
"""

import argparse
import shutil
from pathlib import Path

import yaml


def colmap_camera_params(sensor: dict) -> str:
    """Return fx,fy,cx,cy,k1,k2,p1,p2: the order COLMAP's OPENCV camera model expects."""
    fx, fy, cx, cy = sensor["intrinsics"]
    k1, k2, p1, p2 = sensor["distortion_coefficients"]
    # EuRoC puts (0, 0) at the centre of the first pixel; COLMAP puts it at the pixel's corner.
    values = [fx, fy, cx + 0.5, cy + 0.5, k1, k2, p1, p2]
    return ",".join(str(value) for value in values)


def main() -> None:
    parser = argparse.ArgumentParser(description="Select keyframes from a EuRoC sequence.")
    parser.add_argument("mav0", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--step", type=int, default=10, help="keep one frame out of this many")
    args = parser.parse_args()
    if args.step < 1:
        parser.error("--step must be at least 1")

    # File names are timestamps in nanoseconds, so sorting by name sorts by time.
    frames = sorted((args.mav0 / "cam0" / "data").glob("*.png"))
    if not frames:
        parser.error(f"no cam0 images found in {args.mav0}")
    keyframes = frames[:: args.step]

    images = args.output / "images"
    if images.exists():
        parser.error(f"{images} already exists; delete it or choose another output folder")
    images.mkdir(parents=True)
    for frame in keyframes:
        shutil.copy(frame, images / frame.name)

    sensor = yaml.safe_load((args.mav0 / "cam0" / "sensor.yaml").read_text())
    (args.output / "camera_params.txt").write_text(colmap_camera_params(sensor) + "\n")

    print(f"Kept {len(keyframes)} of {len(frames)} frames in {images}")


if __name__ == "__main__":
    main()
