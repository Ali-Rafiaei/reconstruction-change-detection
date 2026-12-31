# Reconstruction change detection

When two 3D surveys of the same place disagree, did something really move, or is it reconstruction error?

To answer that, you first need to know how large the reconstruction error is. **Version 0.1 measures it:** it rebuilds a room in 3D from drone photos and checks the result against motion capture and a laser scan.

![Camera paths found by three methods on the difficult flight](docs/images/paths_v1_03.png)

*Every 40th photo of a fast drone flight. SIFT loses track and splits the flight, learned matching follows it to about 2 cm, and a single feed-forward network gets the shape right but drifts by 12 cm.*

## Results

**Accuracy on the easy flight (V1_01, 292 photos, SIFT + COLMAP)**

| | Result |
|---|---|
| Camera path error (ATE RMSE) | 3.4 cm against the original ground truth, 0.8 cm against a corrected one |
| Dense model to laser scan, median | 1.6 cm and 1.35 cm, with the same two references |
| Dense model within 5 cm of the scan | about 90% |
| Laser scan covered by the model | 37%. Nearly half of the scan is ceiling and upper wall the camera barely saw |

Two references, because the original ground truth has a known orientation error on this flight. [Why both are reported](docs/decisions.md).

**Three ways to find the cameras, on few photos**

| Flight | SIFT + COLMAP | SuperPoint + LightGlue + COLMAP | VGGT |
|---|---|---|---|
| Easy | 73 of 73, 0.95 cm | 73 of 73, **0.86 cm** | 73 of 73, 6.3 cm |
| Medium | split into two models | 43 of 43, **1.5 cm** | 43 of 43, 10.1 cm |
| Difficult | 37 of 54, split into two models | 54 of 54, **2.1 cm** | 54 of 54, 11.7 cm |

With four times as many photos, SIFT is as accurate as learned matching and only loses 8 photos of the difficult flight. Full tables, repeated runs and limitations are in [docs/results.md](docs/results.md).

## Where it fails

- **Dark photos and blank walls** are where SIFT loses track, more than motion blur.
- **A wrong model can look fine.** On the medium flight, SIFT produced a 13-photo model that is off by more than a metre, without any warning.
- **Low reprojection error does not mean high accuracy.** Learned matching has about twice SIFT's reprojection error and an equally accurate path.
- **VGGT bends the room.** Its error is smooth, so the model looks clean while being several centimetres off.

## How it works

```mermaid
flowchart LR
    A[Drone photos] --> B[Pick keyframes]
    B --> C[Match features<br>SIFT or SuperPoint + LightGlue]
    C --> D[COLMAP<br>camera poses]
    D --> E[COLMAP<br>dense cloud]
    B --> F[VGGT]
    D --> G[Align to motion capture]
    F --> G
    G --> H[Path error<br>ATE, RPE]
    G --> I[Distance to laser scan]
    E --> I
```

The dense cloud is placed using the camera path only. It is never fitted to the laser scan, so the scan stays an independent check.

The repository also has a C++ camera calibration tool (`src/cpp/calibrate.cpp`) that uses a ChArUco board.

## Run it

You need Linux, an NVIDIA GPU with the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), Docker and [uv](https://docs.astral.sh/uv/). It was tested on an RTX 3090.

1. Download `vicon_room1.zip` of the EuRoC MAV dataset from the [ETH Research Collection](https://doi.org/10.3929/ethz-b-000690084).
2. Unpack `V1_01_easy.zip` from it so that `data/euroc/V1_01_easy/mav0` exists.
3. Run everything for that flight, which takes about 45 minutes:

```
scripts/run_sequence.sh V1_01
```

The numbers are written to `results/`. The commands for the other comparisons are in [docs/results.md](docs/results.md).

To build the C++ code and run the tests, you need Docker, Make and uv, but no GPU:

```
make image
make test
```

## Roadmap

- **v0.1 (this version):** reconstruction accuracy against motion-capture and laser-scan ground truth
- **v0.2:** C++ point cloud registration, and change detection that separates real changes from reconstruction error
- **v0.3:** C++ TensorRT feature matcher, benchmarked on a Jetson

## Data and licences

The EuRoC MAV dataset is for non-commercial use and is not included here, nor are any of its images. The pretrained SuperPoint weights and the VGGT weights used here are also limited to non-commercial use.

> M. Burri, J. Nikolic, P. Gohl, T. Schneider, J. Rehder, S. Omari, M. Achtelik and R. Siegwart, "The EuRoC micro aerial vehicle datasets", International Journal of Robotics Research, 2016.
