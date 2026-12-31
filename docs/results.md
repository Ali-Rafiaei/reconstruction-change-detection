# Results

## Webcam calibration (2026-12-30)

A Logitech C920 at 1280x720 with focus locked, calibrated from 34 photos of a 7x5 ChArUco board shown on a monitor. Squares measured 55.8 mm.

| | All 34 photos | Without the 3 worst |
|---|---|---|
| Reprojection error (px) | 0.252 | 0.208 |
| fx, fy (px) | 935.8, 935.9 | 939.3, 939.5 |
| cx, cy (px) | 673.4, 385.0 | 672.3, 385.0 |

**Worst photos:** 14 (0.64 px), 20 (0.49 px) and 29 (0.42 px).

**Which one we keep:** all 34 photos. Removing the photos that fit worst always tends to lower the error, so the lower number does not show a better calibration. The focal length changed by 0.4%, which gives a feel for how far to trust it.

**Limitations**

- No corners were detected in roughly the outer 100 pixels of the image, so distortion there is extrapolated.
- The error is measured on the same photos used to calibrate. There is no independent check.

**Reproduce:** the photos are not in the repository. With your own photos in `data/calibration/webcam`, run:

```
docker run --rm --user $(id -u):$(id -g) -v "$PWD":/workspace rcd-cpu build/calibrate data/calibration/webcam results/webcam_calibration.yaml data/calibration/undistorted.png
```

## EuRoC V1_01: COLMAP against ground truth (2026-12-31)

292 photos (every 10th frame of cam0), with the dataset's intrinsics kept fixed.

| Reconstruction | |
|---|---|
| Photos placed | 292 of 292 |
| Mean reprojection error | 0.535 px |
| Sparse / dense points | 51,796 / 2,123,363 |
| Time, sparse / dense | 2.5 min / 41 min on an RTX 3090 |
| Peak GPU memory during dense | about 0.6 GB above the desktop's own use |

**Camera path** (RMSE after Sim(3) alignment)

| | ETH ground truth | OpenVINS ground truth |
|---|---|---|
| ATE, position | 3.43 cm | 0.76 cm |
| ATE, direction | 5.50° | 0.45° |
| RPE per 1 m, position | 8.36 cm | 1.06 cm |
| RPE per 1 m, direction | 1.28° | 0.37° |

ETH's orientations are known to be inaccurate for this sequence, which is why both are reported. See [decisions.md](decisions.md).

**Dense cloud against the laser scan.** The cloud is placed using the camera path only and is never fitted to the scan. Both clouds are thinned to one point per 2 cm cube.

| | ETH alignment | OpenVINS alignment |
|---|---|---|
| Accuracy: median distance to the scan | 1.61 cm | 1.35 cm |
| Accuracy: within 5 cm | 89.9% | 91.3% |
| Completeness: scan within 5 cm of the cloud | 37.0% | 37.5% |

**Why completeness is low:** 47% of the thinned scan is ceiling and upper wall (above 2.5 m), which the camera barely saw. Among scan points inside the view of at least 5 photos, 76% were rebuilt. That was a one-off check which ignores objects blocking the view, and it is not part of the script. Most of what is missing below 2.5 m is plain or overexposed wall.

**Limitations**

- One easy flight only. The faster flights will be harder.
- Distances below about 2 cm are close to the spacing of the thinned clouds, so they say little about finer detail.
- Streaks of wrong points remain around windows and object edges.

**Reproduce:** unpack the sequence to `data/euroc/V1_01_easy/mav0`, then run `scripts/run_sequence.sh V1_01`.

## Classic against learned matching (2026-12-31)

The same photos go through the same COLMAP geometry check, mapper and fixed intrinsics. Only the features and the matching change: COLMAP's SIFT, or SuperPoint with LightGlue.

| Flight | Method | Photos placed | ATE RMSE | 3D points | Reprojection error |
|---|---|---|---|---|---|
| V1_01 easy | SIFT | 292 of 292 | 0.76 cm | 51,796 | 0.54 px |
| | SuperPoint + LightGlue | 292 of 292 | 0.75 cm | 13,240 | 1.24 px |
| V1_02 medium | SIFT | 171 of 171 | 0.99 cm | 22,429 | 0.50 px |
| | SuperPoint + LightGlue | 171 of 171 | 1.10 cm | 8,897 | 1.32 px |
| V1_03 difficult | SIFT | **207 of 215** | 1.60 cm | 13,508 | 0.73 px |
| | SuperPoint + LightGlue | **215 of 215** | 1.66 cm | 9,761 | 1.41 px |

