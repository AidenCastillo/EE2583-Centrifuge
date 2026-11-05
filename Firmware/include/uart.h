#include <xc.h>

#include <string.h>

#include "preset.h"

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

volatile UartState_t uart_state = UART_STATE_WAIT_CMD;
#define RX_BUFFER_SIZE 48
char rx_buffer[RX_BUFFER_SIZE];
volatile uint8_t rx_index = 0;
volatile uint8_t command_ready = 0;

extern unsigned int target_rpm;
extern unsigned long current_pwm_output;


static void clockAndpin_config(){
    OSCCON      = 0X6A;  // Set up 4MHz for Fosc
    INTCON      = 0;     // Disable interrupts execution until setup is done
    OPTION_REG  = 0XC5;  // Set up timer 0
    
    // TRISA Configuration: 0x14 = 0b00010100
    // RA5=Input(Tachometer), RA2=Output(LED), RA1=Output(Buzzer), RA0=Output(E-BRAKE-signal)
    // RB7=Input(E-BRAKE-Input) 
    TRISA       = 0X20;  // RA5 input, RA2 output, RA1 output
    TRISB       = 0X80;  // RB7 input
    TRISC       = 0X20;  // RC5 input
    
    PORTA       = 0;
    LATA        = (1<<2) | (1<<1) | (1<<0);  // RA2 high, RA1 high, RA0 high
    LATC        = (1<<6);         // RC6 (LED) high
    
    ANSELA      = 0X00; 
    ANSELB      = 0X70; 
    ANSELC      = 0X00; 
    
    // Interrupt on change
    IOCBP       = 0x00; // Disable Port B positive edge
    IOCBN       = 0x00; // Disable Port B negative edge
    
    IOCAPbits.IOCAP5 = 1; // Enable Rising Edge detection on RA5
    IOCANbits.IOCAN5 = 0; // Disable Falling Edge detection on RA5
    
    IOCAF       = 0x00;
    INTCONbits.IOCIE = 1; // Turn on global Interrupt-On-Change system
}


static void timer_config(){
    TMR1ON  	=   0;
    TMR0    	=   0;
    TMR1H       =   0;
    TMR1L   	=   0;
    TMR1ON      =   1;
    TMR0IF  	=   0;      	//Clear the interrupt flag for Timer 1
    TMR0    	=   0;  
}

static void usartConfig(){
    // Maps TX to RC4 and RX to RC5
    APFCON0bits.TXCKSEL = 1;   
    APFCON0bits.RXDTSEL = 1;  
}

static void setup_comms(void){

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
    char* target_ptr = strstr(rx_buffer, "TARGET:");
    if (target_ptr != NULL) {
        int parsed_rpm = atoi(target_ptr + 7);
        if (parsed_rpm >= 0 && parsed_rpm <= 4500) {
            target_rpm = (unsigned int)parsed_rpm;
        }
    }
    else if (strstr(rx_buffer, "PRESET1:") != NULL) {
        char* preset_ptr = strstr(rx_buffer, "PRESET1:");
        if (preset_ptr != NULL) {
            unsigned int preset_rpm = atoi(preset_ptr + 8);
            if (preset_rpm >= 0 && preset_rpm <= 4500) {
                save_preset(1, preset_rpm, 60, 5000, 5000); // Example: 60s duration, 5s ramp up/down
            }
        }
    }
    else if (strstr(rx_buffer, "PRESET2:") != NULL) {
        char* preset_ptr = strstr(rx_buffer, "PRESET2:");
        if (preset_ptr != NULL) {
            unsigned int preset_rpm = atoi(preset_ptr + 8);
            if (preset_rpm >= 0 && preset_rpm <= 4500) {
                save_preset(2, preset_rpm, 300, 10000, 10000); // Example: 5min duration, 10s ramp up/down
            }
        }
    }
    else if (strstr(rx_buffer, "LOAD_PRESET1") != NULL) {
        struct Preset p = load_preset(1);
        target_rpm = p.target_rpm;
    }
    else if (strstr(rx_buffer, "LOAD_PRESET2") != NULL) {
        struct Preset p = load_preset(2);
        target_rpm = p.target_rpm;
    }
    else if (strstr(rx_buffer, "STOP") != NULL) {
        target_rpm = 0;
        current_pwm_output = 0;
    }
    else if (strstr(rx_buffer, "START") != NULL) {
        // Optionally handle a start command
    }
    else if (strstr(rx_buffer, "STATUS") != NULL) {
        // printf("Current RPM: %u\n", rpm);
        // printf("Target RPM: %u\n", target_rpm);
        // printf("Current PWM Output: %lu\n", current_pwm_output);
    }
    else if (strstr(rx_buffer, "RESET") != NULL) {
        target_rpm = 0;
        current_pwm_output = 0;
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
