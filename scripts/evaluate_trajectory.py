# /// script
# requires-python = ">=3.12"
# dependencies = ["evo==1.38.3", "numpy", "pycolmap", "pyyaml"]
# ///
"""Compare COLMAP's camera path with the EuRoC ground truth.

Usage: uv run --script scripts/evaluate_trajectory.py <mav0 folder> <COLMAP model folder>
           [--openvins <OpenVINS ground truth file>]

ETH's ground truth has inaccurate orientations for V1_01, so OpenVINS's recomputed version can be
given as a second reference.
"""

import argparse
import copy
from pathlib import Path

import numpy as np
import pycolmap
import yaml
from evo.core import metrics, sync
from evo.core.trajectory import PoseTrajectory3D
from evo.tools import file_interface

MAX_TIME_DIFFERENCE = 0.003  # seconds; ground truth has one pose every 0.005 s
RPE_DISTANCE = 1.0  # metres


def load_colmap_path(model: Path) -> PoseTrajectory3D:
    """Return the camera poses in COLMAP's own world and units."""
    images = sorted(pycolmap.Reconstruction(model).images.values(), key=lambda image: image.name)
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


def print_errors(name: str, truth: PoseTrajectory3D, estimate: PoseTrajectory3D) -> None:
    """Align the estimate to one ground truth and print its errors."""
    total = estimate.num_poses
    truth, estimate = sync.associate_trajectories(
        truth, copy.deepcopy(estimate), max_diff=MAX_TIME_DIFFERENCE
    )
    # Find the one rotation, translation and scale that best fit the estimate to the truth.
    _, _, scale = estimate.align(truth, correct_scale=True)
    print(f"{name}: compared {truth.num_poses} of {total} photos, 1 COLMAP unit = {scale:.4f} m")

    position = metrics.PoseRelation.translation_part
    angle = metrics.PoseRelation.rotation_angle_deg

    # ATE: how far each camera is from its true pose.
    for relation, unit, factor in [(position, "cm", 100), (angle, "deg", 1)]:
        ate = metrics.APE(relation)
        ate.process_data((truth, estimate))
        print_statistics("ATE", ate, unit, factor)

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
        print_statistics("RPE", rpe, unit, factor)


def print_statistics(name: str, metric: metrics.PE, unit: str, factor: float) -> None:
    values = {key: value * factor for key, value in metric.get_all_statistics().items()}
    print(
        f"  {name} ({unit}): RMSE {values['rmse']:.2f}, "
        f"median {values['median']:.2f}, max {values['max']:.2f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure COLMAP's trajectory error.")
    parser.add_argument("mav0", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--openvins", type=Path, help="OpenVINS ground truth file")
    args = parser.parse_args()

    estimate = load_colmap_path(args.model)

    eth = file_interface.read_euroc_csv_trajectory(
        args.mav0 / "state_groundtruth_estimate0" / "data.csv"
    )
    print_errors("ETH", body_to_camera(eth, args.mav0), estimate)

    if args.openvins:
        openvins = file_interface.read_tum_trajectory_file(args.openvins)
        print_errors("OpenVINS", body_to_camera(openvins, args.mav0), estimate)


if __name__ == "__main__":
    main()
