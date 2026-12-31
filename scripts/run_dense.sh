#!/usr/bin/env bash
# Dense COLMAP reconstruction: a detailed point cloud from the sparse model's camera poses.
#
# Usage: scripts/run_dense.sh <folder already processed by run_sparse.sh>
set -euo pipefail

if [[ ! -d "${1:-}/sparse/0" ]]; then
    echo "Usage: $0 <folder with images/ and sparse/0/>" >&2
    exit 1
fi
work=$(realpath "$1")

if [[ -e "$work/dense" ]]; then
    echo "$work/dense already exists; delete it to redo the dense reconstruction" >&2
    exit 1
fi
mkdir "$work/dense"

# Run one COLMAP command on the GPU, as the current user, with $work visible as /work.
colmap() {
    echo "=== $1"
    docker run --rm --gpus all --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$work":/work \
        colmap/colmap:20261109.9263 colmap "$@"
}

# 1. Remove the lens distortion, because the next step assumes straight lines stay straight.
time colmap image_undistorter \
    --image_path /work/images \
    --input_path /work/sparse/0 \
    --output_path /work/dense \
    --output_type COLMAP

# 2. Estimate the depth of every pixel in every photo by comparing it with overlapping photos.
#    window_step 2 compares every second pixel of a patch: 2.5x faster on an RTX 3090.
time colmap patch_match_stereo \
    --workspace_path /work/dense \
    --PatchMatchStereo.window_step 2 \
    --PatchMatchStereo.geom_consistency 1

# 3. Merge the depth maps into one cloud, keeping points that several photos agree on.
time colmap stereo_fusion \
    --workspace_path /work/dense \
    --input_type geometric \
    --output_path /work/dense/fused.ply
