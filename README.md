# Reconstruction change detection

When two 3D surveys of the same place disagree, did something really move, or is it reconstruction error?

This project will build a metric 3D reconstruction pipeline, measure its error against ground truth, and use that error to separate real changes from noise.

**Status:** project skeleton. No results yet.

## Roadmap

- **v0.1:** camera calibration, and reconstruction accuracy against motion-capture and laser-scan ground truth
- **v0.2:** C++ point cloud registration and change detection
- **v0.3:** C++ TensorRT feature matcher, benchmarked on a Jetson

## Build and test

Needs Docker, Make and [uv](https://docs.astral.sh/uv/).

```
make image   # build the CPU container
make test    # run the C++ and Python tests
```

## Data

Datasets are not included in this repository. See [docs/decisions.md](docs/decisions.md).
