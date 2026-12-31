# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["hloc", "lightglue", "pycolmap==4.2.1"]
#
# [tool.uv.sources]
# hloc = { git = "https://github.com/cvg/Hierarchical-Localization", rev = "d61b6428484848b501c59c39b903a0fd9552b4bf" }
# lightglue = { git = "https://github.com/cvg/LightGlue", rev = "5a650c444718caffc2669dc0094cde908f42dd73" }
# ///
"""Find features with SuperPoint, match them with LightGlue, and save them for COLMAP.

This replaces COLMAP's own SIFT features and matching. Called by run_sparse.sh.

Usage: uv run --script scripts/match_lightglue.py <folder made by select_keyframes.py>
"""

import argparse
from pathlib import Path

import pycolmap
from hloc import extract_features, match_features, pairs_from_exhaustive
from hloc.reconstruction import create_empty_db, get_image_ids, import_images
from hloc.triangulation import import_features, import_matches


def main() -> None:
    parser = argparse.ArgumentParser(description="SuperPoint and LightGlue matches for COLMAP.")
    parser.add_argument("work", type=Path)
    work = parser.parse_args().work

    images = work / "images"
    features = work / "features.h5"
    matches = work / "matches.h5"
    pairs = work / "pairs.txt"
    database = work / "database.db"

    # Up to 4096 features per image, then every image matched with every other one.
    extract_features.main(
        extract_features.confs["superpoint_aachen"], images, feature_path=features, as_half=False
    )
    pairs_from_exhaustive.main(pairs, features=features)
    match_features.main(
        match_features.confs["superpoint+lightglue"], pairs, features, matches=matches
    )

    # Write everything into a COLMAP database: one shared camera with known intrinsics.
    create_empty_db(database)
    camera = {
        "camera_model": "OPENCV",
        "camera_params": (work / "camera_params.txt").read_text().strip(),
    }
    import_images(images, database, pycolmap.CameraMode.SINGLE, options=camera)
    image_ids = get_image_ids(database)
    with pycolmap.Database.open(database) as db:
        import_features(image_ids, db, features)
        import_matches(image_ids, db, pairs, matches)


if __name__ == "__main__":
    main()
