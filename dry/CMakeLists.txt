cmake_minimum_required(VERSION 3.22)

if(APPLE AND NOT DEFINED CMAKE_OSX_ARCHITECTURES)
    set(CMAKE_OSX_ARCHITECTURES "x86_64;arm64" CACHE STRING "Build Universal Binary for macOS" FORCE)
endif()

project(ABDPro008 VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

set(ABDSHARED_BUILD_HARDWAREDRIVERS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_BANKMANAGER OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_PLUGINWRAPPER ON CACHE BOOL "" FORCE)

add_subdirectory("${CMAKE_CURRENT_LIST_DIR}/../../ABDShared/Code" "${CMAKE_BINARY_DIR}/ABDShared_build")

set(PRO008_ROOT "${CMAKE_CURRENT_LIST_DIR}/..")
include("${PRO008_ROOT}/DspSources.cmake")

add_library(abdpro008_engine STATIC ${ABDPRO008_ENGINE_SOURCES})
target_include_directories(abdpro008_engine PUBLIC
    "${PRO008_ROOT}/Source"
    "${CMAKE_CURRENT_LIST_DIR}/../../ABDShared/Code"
    "${CMAKE_CURRENT_LIST_DIR}/../../ABDShared/SDKs/choc"
)
if(MSVC)
    target_compile_options(abdpro008_engine PRIVATE /W4 /wd4324 /permissive- /Zc:__cplusplus /Zc:inline)
else()
    target_compile_options(abdpro008_engine PRIVATE -Wall -Wextra -Wpedantic)
endif()
target_link_libraries(abdpro008_engine PUBLIC
    ABDShared::DspCore
    ABDShared::SynthCore
    ABDShared::ScopeCoreHeaders
    ABDShared::DiagnosticProbe
    ABDShared::PluginWrapper
)

abd_add_synth_plugin(
    TARGET ABDPro008
    OUTPUT_NAME "ABDPro008"
    ENGINE_LIB abdpro008_engine
    WEBUI_DIST_DIR "${PRO008_ROOT}/WebUI/dist"
    WEBUI_SOURCE_DIR "${PRO008_ROOT}/WebUI"
    BUNDLE_IDENTIFIER "com.abdsynths.abdpro008"
    BUNDLE_VERSION "0.1.0"
    VST3_TUID "4142445350524F300000000000000003"
    AU_MANUFACTURER_NAME "ABD Synths"
    AU_MANUFACTURER_CODE "ABDS"
    AU_SUBTYPE_CODE "PR08"
)

set(PRO008_ROM_BANK_SIDECAR "${PRO008_ROOT}/Roland_D50.abdbank")
if(NOT EXISTS "${PRO008_ROM_BANK_SIDECAR}")
    set(PRO008_ROM_BANK_SIDECAR "${PRO008_ROOT}/Tests/fixtures/Roland_D50.abdbank")
endif()
if(EXISTS "${PRO008_ROM_BANK_SIDECAR}")
    foreach(_tgt IN ITEMS ABDPro008_Standalone ABDPro008_VST3 ABDPro008_CLAP)
        if(TARGET ${_tgt})
            add_custom_command(TARGET ${_tgt} POST_BUILD
                COMMAND ${CMAKE_COMMAND} -E make_directory "$<TARGET_FILE_DIR:${_tgt}>/FactoryBanks/ABDPro008"
                COMMAND ${CMAKE_COMMAND} -E copy_if_different "${PRO008_ROM_BANK_SIDECAR}" "$<TARGET_FILE_DIR:${_tgt}>/FactoryBanks/ABDPro008/Roland_D50.abdbank"
                COMMENT "Staging Roland_D50.abdbank sidecar seed next to ${_tgt}"
            )
        endif()
    endforeach()
endif()

if(WIN32 AND TARGET ABDPro008_Standalone AND EXISTS "${PRO008_ROOT}/Assets/icons/abdpro008.rc")
    target_sources(ABDPro008_Standalone PRIVATE "${PRO008_ROOT}/Assets/icons/abdpro008.rc")
endif()

add_executable(ABDPro008_DrySmoke
    "${PRO008_ROOT}/Tests/Pro008DrySmoke.cpp"
)
target_link_libraries(ABDPro008_DrySmoke PRIVATE abdpro008_engine)
if(MSVC)
    target_compile_options(ABDPro008_DrySmoke PRIVATE /W4 /wd4324 /permissive- /Zc:__cplusplus /Zc:inline)
endif()

enable_testing()
add_test(NAME ABDPro008_DrySmoke COMMAND ABDPro008_DrySmoke)

add_executable(ABDPro008_SysExTest
    "${PRO008_ROOT}/Tests/Pro008SysExTest.cpp"
)
target_link_libraries(ABDPro008_SysExTest PRIVATE abdpro008_engine)
target_compile_definitions(ABDPro008_SysExTest PRIVATE PRO008_DOCS_DIR="${PRO008_ROOT}/DOCS")
if(MSVC)
    target_compile_options(ABDPro008_SysExTest PRIVATE /W4 /wd4324 /permissive- /Zc:__cplusplus /Zc:inline)
endif()
add_test(NAME ABDPro008_SysExTest COMMAND ABDPro008_SysExTest)

add_executable(ABDPro008_LfoRoutingTest
    "${PRO008_ROOT}/Tests/Pro008LfoRoutingTest.cpp"
)
target_link_libraries(ABDPro008_LfoRoutingTest PRIVATE abdpro008_engine)
if(MSVC)
    target_compile_options(ABDPro008_LfoRoutingTest PRIVATE /W4 /wd4324 /permissive- /Zc:__cplusplus /Zc:inline)
endif()
add_test(NAME ABDPro008_LfoRoutingTest COMMAND ABDPro008_LfoRoutingTest)
