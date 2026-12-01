// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#ifndef UART_H
#define UART_H

#include <stdint.h>

#define RX_BUFFER_SIZE 32  // Reduced from 48 to save RAM (longest cmd is ~20 chars)

extern char rx_buffer[RX_BUFFER_SIZE];
extern volatile uint8_t rx_index;
extern volatile uint8_t command_ready;

void clockAndpin_config(void);
void timer_config(void);
void usartConfig(void);
void setup_comms(void);
void uart_command_handler(void);
void putch(char byte);

#endif
