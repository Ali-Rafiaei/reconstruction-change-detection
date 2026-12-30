// Calibrates a camera from a folder of ChArUco board photos.
// Usage: calibrate <photo folder> <output yaml> <output preview image>
#include <algorithm>
#include <iostream>
#include <opencv2/calib3d.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/objdetect/charuco_detector.hpp>
#include <string>
#include <vector>

// Everything one calibration run gives us.
struct Calibration {
    double error;                      // over all photos, in pixels
    cv::Mat camera_matrix;             // K
    cv::Mat distortion;                // k1 k2 p1 p2 k3
    std::vector<double> photo_errors;  // one per photo, in pixels
};

Calibration run_calibration(const std::vector<std::vector<cv::Point3f>>& board_points,
                            const std::vector<std::vector<cv::Point2f>>& image_points,
                            const cv::Size& image_size) {
    Calibration result;
    // OpenCV also returns these; we don't need them here.
    std::vector<cv::Mat> rotations, translations;
    cv::Mat intrinsic_deviations, extrinsic_deviations;
    result.error = cv::calibrateCamera(
        board_points, image_points, image_size, result.camera_matrix, result.distortion, rotations,
        translations, intrinsic_deviations, extrinsic_deviations, result.photo_errors);
    return result;
}

void print_calibration(const std::string& name, const Calibration& result) {
    const cv::Mat& K = result.camera_matrix;
    std::cout << name << ": error " << result.error << ", fx " << K.at<double>(0, 0) << ", fy "
              << K.at<double>(1, 1) << ", cx " << K.at<double>(0, 2) << ", cy "
              << K.at<double>(1, 2) << "\n";
}

int main(int argc, char** argv) {
    if (argc != 4) {
        std::cerr << "Usage: calibrate <photo folder> <output yaml> <output preview image>\n";
        return 1;
    }
    const std::string folder = argv[1];
    const std::string yaml_path = argv[2];
    const std::string preview_path = argv[3];

    // 1. List the photos, in name order.
    std::vector<std::string> photo_paths;
    cv::glob(folder + "/*.png", photo_paths);

    // 2. Describe the board, now with its real size in metres.
    const float square = 0.0558F;
    const float marker = square * 0.75F;
    const auto dictionary = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_5X5_100);
    const cv::aruco::CharucoBoard board(cv::Size(7, 5), square, marker, dictionary);
    const cv::aruco::CharucoDetector detector(board);

    // 3. Collect the matched pairs. Each photo adds one inner list to both.
    std::vector<std::vector<cv::Point3f>> all_board_points;  // real positions, in metres
    std::vector<std::vector<cv::Point2f>> all_image_points;  // where they appear, in pixels

    std::vector<std::string> used_paths;  // the photos that were not skipped
    cv::Size image_size;                  // calibration needs the width and height of the photos
    int total_pairs = 0;
    for (const std::string& path : photo_paths) {
        const cv::Mat photo = cv::imread(path);
        image_size = photo.size();

        std::vector<cv::Point2f> corners;
        std::vector<int> ids;
        detector.detectBoard(photo, corners, ids);
        if (corners.size() < 12) {
            std::cout << "Skipping " << path << ": too few corners\n";
            continue;
        }
        total_pairs += corners.size();

        // Look up each ID's real position on the board.
        std::vector<cv::Point3f> board_points;
        std::vector<cv::Point2f> image_points;
        board.matchImagePoints(corners, ids, board_points, image_points);

        all_board_points.push_back(board_points);
        all_image_points.push_back(image_points);
        used_paths.push_back(path);
    }

    std::cout << "Found " << total_pairs << " matched pairs\n";
    std::cout << "Using " << all_image_points.size() << " of " << photo_paths.size() << " photos\n";
    const std::size_t photos_to_drop = 3;
    if (all_image_points.size() <= photos_to_drop) {
        std::cerr << "Not enough usable photos in " << folder << "\n";
        return 1;
    }

    // 4. Calibrate with every photo.
    const Calibration all = run_calibration(all_board_points, all_image_points, image_size);
    print_calibration("All photos", all);

    // 5. Drop the photos with the highest error, one at a time, and calibrate again.
    std::vector<double> errors = all.photo_errors;
    for (std::size_t i = 0; i < photos_to_drop; ++i) {
        const auto worst = std::max_element(errors.begin(), errors.end()) - errors.begin();
        std::cout << "Dropping " << used_paths[worst] << ": error " << errors[worst] << "\n";
        errors.erase(errors.begin() + worst);
        used_paths.erase(used_paths.begin() + worst);
        all_board_points.erase(all_board_points.begin() + worst);
        all_image_points.erase(all_image_points.begin() + worst);
    }
    const Calibration fewer = run_calibration(all_board_points, all_image_points, image_size);
    print_calibration("Without the worst", fewer);

    // 6. Save the calibration that uses every photo.
    cv::FileStorage yaml(yaml_path, cv::FileStorage::WRITE);
    if (!yaml.isOpened()) {
        std::cerr << "Could not write " << yaml_path << "\n";
        return 1;
    }
    yaml << "image_width" << image_size.width << "image_height" << image_size.height;
    yaml << "camera_matrix" << all.camera_matrix << "distortion" << all.distortion;
    yaml << "error_pixels" << all.error;

    // 7. Save one photo with the lens distortion removed.
    cv::Mat preview;
    cv::undistort(cv::imread(used_paths[0]), preview, all.camera_matrix, all.distortion);
    if (!cv::imwrite(preview_path, preview)) {
        std::cerr << "Could not write " << preview_path << "\n";
        return 1;
    }
    return 0;
}
