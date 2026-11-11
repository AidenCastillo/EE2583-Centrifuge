#include <xc.h>
#include <stdint.h>
#include "uart.h"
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

char rx_buffer[RX_BUFFER_SIZE];
volatile uint8_t rx_index = 0;
volatile uint8_t command_ready = 0;

extern volatile unsigned char is_running;
extern unsigned int profile_target;
extern unsigned int target_rpm;
extern unsigned int encoder_target_rpm;
extern unsigned long active_duration_s; // TODO: make time significantly smaller, we only will be running for a few minutes at most, so 32-bit is overkill
extern unsigned long time_remaining_s;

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

void clockAndpin_config(){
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
    ANSELB      = 0X00; 
    ANSELC      = 0X00; 
    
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

    if (starts_with(p, "TARGET:")) {
        p += 7;
        uint16_t req = parse_uint16(&p);
        if (req > 4500U) req = 4500U;

        profile_target     = req;
        target_rpm         = req;
        encoder_target_rpm = req;
    }
    else if (starts_with(p, "PRESET") && (p[6] == '1' || p[6] == '2') && p[7] == ':') {
        uint8_t slot = (uint8_t)(p[6] - '0');
        p += 8;
        uint16_t p_rpm = parse_uint16(&p);
        uint16_t p_dur = 60;

        if (*p == ',') {
            p++;
            p_dur = parse_uint16(&p);
        }
        save_preset(slot, p_rpm, (unsigned long)p_dur, 0, 0);
    }
    else if (starts_with(p, "LOAD_PRESET") && (p[11] == '1' || p[11] == '2')) {
        uint8_t slot = (uint8_t)(p[11] - '0');
        struct Preset preset = load_preset(slot);
        profile_target = preset.target_rpm;      // Staged target changes instantly
        encoder_target_rpm = preset.target_rpm;
        active_duration_s = preset.duration_s;   // Staged duration changes instantly
        // The live target is unchanged until START.
    }
    else if (starts_with(p, "START")) {
        if (profile_target == 0) profile_target = 1000; 
        if (active_duration_s == 0) active_duration_s = 60;

        time_remaining_s = active_duration_s;
        target_rpm = profile_target;
        encoder_target_rpm = profile_target;
        is_running = 1; // Arms the motor loop using the staged profile target
    }

    else if (starts_with(p, "STOP") || starts_with(p, "RESET")) {
        is_running = 0;
        target_rpm = 0;
        encoder_target_rpm = 0;
        profile_target = 0;
        time_remaining_s = 0;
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
