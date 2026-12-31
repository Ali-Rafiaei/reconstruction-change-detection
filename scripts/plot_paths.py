# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib", "numpy", "pycolmap", "pyyaml", "scipy"]
# ///
"""Draw the camera path found by each method on the small photo set over the true path.

Usage: uv run --script scripts/plot_paths.py <mav0 folder> <small photo set folder> <output PNG>

It expects <folder>/sparse, <folder>/vggt and <folder>_lightglue/sparse to exist.
"""

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pycolmap
import yaml
from scipy.spatial.transform import Rotation

matplotlib.use("Agg")
import matplotlib.pyplot as plt

SURFACE, INK, MUTED, TRUTH = "#fcfcfb", "#0b0b0b", "#52514e", "#b5b4ae"
COLOURS = ("#2a78d6", "#eb6834")  # first and second separate model


def load_truth(mav0: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return timestamps in nanoseconds and true cam0 positions in metres."""
    file = mav0 / "state_groundtruth_estimate0" / "data.csv"
    times = np.loadtxt(file, delimiter=",", usecols=0, dtype=np.int64)
    values = np.loadtxt(file, delimiter=",", usecols=range(1, 8))
    T_BS = np.array(yaml.safe_load((mav0 / "cam0" / "sensor.yaml").read_text())["T_BS"]["data"])
    offset = T_BS.reshape(4, 4)[:3, 3]
    rotations = Rotation.from_quat(values[:, 3:7], scalar_first=True)
    return times, values[:, :3] + rotations.apply(offset)


def align(points: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Move, rotate and scale the points to fit the target (Umeyama's method)."""
    a, b = points - points.mean(0), target - target.mean(0)
    U, D, Vt = np.linalg.svd(b.T @ a / len(a))
    S = np.diag([1, 1, np.linalg.det(U @ Vt)])
    scale = np.trace(np.diag(D) @ S) / a.var(0).sum()
    return scale * a @ (U @ S @ Vt).T + target.mean(0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw camera paths over the true path.")
    parser.add_argument("mav0", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    times, truth = load_truth(args.mav0)
    total = len(list((args.work / "images").glob("*.png")))
    learned = args.work.with_name(args.work.name + "_lightglue")
    methods = {
        "SIFT + COLMAP": args.work / "sparse",
        "SuperPoint + LightGlue + COLMAP": learned / "sparse",
        "VGGT (one network)": args.work / "vggt",
    }

    plt.rcParams.update({"font.family": "sans-serif", "text.color": INK, "axes.labelcolor": MUTED})
    figure, axes = plt.subplots(
        1, 3, figsize=(13, 5.6), sharex=True, sharey=True, layout="constrained", facecolor=SURFACE
    )
    for axis, (name, folder) in zip(axes, methods.items(), strict=True):
        axis.plot(truth[:, 0], truth[:, 1], color=TRUTH, linewidth=4, label="True path")
        models = [pycolmap.Reconstruction(path) for path in sorted(folder.glob("[0-9]*"))]
        models.sort(key=lambda model: -model.num_reg_images())
        errors = []
        for index, model in enumerate(models):
            images = sorted(model.images.values(), key=lambda image: image.name)
            stamps = np.array([int(Path(image.name).stem) for image in images])
            nearest = np.abs(times[None] - stamps[:, None]).argmin(axis=1)
            known = np.abs(times[nearest] - stamps) < 3_000_000
            target = truth[nearest[known]]
            centres = np.array([image.projection_center() for image in images])[known]
            placed = align(centres, target)
            errors.append(100 * np.sqrt(np.mean(np.sum((placed - target) ** 2, axis=1))))
            label = "Found path" if len(models) == 1 else f"Model {index + 1} ({len(images)})"
            axis.plot(
                *placed[:, :2].T, "o", color=COLOURS[index], markersize=6.5,
                markeredgecolor=SURFACE, markeredgewidth=1, label=label,
            )  # fmt: skip
        if len(models) == 1:
            note = f"{models[0].num_reg_images()} of {total} photos, error {errors[0]:.1f} cm"
        else:
            placed_once = {image.name for model in models for image in model.images.values()}
            note = f"{len(placed_once)} of {total} photos, split into {len(models)} separate models"
        axis.set_title(f"{name}\n", loc="left", fontsize=12, fontweight="bold")
        axis.text(0, 1.02, note, transform=axis.transAxes, color=MUTED, fontsize=10.5)
        axis.set(aspect="equal", xlabel="x (m)", facecolor=SURFACE)
        axis.grid(color="#e8e7e3", linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=MUTED, length=0)
        axis.spines[:].set_visible(False)
        axis.legend(
            loc="upper center", bbox_to_anchor=(0.5, -0.12), ncols=3, frameon=False, columnspacing=1
        )
    axes[0].set_ylabel("y (m)")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.output, dpi=130, facecolor=SURFACE)


if __name__ == "__main__":
    main()
