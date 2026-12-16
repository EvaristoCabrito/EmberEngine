cmake_minimum_required(VERSION 3.20)
project(medir CXX)
set(CMAKE_CXX_STANDARD 17)
# Só lê as fontes já baixadas pelo build do motor (build/release/_deps); nada lá é alterado.
set(D "${CMAKE_CURRENT_SOURCE_DIR}/../../../build/release/_deps")
add_executable(medir medir.cpp
  ${D}/basisu-src/encoder/basisu_bc7e_scalar.cpp
  ${D}/bc7enc_rdo-src/bc7decomp.cpp
  ${D}/bc7enc_rdo-src/rgbcx.cpp)
target_include_directories(medir PRIVATE ${D}/stb-src ${D}/basisu-src/encoder ${D}/bc7enc_rdo-src ${D}/zstd-src/lib)
target_link_libraries(medir PRIVATE ${D}/zstd-build/lib/zstd_static.lib)
target_compile_options(medir PRIVATE /O2 /W0)
