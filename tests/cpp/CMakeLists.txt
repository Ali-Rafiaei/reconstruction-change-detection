find_package(GTest REQUIRED)
include(GoogleTest)

add_executable(test_dependencies test_dependencies.cpp)
target_compile_options(test_dependencies PRIVATE -Wall -Wextra)
target_link_libraries(test_dependencies PRIVATE ${OpenCV_LIBS} Open3D::Open3D GTest::gtest_main)
gtest_discover_tests(test_dependencies)
