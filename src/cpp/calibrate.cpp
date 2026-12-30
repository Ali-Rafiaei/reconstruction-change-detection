// Calibrates a camera from a folder of ChArUco board photos.
// Usage: calibrate <photo folder>
#include <iostream>
#include <opencv2/calib3d.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/objdetect/charuco_detector.hpp>
#include <string>
#include <vector>

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "Usage: calibrate <photo folder>\n";
        return 1;
    }
    const std::string folder = argv[1];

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

    cv::Size image_size;  // calibration needs the width and height of the photos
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
    }

    std::cout << "Found " << total_pairs << " matched pairs\n";
    std::cout << "Using " << all_image_points.size() << " of " << photo_paths.size() << " photos\n";
    if (all_image_points.empty()) {
        std::cerr << "No usable photos in " << folder << "\n";
        return 1;
    }

    // 4. Calibrate. OpenCV fills in the last four variables.
    cv::Mat camera_matrix;              // K: one, shared by all photos
    cv::Mat distortion;                 // k1 k2 p1 p2 k3: one set, shared by all photos
    std::vector<cv::Mat> rotations;     // one per photo
    std::vector<cv::Mat> translations;  // one per photo
    const double error = cv::calibrateCamera(all_board_points, all_image_points, image_size,
                                             camera_matrix, distortion, rotations, translations);

    // 5. Report.
    std::cout << "Rotations: " << rotations.size() << "\n";
    std::cout << "Error: " << error << " pixels\n";
    std::cout << "K:\n" << camera_matrix << "\n";
    std::cout << "Distortion: " << distortion << "\n";
    std::cout << "First photo, translation in metres: " << translations[0].t() << "\n";
    return 0;
}
