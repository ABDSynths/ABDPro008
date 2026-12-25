cmake_minimum_required(VERSION 3.22)
project(ABDPro008 VERSION 0.1.0 LANGUAGES C CXX)

if(MSVC)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

if(DEFINED ENV{ABDSHARED_CODE_DIR} AND NOT DEFINED ABDSHARED_CODE_DIR)
    set(ABDSHARED_CODE_DIR "$ENV{ABDSHARED_CODE_DIR}")
endif()
if(NOT DEFINED ABDSHARED_CODE_DIR)
    set(ABDSHARED_CODE_DIR "${CMAKE_CURRENT_LIST_DIR}/../../ABDShared/Code")
endif()
set(ABDSHARED_CODE_DIR "${ABDSHARED_CODE_DIR}" CACHE PATH "Path to ABDShared Code directory")

include("${ABDSHARED_CODE_DIR}/PluginWrapper/PluginWrapper.cmake")
abd_init_dry_project()
add_subdirectory("${ABDSHARED_CODE_DIR}" "${CMAKE_BINARY_DIR}/ABDShared_build")
include("${ABDSHARED_CODE_DIR}/PluginWrapper/SynthFactory.cmake")

set(PRO008_ROOT "${CMAKE_CURRENT_LIST_DIR}/..")
include("${PRO008_ROOT}/DspSources.cmake")

abd_declare_synth_engine(
    TARGET abdpro008_engine
    ROOT_DIR "${PRO008_ROOT}"
    SOURCES ${ABDPRO008_ENGINE_SOURCES}
    LINK_LIBS ABDShared::DspCore ABDShared::SynthCore ABDShared::ScopeCoreHeaders ABDShared::DiagnosticProbe ABDShared::PluginWrapper
)

abd_declare_synth_plugin_from_manifest(
    TARGET ABDPro008
    ROOT_DIR "${PRO008_ROOT}"
    ENGINE_LIB abdpro008_engine
    VERSION "0.1.0"
)

enable_testing()
abd_add_synth_headless_test(
    NAME ABDPro008_DrySmoke
    ROOT_DIR "${PRO008_ROOT}"
    SOURCES "${PRO008_ROOT}/Tests/Pro008DrySmoke.cpp"
    LINK_LIBS abdpro008_engine
)
abd_add_synth_headless_test(
    NAME ABDPro008_SysExTest
    ROOT_DIR "${PRO008_ROOT}"
    SOURCES "${PRO008_ROOT}/Tests/Pro008SysExTest.cpp"
    COMPILE_DEFS PRO008_DOCS_DIR="${PRO008_ROOT}/DOCS"
    LINK_LIBS abdpro008_engine
)
abd_add_synth_headless_test(
    NAME ABDPro008_LfoRoutingTest
    ROOT_DIR "${PRO008_ROOT}"
    SOURCES "${PRO008_ROOT}/Tests/Pro008LfoRoutingTest.cpp"
    LINK_LIBS abdpro008_engine
)
abd_add_synth_tier1_gate(
    TARGET ABDPro008_Tier1Gate
    PLUGIN_TARGET ABDPro008
    ENGINE_LIB abdpro008_engine
    GOLDEN_FILE "${PRO008_ROOT}/Tests/fixtures/golden_audio.json"
)
