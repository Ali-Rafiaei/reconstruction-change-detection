#!/usr/bin/env bash
# Reconstruct one EuRoC sequence and measure its errors. Finished steps are skipped.
#
# Usage: scripts/run_sequence.sh V1_01
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ $# -ne 1 ]]; then
    echo "Usage: $0 <sequence, for example V1_01>" >&2
    exit 1
fi
name=$1
found=(data/euroc/"$name"_*/mav0)
mav0=${found[0]}
if [[ ! -d "$mav0" ]]; then
    echo "No dataset found at data/euroc/${name}_*/mav0" >&2
    exit 1
fi
sequence=$(basename "$(dirname "$mav0")") # for example V1_01_easy
work=data/reconstruction/$name

[[ -d "$work/images" ]] || uv run --script scripts/select_keyframes.py "$mav0" "$work"
[[ -d "$work/sparse" ]] || scripts/run_sparse.sh "$work"
[[ -f "$work/dense/fused.ply" ]] || scripts/run_dense.sh "$work"

# OpenVINS's recomputed ground truth, pinned to one commit (see docs/decisions.md).
openvins=data/euroc/$sequence/openvins_groundtruth.txt
if [[ ! -f "$openvins" ]]; then
    commit=485d0dc4a421d9ff47aade93589a39c76a80a57d
    curl -fsSL -o "$openvins" \
        "https://raw.githubusercontent.com/rpng/open_vins/$commit/ov_data/euroc_mav/$sequence.txt"
fi

mkdir -p results
uv run --script scripts/evaluate_trajectory.py "$mav0" "$work/sparse/0" \
    --openvins "$openvins" --output "results/${name}_trajectory.json"
uv run --script scripts/evaluate_cloud.py "$work/dense/fused.ply" "$mav0/pointcloud0/data.ply" \
    "results/${name}_trajectory.json" \
    --output "results/${name}_cloud.json" --figure "$work/cloud_vs_laser.png"
