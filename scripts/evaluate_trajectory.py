# /// script
# requires-python = ">=3.12"
# dependencies = ["evo==1.38.3", "numpy", "pycolmap", "pyyaml"]
# ///
"""Compare COLMAP's camera path with the EuRoC ground truth.

Usage: uv run --script scripts/evaluate_trajectory.py <mav0 folder> <COLMAP model folder>
"""

import argparse
from pathlib import Path

import numpy as np
import pycolmap
import yaml
from evo.core import metrics, sync
from evo.core.trajectory import PoseTrajectory3D
from evo.tools import file_interface

MAX_TIME_DIFFERENCE = 0.003  # seconds; ground truth has one pose every 0.005 s


def load_colmap_path(model: Path) -> PoseTrajectory3D:
    """Return the camera poses in COLMAP's own world and units."""
    images = sorted(pycolmap.Reconstruction(model).images.values(), key=lambda image: image.name)
    # COLMAP stores world -> camera. Its inverse, camera -> world, holds the camera's position.
    poses = [np.vstack([im.cam_from_world().inverse().matrix(), [0, 0, 0, 1]]) for im in images]
    # File names are timestamps in nanoseconds.
    times = np.array([int(Path(image.name).stem) / 1e9 for image in images])
    return PoseTrajectory3D(poses_se3=poses, timestamps=times)


def load_ground_truth_path(mav0: Path) -> PoseTrajectory3D:
    """Return the true cam0 poses in metres."""
    path = file_interface.read_euroc_csv_trajectory(
        mav0 / "state_groundtruth_estimate0" / "data.csv"
    )
    sensor = yaml.safe_load((mav0 / "cam0" / "sensor.yaml").read_text())
    T_BS = np.array(sensor["T_BS"]["data"]).reshape(4, 4)
    # The ground truth follows the drone's body: world_T_camera = world_T_body * body_T_camera.
    path.transform(T_BS, right_mul=True)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure COLMAP's trajectory error.")
    parser.add_argument("mav0", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()

    estimate = load_colmap_path(args.model)
    total = estimate.num_poses
    truth, estimate = sync.associate_trajectories(
        load_ground_truth_path(args.mav0), estimate, max_diff=MAX_TIME_DIFFERENCE
    )

    # Find the one rotation, translation and scale that best fit the estimate to the truth.
    _, _, scale = estimate.align(truth, correct_scale=True)

    ate = metrics.APE(metrics.PoseRelation.translation_part)
    ate.process_data((truth, estimate))
    error = ate.get_all_statistics()

    print(f"Compared {truth.num_poses} of {total} photos (the rest have no ground truth)")
    print(f"Scale: 1 COLMAP unit = {scale:.4f} m")
    print(
        f"ATE: RMSE {error['rmse'] * 100:.2f} cm, "
        f"median {error['median'] * 100:.2f} cm, max {error['max'] * 100:.2f} cm"
    )


if __name__ == "__main__":
    main()
