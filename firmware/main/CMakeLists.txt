idf_component_register(
    SRCS "main.cpp" "adxl355.cpp" "max31865.cpp"
    INCLUDE_DIRS "."
    PRIV_REQUIRES freertos log esp_driver_gpio esp_driver_spi esp_driver_uart esp_timer heap
)
