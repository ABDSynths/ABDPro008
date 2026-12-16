cmake_minimum_required(VERSION 3.22)
project(PRO8_Ref VERSION 1.0.4 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
if(MSVC)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

set(PRO8_REF_ROOT "D:/desarrollos/ABDSynths/_RESOURCES/behringer/pro800/PRO8-main")
set(ABDSHARED_SDKS "D:/desarrollos/ABDSynths/ABDShared/SDKs")

set(CLAP_SDK_ROOT "${ABDSHARED_SDKS}/clap" CACHE PATH "" FORCE)
set(VST3_SDK_ROOT "${ABDSHARED_SDKS}/vst3sdk" CACHE PATH "" FORCE)
set(CLAP_WRAPPER_DONT_ADD_TARGETS ON CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_DOWNLOAD_DEPENDENCIES OFF CACHE BOOL "" FORCE)
set(CLAP_WRAPPER_CXX_STANDARD 20 CACHE STRING "" FORCE)

add_subdirectory("${ABDSHARED_SDKS}/clap" "${CMAKE_BINARY_DIR}/_sdks/clap" EXCLUDE_FROM_ALL)
add_subdirectory("${ABDSHARED_SDKS}/clap-wrapper" "${CMAKE_BINARY_DIR}/_sdks/clap-wrapper" EXCLUDE_FROM_ALL)

add_library(pro8_ref_core STATIC
    "${PRO8_REF_ROOT}/core/pro8_core.cpp"
    "${PRO8_REF_ROOT}/dsp/p800_engine.cpp"
    "${PRO8_REF_ROOT}/core/platform_win.cpp"
    "${PRO8_REF_ROOT}/plugin/src/pro8_clap.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/pro8_headless_stub.cpp"
)
target_include_directories(pro8_ref_core PRIVATE
    "${PRO8_REF_ROOT}/plugin/src"
    "${PRO8_REF_ROOT}/core"
    "${PRO8_REF_ROOT}/dsp"
)
target_link_libraries(pro8_ref_core PUBLIC clap user32 ole32 oleaut32 uuid shell32 advapi32 version)
if(MSVC)
    target_compile_options(pro8_ref_core PRIVATE /utf-8 /O2 /W3)
endif()
target_compile_definitions(pro8_ref_core PRIVATE
    _USE_MATH_DEFINES
    NOMINMAX
    _CRT_SECURE_NO_WARNINGS
    PRO8_VERSION="1.0.4"
    PRO8_REF_BANKS_DIR="${PRO8_REF_ROOT}/plugin/resources/banks"
)

add_library(PRO8_Ref MODULE
    "${PRO8_REF_ROOT}/plugin/src/pro8_entry.cpp"
)
target_link_libraries(PRO8_Ref PRIVATE pro8_ref_core)
target_add_vst3_wrapper(
    TARGET PRO8_Ref
    OUTPUT_NAME "PRO8_Ref"
    SUPPORTS_ALL_NOTE_EXPRESSIONS FALSE
    SINGLE_PLUGIN_TUID "MtzvPro8Ref00001"
    BUNDLE_IDENTIFIER "com.mtzvfilm.pro8.ref"
    BUNDLE_VERSION "1.0.4"
)

add_executable(PRO8_Oracle "${CMAKE_CURRENT_SOURCE_DIR}/pro8_oracle.cpp")
target_include_directories(PRO8_Oracle PRIVATE "${PRO8_REF_ROOT}/core" "${PRO8_REF_ROOT}/dsp")
target_link_libraries(PRO8_Oracle PRIVATE pro8_ref_core)
if(MSVC)
    target_compile_options(PRO8_Oracle PRIVATE /utf-8 /O2)
endif()
