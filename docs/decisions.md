# Decisions

One entry per choice, and why.

## 2026-12-29: Use EuRoC MAV as the main benchmark

- **Licence:** the ETH Research Collection metadata says "In Copyright - Non-Commercial Use Permitted".
- **Why it fits:** this is an unpaid, non-commercial project.
- **Rule:** cite the dataset, and never commit its images, including in README figures.

## 2026-12-29: Separate CPU and GPU containers

- **CPU:** C++ code, tests and CI. GitHub's standard runners have no GPU, so a TensorRT image would only slow CI down.
- **GPU:** added when the TensorRT work starts.
- **Outside containers:** webcam capture runs on the host, and Python runs in a locked `uv` environment.

## 2026-12-29: Ubuntu 26.04 for the CPU image

- **Why:** its packages include OpenCV 4.10, which has the current ChArUco API, and Open3D 0.19 for C++. Nothing has to be compiled from source.
- **Rejected:** Ubuntu 24.04 has OpenCV 4.6, which lacks that API, and no Open3D C++ package.
