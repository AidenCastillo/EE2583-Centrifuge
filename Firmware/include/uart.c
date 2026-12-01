// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#include <xc.h>
#include <stdint.h>
#include <stdio.h>
#include "uart.h"
#include "state.h"

/*Serial Configuration*/
#define BAUD 9600   //Bits per second transfer rate
#define FOSC 4000000L   //Frequency Oscillator
#define DIVIDER ((int)(FOSC/(16UL * BAUD) -1))  //Should be 25 for 9600/4MhZ
#define NINE_BITS 0
#define SPEED 0x4       //T Speed
#define RX_PIN TRISC5   //Recieve Pin
#define TX_PIN TRISC4   //Transmit Pin

typedef enum {
    UART_STATE_WAIT_CMD,
    UART_STATE_READ_NUM
} UartState_t;

char rx_buffer[RX_BUFFER_SIZE];
volatile uint8_t rx_index = 0;
volatile uint8_t command_ready = 0;

extern volatile unsigned long time_remaining_s;
extern unsigned int rpm;

static uint16_t parse_uint16(const char **str) {
    uint16_t val = 0;
    const char *p = *str;

    // Skip leading spaces
    while (*p == ' ') p++;

    while (*p >= '0' && *p <= '9') {
        val = (uint16_t)((val * 10) + (*p - '0'));
        p++;
    }
    *str = p;
    return val;
}

static uint8_t starts_with(const char *str, const char *prefix) {
    while (*prefix) {
        if (*str++ != *prefix++) return 0;
    }
    return 1;
}

static const char *state_name(CentrifugeState state) {
    switch (state) {
        case CENTRIFUGE_RUNNING: return "RUNNING";
        case CENTRIFUGE_COMPLETE: return "COMPLETE";
        case CENTRIFUGE_FAULT: return "FAULT";
        default: return "IDLE";
    }
}

void clockAndpin_config(){
    OSCCON      = 0X6A;  // Set up 4MHz for Fosc
    INTCON      = 0;     // Disable interrupts execution until setup is done
    OPTION_REG  = 0XC5;  // Set up timer 0
    
    // TRISA Configuration: 0x14 = 0b00010100
    // RA5=Input(Tachometer), RA1=Output(Speed-in-range), RB7=Input(Emergency-brake)
    // RC1=Input(Lid switch), RC2=Output(Buzzer), RC7=Output(Fan-power MOSFET enable)
    TRISA       = 0X20;  // RA5 input, RA2 output, RA1 output
    TRISB       = 0X80;  // RB7 input
    TRISC       = 0X22;  // RC1 lid switch and RC5 UART RX inputs
    
    PORTA       = 0;
    LATA        = (1<<2) | (1<<1) | (1<<0);  // RA2 high, RA1 high, RA0 high
    LATC        = (1<<6);         // RC6 (LED) high; RC2 buzzer low
    
    ANSELA      = 0X00; 
    ANSELB      = 0X00; 
    ANSELC      = 0X00; 
    WPUAbits.WPUA5 = 1;  // Hold an open-collector fan tach signal high when inactive.
    WPUCbits.WPUC1 = 1;  // Open switch or broken wire reads as lid open.
    OPTION_REGbits.nWPUEN = 0;
    
    // Interrupt on change
    IOCBP       = 0x00; // Disable Port B positive edge
    IOCBN       = 0x00; // Disable Port B negative edge
    
    IOCAPbits.IOCAP5 = 1; // Enable Rising Edge detection on RA5
    IOCANbits.IOCAN5 = 0; // Disable Falling Edge detection on RA5
    
    IOCAF       = 0x00;
    INTCONbits.IOCIE = 1; // Turn on global Interrupt-On-Change system
}


void timer_config(){
    TMR1ON  	=   0;
    TMR0    	=   0;
    TMR1H       =   0;
    TMR1L   	=   0;
    TMR1ON      =   1;
    TMR0IF  	=   0;      	//Clear the interrupt flag for Timer 1
    TMR0    	=   0;  
}

void usartConfig(){
    // Maps TX to RC4 and RX to RC5
    APFCON0bits.TXCKSEL = 1;   
    APFCON0bits.RXDTSEL = 1;  
}

void setup_comms(void){

	RX_PIN = 1;
	TX_PIN = 1;
	SPBRG = DIVIDER;
	RCSTA = (NINE_BITS|0x90);
	TXSTA = (SPEED|NINE_BITS|0x20);
    	TXEN=1;
    	SYNC=0;
    	SPEN=1;
    	BRGH=1;

    // UART interrupts
    RCSTAbits.CREN = 1;  // Enable continuous receive
    PIR1bits.RCIF = 0;   // Clear receive flag
    PIE1bits.RCIE = 1;   // Enable RX interrupts
}

void uart_command_handler(void) {
    const char *p = rx_buffer;

    if (starts_with(p, "SET SPEED ")) {
        p += 10;
        uint16_t req = parse_uint16(&p);
        if (req > 4500U) {
            printf("ERR SPEED_RANGE\r\n");
        } else {
            config_set_speed(req);
            printf("OK SPEED %u\r\n", req);
        }
    }
    else if (starts_with(p, "SET TIME ")) {
        p += 9;
        uint16_t req = parse_uint16(&p);
        config_set_duration(req);
        printf("OK TIME %u\r\n", req);
    }
    else if (starts_with(p, "START")) {
        if (PORTBbits.RB7 == 0) {
            printf("ERR BRAKE_ACTIVE\r\n");
        } else if (PORTCbits.RC1 != 0) {
            printf("ERR LID_OPEN\r\n");
        } else {
            centrifuge_start();
            printf("OK START\r\n");
        }
    }
    else if (starts_with(p, "STOP")) {
        centrifuge_stop();
        time_remaining_s = 0;
        printf("OK STOP\r\n");
    }
    else if (starts_with(p, "RESET")) {
        centrifuge_reset();
        time_remaining_s = 0;
        printf("OK RESET\r\n");
    }
    else if (starts_with(p, "STATUS")) {
        printf("STATE %s SPEED %u TIME %lu RPM %u\r\n",
               state_name(centrifuge_state), active_get_speed(),
               time_remaining_s, rpm);
    }

    rx_index = 0;
    command_ready = 0;
}

void putch(char byte)
{
	/* output one byte */
	while(!TXIF)	/* set when register is empty */
		continue;
	TXREG = byte;
}

int getch(void) {
	/* retrieve one byte */
	while(!RCIF)	/* set when register is not empty */
        continue;
	return RCREG;
}

char getche(void)
{
	char c;
	putch(c = getch());
	return c;
}
