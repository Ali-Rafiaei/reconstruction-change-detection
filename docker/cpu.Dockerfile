# CPU image: builds and tests the C++ code, both locally and in CI.
FROM ubuntu:26.04

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      build-essential cmake ninja-build git ca-certificates \
      libopencv-dev libopen3d-dev libgtest-dev \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
