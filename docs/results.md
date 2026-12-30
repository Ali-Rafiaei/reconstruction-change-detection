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
