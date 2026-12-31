# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "numpy<2",
#     "opencv-python-headless",
#     "plyfile",
#     "pycolmap==4.2.1",
#     "torch",
#     "torchvision",
#     "vggt",
# ]
#
# [tool.uv.sources]
# vggt = { git = "https://github.com/facebookresearch/vggt", rev = "a288dd0f14786c93483e45524328726ab7b1b4ce" }
# ///
"""Predict camera poses and a point cloud with VGGT, one neural network and no optimisation.

The camera poses are saved as a COLMAP model, so evaluate_trajectory.py can score them.

Usage: uv run --script scripts/run_vggt.py <folder made by select_keyframes.py>
"""

import argparse
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import pycolmap
import torch
from plyfile import PlyData, PlyElement
from vggt.models.vggt import VGGT
from vggt.utils.geometry import unproject_depth_map_to_point_map
from vggt.utils.load_fn import load_and_preprocess_images
from vggt.utils.pose_enc import pose_encoding_to_extri_intri

WEIGHTS_REVISION = "860abec7937da0a4c03c41d3c269c366e82abdf9"


def undistort(paths: list[Path], camera_params: str, output: Path) -> list[str]:
    """Save copies without lens distortion, because VGGT assumes an ideal pinhole camera."""
    fx, fy, cx, cy, *distortion = [float(value) for value in camera_params.split(",")]
    # Back to OpenCV's convention, where (0, 0) is the centre of the first pixel.
    K = np.array([[fx, 0, cx - 0.5], [0, fy, cy - 0.5], [0, 0, 1]])
    saved = []
    for path in paths:
        image = cv2.imread(str(path))
        size = (image.shape[1], image.shape[0])
        cropped_K, _ = cv2.getOptimalNewCameraMatrix(K, np.array(distortion), size, alpha=0)
        # OpenCV may stretch the image. Use the larger focal length for both directions instead.
        cropped_K[0, 0] = cropped_K[1, 1] = max(cropped_K[0, 0], cropped_K[1, 1])
        cv2.imwrite(
            str(output / path.name), cv2.undistort(image, K, np.array(distortion), None, cropped_K)
        )
        saved.append(str(output / path.name))
    return saved


def save_poses(
    names: list[str], poses: np.ndarray, K: np.ndarray, size: tuple, output: Path
) -> None:
    """Write the poses (world -> camera) as a COLMAP model without 3D points."""
    model = pycolmap.Reconstruction()
    width, height = size
    for index, (name, pose, k) in enumerate(zip(names, poses, K, strict=True), start=1):
        params = [k[0, 0], k[1, 1], k[0, 2], k[1, 2]]
        model.add_camera_with_trivial_rig(
            pycolmap.Camera(
                camera_id=index, model="PINHOLE", width=width, height=height, params=params
            )
        )
        model.add_image_with_trivial_frame(
            pycolmap.Image(name=name, camera_id=index, image_id=index),
            pycolmap.Rigid3d(pose.astype(np.float64)),
        )
    output.mkdir(parents=True)
    model.write(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconstruct a photo set with VGGT.")
    parser.add_argument("work", type=Path)
    parser.add_argument(
        "--drop-percent", type=float, default=50, help="drop this share of the least certain points"
    )
    args = parser.parse_args()

    output = args.work / "vggt"
    if output.exists():
        parser.error(f"{output} already exists; delete it to redo the reconstruction")
    paths = sorted((args.work / "images").glob("*.png"))
    if not paths:
        parser.error(f"no images found in {args.work / 'images'}")

    with tempfile.TemporaryDirectory() as folder:
        params = (args.work / "camera_params.txt").read_text()
        images = load_and_preprocess_images(undistort(paths, params, Path(folder))).to("cuda")

    model = VGGT.from_pretrained("facebook/VGGT-1B", revision=WEIGHTS_REVISION).to("cuda").eval()
    torch.cuda.synchronize()
    start = time.perf_counter()
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        tokens, patch_start = model.aggregator(images[None])
        with torch.autocast("cuda", enabled=False):
            pose_encoding = model.camera_head(tokens)[-1]
            depth, confidence = model.depth_head(tokens, images[None], patch_start)
    torch.cuda.synchronize()
    seconds = time.perf_counter() - start
    memory = torch.cuda.max_memory_allocated() / 1e9
    print(f"{len(paths)} photos in {seconds:.1f} s, peak GPU memory {memory:.1f} GB")

    height, width = images.shape[-2:]
    poses, K = pose_encoding_to_extri_intri(pose_encoding.float(), (height, width))
    poses, K = poses[0].cpu().numpy(), K[0].cpu().numpy()
    save_poses([path.name for path in paths], poses, K, (width, height), output / "0")

    points = unproject_depth_map_to_point_map(depth[0].float().cpu().numpy(), poses, K)
    confidence = confidence[0].float().cpu().numpy()
    points = points[confidence >= np.percentile(confidence, args.drop_percent)].astype(np.float32)
    vertices = np.array([tuple(p) for p in points], dtype=[("x", "f4"), ("y", "f4"), ("z", "f4")])
    PlyData([PlyElement.describe(vertices, "vertex")]).write(output / "cloud.ply")


if __name__ == "__main__":
    main()
