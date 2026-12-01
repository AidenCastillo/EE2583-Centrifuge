// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#ifndef CONFIG_H
#define CONFIG_H
// File used to configure the code based on macros.

#define OLED
#define DEBUG
#define BENCHMARK
#define NATIVE_TESTING
#define FAN_PWM_INVERTED 0
#define MAGNET_SWITCH_TEST 0
/*Xtal Macro*/
#define _XTAL_FREQ 4000000.0    /*for 4mhz*/
#define ScanNum  1    //Set to 1 initially, then 4 pads

#endif // CONFIG_H
