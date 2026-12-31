# /// script
# requires-python = ">=3.12"
# dependencies = ["evo==1.38.3", "numpy", "pycolmap", "pyyaml"]
# ///
"""Compare COLMAP's camera path with the EuRoC ground truth.

Usage: uv run --script scripts/evaluate_trajectory.py <mav0 folder> <COLMAP model folder>
           [--openvins <OpenVINS ground truth file>] [--output <results JSON>]

ETH's ground truth has inaccurate orientations for V1_01, so OpenVINS's recomputed version can be
given as a second reference.
"""

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import pycolmap
import yaml
from evo.core import metrics, sync
from evo.core.trajectory import PoseTrajectory3D
from evo.tools import file_interface

MAX_TIME_DIFFERENCE = 0.003  # seconds; ground truth has one pose every 0.005 s
RPE_DISTANCE = 1.0  # metres


def load_colmap_path(model: pycolmap.Reconstruction) -> PoseTrajectory3D:
    """Return the camera poses in COLMAP's own world and units."""
    images = sorted(model.images.values(), key=lambda image: image.name)
    # COLMAP stores world -> camera. Its inverse, camera -> world, holds the camera's position.
    poses = [np.vstack([im.cam_from_world().inverse().matrix(), [0, 0, 0, 1]]) for im in images]
    # File names are timestamps in nanoseconds.
    times = np.array([int(Path(image.name).stem) / 1e9 for image in images])
    return PoseTrajectory3D(poses_se3=poses, timestamps=times)


def body_to_camera(path: PoseTrajectory3D, mav0: Path) -> PoseTrajectory3D:
    """Turn poses of the drone's body into poses of cam0."""
    sensor = yaml.safe_load((mav0 / "cam0" / "sensor.yaml").read_text())
    T_BS = np.array(sensor["T_BS"]["data"]).reshape(4, 4)
    # world_T_camera = world_T_body * body_T_camera
    path.transform(T_BS, right_mul=True)
    return path


def measure_errors(name: str, truth: PoseTrajectory3D, estimate: PoseTrajectory3D) -> dict:
    """Align the estimate to one ground truth, then print and return its errors."""
    total = estimate.num_poses
    truth, estimate = sync.associate_trajectories(
        truth, copy.deepcopy(estimate), max_diff=MAX_TIME_DIFFERENCE
    )
    # Find the one rotation, translation and scale that best fit the estimate to the truth.
    rotation, translation, scale = estimate.align(truth, correct_scale=True)
    print(f"{name}: compared {truth.num_poses} of {total} photos, 1 COLMAP unit = {scale:.4f} m")

    results = {
        "photos_compared": truth.num_poses,
        # metres = scale * rotation * colmap + translation
        "alignment": {
            "scale": float(scale),
            "rotation": rotation.tolist(),
            "translation": translation.tolist(),
        },
    }

    position = metrics.PoseRelation.translation_part
    angle = metrics.PoseRelation.rotation_angle_deg

    # ATE: how far each camera is from its true pose.
    for relation, unit, factor in [(position, "cm", 100), (angle, "deg", 1)]:
        ate = metrics.APE(relation)
        ate.process_data((truth, estimate))
        results[f"ate_{unit}"] = summarise("ATE", ate, unit, factor)

    # RPE: how wrong the motion is between two cameras about 1 m of flight apart.
    for relation, unit, factor in [(position, "cm", 100), (angle, "deg", 1)]:
        rpe = metrics.RPE(
            relation,
            delta=RPE_DISTANCE,
            delta_unit=metrics.Unit.meters,
            all_pairs=True,
            pairs_from_reference=True,
        )
        rpe.process_data((truth, estimate))
        results[f"rpe_{unit}"] = summarise("RPE", rpe, unit, factor)

    return results


def summarise(name: str, metric: metrics.PE, unit: str, factor: float) -> dict:
    """Print and return the main statistics of one metric."""
    statistics = metric.get_all_statistics()
    values = {key: round(statistics[key] * factor, 3) for key in ("rmse", "median", "max")}
    print(f"  {name} ({unit}): " + ", ".join(f"{k} {v:.2f}" for k, v in values.items()))
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure COLMAP's trajectory error.")
    parser.add_argument("mav0", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--openvins", type=Path, help="OpenVINS ground truth file")
    parser.add_argument("--output", type=Path, help="save the results as JSON")
    args = parser.parse_args()

    model = pycolmap.Reconstruction(args.model)
    estimate = load_colmap_path(model)
    results = {
        "photos_placed": model.num_reg_images(),
        "sparse_points": model.num_points3D(),
        "reprojection_error_px": round(model.compute_mean_reprojection_error(), 3),
        "ground_truth": {},
    }

    eth = file_interface.read_euroc_csv_trajectory(
        args.mav0 / "state_groundtruth_estimate0" / "data.csv"
    )
    truths = {"ETH": eth}
    if args.openvins:
        truths["OpenVINS"] = file_interface.read_tum_trajectory_file(args.openvins)

    for name, truth in truths.items():
        truth = body_to_camera(truth, args.mav0)
        results["ground_truth"][name] = measure_errors(name, truth, estimate)

    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