V1_01 uses the OpenVINS ground truth (against ETH's: 3.43 and 3.35 cm). For the other two flights the OpenVINS file gives the same errors as ETH's, so there is one number.

**What it shows**

- **Robustness:** learned matching placed all the photos of the difficult flight. SIFT lost 8.
- **Accuracy:** about the same. Repeating the mapper with three random seeds gave 1.56 to 2.08 cm for SIFT and 1.63 to 1.65 cm for learned matching on V1_03. On V1_02, SIFT was slightly but consistently better (0.99 to 1.00 cm against 1.05 to 1.09 cm).
- **Reprojection error does not rank the methods.** It is about twice as high for learned matching, yet the path is as accurate. SuperPoint finds points to the nearest whole pixel, while SIFT locates them more finely.

**Where SIFT fails:** the 8 lost photos are mostly dark or show blank walls beside a bright window. Blur alone does not explain it, because several of them are of about average sharpness for the flight.

**Limitations:** one room, three flights. The SuperPoint weights are licensed for non-commercial research only.

**Reproduce**, after unpacking the sequence:

```
uv run --script scripts/select_keyframes.py data/euroc/V1_03_difficult/mav0 data/reconstruction/V1_03_lightglue
scripts/run_sparse.sh data/reconstruction/V1_03_lightglue lightglue   # or: sift
uv run --script scripts/evaluate_trajectory.py data/euroc/V1_03_difficult/mav0 data/reconstruction/V1_03_lightglue/sparse/0
```

## Few photos: SIFT, learned matching and VGGT (2026-12-31)

A harder test, with every 40th frame instead of every 10th. VGGT is a single network that predicts all the cameras and depths at once, with no matching and no bundle adjustment.

| Flight | Method | Photos placed | ATE RMSE | Time |
|---|---|---|---|---|
| V1_01 easy | SIFT + COLMAP | 73 of 73 | 0.95 cm | 12 s |
| | SuperPoint + LightGlue + COLMAP | 73 of 73 | 0.86 cm | 38 s |
| | VGGT | 73 of 73 | 6.3 cm | 11 s |
| V1_02 medium | SIFT + COLMAP | split into two models, 31 and 13 photos | 1.5 cm and 113 cm | 5 s |
| | SuperPoint + LightGlue + COLMAP | 43 of 43 | 1.5 cm | 13 s |
| | VGGT | 43 of 43 | 10.1 cm | 5 s |
| V1_03 difficult | SIFT + COLMAP | 37 of 54, split into two models | 1.6 cm and 2.0 cm | 5 s |
| | SuperPoint + LightGlue + COLMAP | 54 of 54 | 2.1 cm | 18 s |
| | VGGT | 54 of 54 | 11.7 cm | 7 s |

V1_01 uses the OpenVINS ground truth. VGGT's time covers the network only, not loading it. The others include starting the containers.

![Camera paths found on V1_03](images/paths_v1_03.png)

**What it shows**

- **SIFT breaks first.** With large gaps between photos it splits the flight into models that share no common scale. One of them, on V1_02, is simply wrong (113 cm), and nothing in COLMAP's output says so.
- **Learned matching is the best choice here.** It placed every photo and stayed within about 2 cm.
- **VGGT never fails to give an answer, but it is 5 to 7 times less accurate** than learned matching with COLMAP.

**VGGT's cloud against the laser scan (V1_01):** median distance 3.2 cm, with 76% within 5 cm, after dropping the least certain half of its points. The error is smooth and grows towards one side of the room, so the model is bent rather than noisy. COLMAP's dense cloud above had a median of 1.35 cm, but it was built from four times as many photos.

**Limitations**

- One run per method on each small set.
- VGGT saw 518-pixel-wide images cropped to remove the lens distortion. COLMAP used the full 752-pixel images.
- VGGT can be followed by bundle adjustment, which should improve it. That was not tested.
- The VGGT weights used here are for non-commercial use only.

**Bug worth remembering:** the first VGGT run was fed images squeezed about 15% horizontally, because OpenCV's undistortion does not keep the two focal lengths equal. The results looked plausible, only worse (9.3, 16.0 and 18.9 cm). Comparing VGGT's predicted focal length with the true one exposed it.

**Reproduce:**

```
work=data/reconstruction/V1_03_few
uv run --script scripts/select_keyframes.py data/euroc/V1_03_difficult/mav0 $work --step 40
uv run --script scripts/select_keyframes.py data/euroc/V1_03_difficult/mav0 ${work}_lightglue --step 40
scripts/run_sparse.sh $work sift
scripts/run_sparse.sh ${work}_lightglue lightglue
uv run --script scripts/run_vggt.py $work
uv run --script scripts/plot_paths.py data/euroc/V1_03_difficult/mav0 $work docs/images/paths_v1_03.png
```
