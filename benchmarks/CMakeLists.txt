cmake_minimum_required(VERSION 3.16)
project(repair_paper_benchmarks LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS ON)

get_filename_component(REPRO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(OPEN62541_HYBRID_INSTALL "${REPRO_ROOT}/build/install" CACHE PATH
    "Install prefix of the matching Repair-enabled open62541")
set(OPEN62541_SOURCE "${REPRO_ROOT}/source" CACHE PATH
    "Matching Repair source tree")
set(OPEN62541_BINARY "${REPRO_ROOT}/build/open62541" CACHE PATH
    "Matching open62541 build tree with generated headers")
set(BENCHMARK_CERT_DIR "${CMAKE_CURRENT_BINARY_DIR}/certs" CACHE PATH
    "Directory containing locally generated test certificate and key pairs")

find_package(open62541 CONFIG REQUIRED
    HINTS "${OPEN62541_HYBRID_INSTALL}/lib/cmake/open62541"
          "${OPEN62541_HYBRID_INSTALL}/lib64/cmake/open62541"
    NO_DEFAULT_PATH
)

add_library(benchmark_common STATIC benchmark_common.c)
target_link_libraries(benchmark_common PUBLIC open62541::open62541 m)
target_include_directories(benchmark_common PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_definitions(benchmark_common PRIVATE
    CLIENT_CERT_PATH="${BENCHMARK_CERT_DIR}/client_cert.der"
    CLIENT_KEY_PATH="${BENCHMARK_CERT_DIR}/client_key.der"
    SERVER_CERT_PATH="${BENCHMARK_CERT_DIR}/server_cert.der"
)

add_executable(benchmark_server benchmark_server.c)
target_link_libraries(benchmark_server PRIVATE open62541::open62541)
target_compile_definitions(benchmark_server PRIVATE
    CLIENT_CERT_PATH="${BENCHMARK_CERT_DIR}/client_cert.der"
    SERVER_CERT_PATH="${BENCHMARK_CERT_DIR}/server_cert.der"
    SERVER_KEY_PATH="${BENCHMARK_CERT_DIR}/server_key.der"
)

add_executable(benchmark_client benchmark_client.c)
target_link_libraries(benchmark_client PRIVATE open62541::open62541 m)
target_compile_definitions(benchmark_client PRIVATE
    CLIENT_CERT_PATH="${BENCHMARK_CERT_DIR}/client_cert.der"
    CLIENT_KEY_PATH="${BENCHMARK_CERT_DIR}/client_key.der"
    SERVER_CERT_PATH="${BENCHMARK_CERT_DIR}/server_cert.der"
)

foreach(target IN ITEMS payload_sweep_client concurrency_client
                        renewal_benchmark_client stability_client handshake_wire_client)
    add_executable(${target} ${target}.c)
    target_link_libraries(${target} PRIVATE benchmark_common)
endforeach()

foreach(target IN ITEMS renewal_benchmark_client stability_client)
    target_include_directories(${target} PRIVATE
        "${OPEN62541_SOURCE}/src"
        "${OPEN62541_SOURCE}/src/client"
        "${OPEN62541_SOURCE}/deps"
        "${OPEN62541_BINARY}/src_generated"
        "${OPEN62541_SOURCE}/plugins/crypto/hybrid"
    )
endforeach()

if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    foreach(target IN ITEMS benchmark_common benchmark_server benchmark_client
                          payload_sweep_client concurrency_client renewal_benchmark_client
                          stability_client handshake_wire_client)
        target_compile_options(${target} PRIVATE -O2 -Wall -Wextra -Wpedantic)
    endforeach()
endif()
