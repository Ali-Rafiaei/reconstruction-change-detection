#!/usr/bin/env bash
# Sparse COLMAP reconstruction: camera poses and a first set of 3D points.
#
# Usage: scripts/run_sparse.sh <folder made by select_keyframes.py>
set -euo pipefail

if [[ ! -f "${1:-}/camera_params.txt" ]]; then
    echo "Usage: $0 <folder with images/ and camera_params.txt>" >&2
    exit 1
fi
work=$(realpath "$1")

if [[ -e "$work/database.db" || -e "$work/sparse" ]]; then
    echo "$work already has a reconstruction; delete database.db and sparse/ to redo it" >&2
    exit 1
fi
mkdir "$work/sparse"

# Run one COLMAP command on the GPU, as the current user, with $work visible as /work.
colmap() {
    echo "=== $1"
    docker run --rm --gpus all --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$work":/work \
        colmap/colmap:20261109.9263 colmap "$@"
}

# 1. Find SIFT features in every image. All images share one camera with known intrinsics.
time colmap feature_extractor \
    --database_path /work/database.db \
    --image_path /work/images \
    --ImageReader.single_camera 1 \
    --ImageReader.camera_model OPENCV \
    --ImageReader.camera_params "$(cat "$work/camera_params.txt")"

# 2. Match features between every pair of images, keeping only geometrically consistent matches.
time colmap exhaustive_matcher \
    --database_path /work/database.db

# 3. Solve for camera poses and 3D points. The intrinsics stay fixed.
time colmap mapper \
    --database_path /work/database.db \
    --image_path /work/images \
    --output_path /work/sparse \
    --Mapper.ba_refine_focal_length 0 \
    --Mapper.ba_refine_principal_point 0 \
    --Mapper.ba_refine_extra_params 0

# COLMAP writes one numbered folder per model; several mean it couldn't join all the images.
for model in "$work"/sparse/*/; do
    colmap model_analyzer --path "/work/sparse/$(basename "$model")"
done
