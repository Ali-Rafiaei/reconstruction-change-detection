// Checks that the libraries the project relies on are installed and really work.
#include <gtest/gtest.h>
#include <open3d/geometry/PointCloud.h>

#include <memory>
#include <opencv2/objdetect/charuco_detector.hpp>
#include <vector>

TEST(Dependencies, OpenCvFindsEveryCornerOfADrawnCharucoBoard) {
    const cv::Size squares(7, 5);
    const auto dictionary = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_5X5_100);
    const cv::aruco::CharucoBoard board(squares, 0.04F, 0.03F, dictionary);

    cv::Mat image;
    board.generateImage(cv::Size(1400, 1000), image, 40);

    std::vector<cv::Point2f> corners;
    std::vector<int> ids;
    cv::aruco::CharucoDetector(board).detectBoard(image, corners, ids);

    // Only corners between squares count, so a 7x5 board has 6x4 of them.
    EXPECT_EQ(ids.size(), 24U);
}

TEST(Dependencies, Open3dDownsamplesPointsInTheSameVoxel) {
    const std::vector<Eigen::Vector3d> points = {{0, 0, 0}, {0.01, 0, 0}, {1, 1, 1}};
    const open3d::geometry::PointCloud cloud(points);

    const auto downsampled = cloud.VoxelDownSample(0.1);

    EXPECT_EQ(downsampled->points_.size(), 2U);
}
