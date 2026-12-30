cmake_minimum_required(VERSION 3.28)
project(reconstruction_change_detection LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(OpenCV 4.7 REQUIRED COMPONENTS core imgproc imgcodecs calib3d objdetect)
find_package(Open3D REQUIRED)

add_executable(detect_board src/cpp/detect_board.cpp)
target_compile_options(detect_board PRIVATE -Wall -Wextra)
target_link_libraries(detect_board PRIVATE ${OpenCV_LIBS})

add_executable(calibrate src/cpp/calibrate.cpp)
target_compile_options(calibrate PRIVATE -Wall -Wextra)
target_link_libraries(calibrate PRIVATE ${OpenCV_LIBS})

include(CTest)
if(BUILD_TESTING)
  add_subdirectory(tests/cpp)
endif()
