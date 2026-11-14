# Master splits the firmware modules into separate translation units.
target_sources(Firmware_default_default_XC8_compile PRIVATE
    "${CMAKE_CURRENT_LIST_DIR}/../../../include/encoder.c"
    "${CMAKE_CURRENT_LIST_DIR}/../../../include/i2c.c"
    "${CMAKE_CURRENT_LIST_DIR}/../../../include/state.c"
    "${CMAKE_CURRENT_LIST_DIR}/../../../include/uart.c")
