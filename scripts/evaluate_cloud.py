# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib", "numpy", "plyfile", "scipy"]
# ///
"""Compare the dense COLMAP cloud with the EuRoC laser scan.

The cloud is placed with the alignment found from the camera path. It is never fitted to the scan,
so the scan stays an independent check.

Usage: uv run --script scripts/evaluate_cloud.py <fused.ply> <laser data.ply>
           <trajectory results JSON> [--output <results JSON>] [--figure <PNG>]
"""

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
from plyfile import PlyData
from scipy.spatial import cKDTree

matplotlib.use("Agg")
import matplotlib.pyplot as plt

VOXEL = 0.02  # metres
THRESHOLDS_CM = (2, 5, 10)


def load_points(path: Path) -> np.ndarray:
    vertices = PlyData.read(path)["vertex"]
    return np.column_stack([vertices["x"], vertices["y"], vertices["z"]]).astype(np.float64)


def thin_out(points: np.ndarray) -> np.ndarray:
    """Keep one point per 2 cm cube, so densely sampled surfaces don't dominate the result."""
    cubes = np.floor(points / VOXEL).astype(np.int64)
    _, first = np.unique(cubes, axis=0, return_index=True)
    return points[first]


def distances_cm(points: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Distance from every point to its nearest neighbour in the target cloud."""
    return cKDTree(target).query(points, workers=-1)[0] * 100


def summarise(name: str, distances: np.ndarray) -> dict:
    within = {
        f"within_{t}cm_percent": round(100 * np.mean(distances <= t), 1) for t in THRESHOLDS_CM
    }
    median = round(float(np.median(distances)), 2)
    shares = ", ".join(f"{within[f'within_{t}cm_percent']}% within {t} cm" for t in THRESHOLDS_CM)
    print(f"  {name}: median {median} cm, {shares}")
    return {"median_cm": median} | within


def draw(points: np.ndarray, distances: np.ndarray, laser: np.ndarray, path: Path) -> None:
    """Draw both clouds from above, without the ceiling."""
    low, high = np.percentile(laser, [1, 99], axis=0)
    figure, axes = plt.subplots(
        1, 2, figsize=(14, 7), sharex=True, sharey=True, layout="constrained"
    )
    below = laser[laser[:, 2] < 2.5]
    axes[0].scatter(
        below[:, 0],
        below[:, 1],
        s=0.1,
        c=below[:, 2],
        cmap="viridis",
        vmin=0,
        vmax=2.5,
        rasterized=True,
    )
    axes[0].set_title("Laser scan (colour = height)")
    keep = points[:, 2] < 2.5
    dots = axes[1].scatter(
        points[keep, 0], points[keep, 1], s=0.1, c=distances[keep], cmap="magma_r", vmin=0, vmax=10
    )
    axes[1].set_title("Our reconstruction (colour = distance to the laser scan)")
    figure.colorbar(dots, ax=axes[1], label="cm", shrink=0.7)
    for axis in axes:
        axis.set(xlim=(low[0] - 0.5, high[0] + 0.5), ylim=(low[1] - 0.5, high[1] + 0.5))
        axis.set(aspect="equal", xlabel="x (m)", ylabel="y (m)")
    figure.savefig(path, dpi=110)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare a dense cloud with the laser scan.")
    parser.add_argument("cloud", type=Path)
    parser.add_argument("laser", type=Path)
    parser.add_argument("trajectory", type=Path, help="JSON written by evaluate_trajectory.py")
    parser.add_argument("--output", type=Path, help="save the results as JSON")
    parser.add_argument("--figure", type=Path, help="save a picture of the last comparison")
    args = parser.parse_args()

    cloud = load_points(args.cloud)
    laser = thin_out(load_points(args.laser))
    print(f"Dense cloud: {len(cloud):,} points")
    results = {"dense_points": len(cloud), "aligned_with": {}}

    for name, truth in json.loads(args.trajectory.read_text())["ground_truth"].items():
        alignment = truth["alignment"]
        rotation = np.array(alignment["rotation"])
        placed = alignment["scale"] * cloud @ rotation.T + np.array(alignment["translation"])
        placed = thin_out(placed)
        print(f"Aligned with {name}:")
        # Accuracy: is what we built really there? Completeness: how much of the room did we build?
        to_laser = distances_cm(placed, laser)
        results["aligned_with"][name] = {
            "accuracy": summarise("accuracy", to_laser),
            "completeness": summarise("completeness", distances_cm(laser, placed)),
        }

    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n")
    if args.figure:
        draw(placed, to_laser, laser, args.figure)


if __name__ == "__main__":
    main()
