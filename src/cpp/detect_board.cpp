// Finds the corners of a ChArUco board in one photo.
// Usage: detect_board <photo> <output image>
#include <iostream>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/objdetect/charuco_detector.hpp>
#include <string>
#include <vector>

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "Usage: detect_board <photo> <output image>\n";
        return 1;
    }
    const std::string photo_path = argv[1];
    const std::string output_path = argv[2];

    // 1. Load the photo.
    cv::Mat photo = cv::imread(photo_path);
    if (photo.empty()) {
        std::cerr << "Could not read " << photo_path << "\n";
        return 1;
    }

    // 2. Describe the board we expect to see: 7x5 squares, marker side = 3/4 of a square.
    const auto dictionary = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_5X5_100);
    const cv::aruco::CharucoBoard board(cv::Size(7, 5), 0.04F, 0.03F, dictionary);

    // 3. Find the corners. The detector fills these two lists for us.
    std::vector<cv::Point2f> corners;  // where each corner is, in pixels
    std::vector<int> ids;              // which corner of the board it is
    const cv::aruco::CharucoDetector detector(board);
    detector.detectBoard(photo, corners, ids);

    // 4. Report what we found and save a picture of it.
    std::cout << "Found " << corners.size() << " of 24 corners\n";
    if (!corners.empty()) {
        cv::aruco::drawDetectedCornersCharuco(photo, corners, ids, cv::Scalar(0, 0, 255));
    }
    if (corners.size() < 12) {
        std::cerr << "Warning: fewer than 12 corners found. The board may not be fully visible.\n";
    }
    if (!cv::imwrite(output_path, photo)) {
        std::cerr << "Could not write " << output_path << "\n";
        return 1;
    }
    return 0;
}
