cmake_minimum_required(VERSION 3.16)

# Local defaults survive regenerating sdkconfig.
if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/sdkconfig.defaults.local")
    if(NOT DEFINED SDKCONFIG_DEFAULTS AND NOT DEFINED ENV{SDKCONFIG_DEFAULTS})
        set(SDKCONFIG_DEFAULTS "sdkconfig.defaults.local")
    endif()
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(Iot_robot)
