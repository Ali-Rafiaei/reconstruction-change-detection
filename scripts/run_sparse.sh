#!/usr/bin/env bash
# Sparse COLMAP reconstruction: camera poses and a first set of 3D points.
#
# Usage: scripts/run_sparse.sh <folder made by select_keyframes.py> [sift|lightglue]
#
# sift (the default) is COLMAP's classic matching; lightglue uses the SuperPoint and LightGlue
# networks. Everything after the matching is the same for both.
set -euo pipefail

matcher=${2:-sift}
if [[ ! -f "${1:-}/camera_params.txt" || ! "$matcher" =~ ^(sift|lightglue)$ ]]; then
    echo "Usage: $0 <folder with images/ and camera_params.txt> [sift|lightglue]" >&2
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

# 1. Find distinctive points in every image and match them between every pair of images.
#    All images share one camera with known intrinsics.
# 2. Keep only the matches that fit the geometry of two views.
if [[ "$matcher" == sift ]]; then
    time colmap feature_extractor \
        --database_path /work/database.db \
        --image_path /work/images \
        --ImageReader.single_camera 1 \
        --ImageReader.camera_model OPENCV \
        --ImageReader.camera_params "$(cat "$work/camera_params.txt")"
    # This command does the matching and the geometry check together.
    time colmap exhaustive_matcher \
        --database_path /work/database.db
else
    time uv run --script "$(dirname "$0")/match_lightglue.py" "$work"
    time colmap geometric_verifier \
        --database_path /work/database.db
fi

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
