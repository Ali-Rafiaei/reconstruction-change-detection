cmake_minimum_required(VERSION 3.28)
project(reconstruction_change_detection LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(OpenCV 4.7 REQUIRED COMPONENTS core imgproc calib3d objdetect)
find_package(Open3D REQUIRED)

include(CTest)
if(BUILD_TESTING)
  add_subdirectory(tests/cpp)
endif()
