#include <xc.h>

#include <string.h>

#include "preset.h"
#include "run_timer.h"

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

#define RX_BUFFER_SIZE 48
char rx_buffer[RX_BUFFER_SIZE];
volatile uint8_t rx_index = 0;
volatile uint8_t command_ready = 0;

extern volatile unsigned char is_running;
extern unsigned int profile_target;
extern unsigned int target_rpm;
extern unsigned long active_duration_s;
extern volatile unsigned long time_remaining_s;


static void clockAndpin_config(){
    OSCCON      = 0X6A;  // Set up 4MHz for Fosc
    INTCON      = 0;     // Disable interrupts execution until setup is done
    OPTION_REG  = 0XC5;  // Set up timer 0
    
    // RA5=Input(Tachometer), RA1=Output(Buzzer).
    // RA0/RA2 are reserved inputs for the duration encoder CLK/DT.
    // The former RA2 LED output is now RC2 (no interrupt-on-change).
    // RB7 remains the active-low E-BRAKE input.
    TRISA       = 0X25;  // RA5, RA2 and RA0 inputs; RA1 output
    TRISB       = 0X80;  // RB7 input
    TRISC       = 0X20;  // RC5 input; RC2 LED output
    
    PORTA       = 0;
    LATA        = (1<<1);         // RA1 high
    LATC        = (1<<6) | (1<<2); // Existing RC6 LED and relocated RC2 LED high
    
    ANSELA      = 0X00; 
    ANSELB      = 0X00; 
    ANSELC      = 0X00; 
    
    // Interrupt on change
    // Start RA0/RA2 IOC disabled; time_encoder_init() enables it after setup.
    IOCAPbits.IOCAP0 = 0;
    IOCANbits.IOCAN0 = 0;
    IOCAPbits.IOCAP2 = 0;
    IOCANbits.IOCAN2 = 0;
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
    extern volatile unsigned char is_running;
    extern unsigned int profile_target;
    extern unsigned int target_rpm;
    extern unsigned long active_duration_s;
    extern volatile unsigned long time_remaining_s;
    extern unsigned int encoder_target_rpm;
    unsigned long requested_target;

    if (strstr(rx_buffer, "TARGET:") != NULL) {
        requested_target = (unsigned long)atol(rx_buffer + 7);
        if (requested_target > 4500UL) requested_target = 4500UL;

        profile_target = (unsigned int)requested_target;
        target_rpm = (unsigned int)requested_target;
        encoder_target_rpm = (unsigned int)requested_target;
    }
    else if (strstr(rx_buffer, "PRESET1:") != NULL) {
        char* data_ptr = rx_buffer + 8;
        char* rpm_str = strtok(data_ptr, ",");
        char* dur_str = strtok(NULL, ",");
        
        unsigned int p_rpm = (unsigned int)atoi(rpm_str);
        unsigned long p_dur = (dur_str != NULL) ? (unsigned long)atol(dur_str) : 60;
        
        save_preset(1, p_rpm, p_dur, 0, 0);
    }
    else if (strstr(rx_buffer, "PRESET2:") != NULL) {
        char* data_ptr = rx_buffer + 8;
        char* rpm_str = strtok(data_ptr, ",");
        char* dur_str = strtok(NULL, ",");
        
        unsigned int p_rpm = (unsigned int)atoi(rpm_str);
        unsigned long p_dur = (dur_str != NULL) ? (unsigned long)atol(dur_str) : 60;
        
        save_preset(2, p_rpm, p_dur, 0, 0);
    }
    else if (strstr(rx_buffer, "LOAD_PRESET1") != NULL) {
        struct Preset p = load_preset(1);
        profile_target = p.target_rpm;      // Staged target changes instantly
        encoder_target_rpm = p.target_rpm;
        active_duration_s = p.duration_s;   // Staged duration changes instantly
        // The live target is unchanged until START.
    }
    else if (strstr(rx_buffer, "LOAD_PRESET2") != NULL) {
        struct Preset p = load_preset(2);
        profile_target = p.target_rpm;      // Staged target changes instantly
        encoder_target_rpm = p.target_rpm;
        active_duration_s = p.duration_s;   // Staged duration changes instantly
        // The live target is unchanged until START.
    }
    else if (strstr(rx_buffer, "START") != NULL) {
        if (profile_target == 0) profile_target = 1000; 
        if (active_duration_s == 0) active_duration_s = 60;

        target_rpm = profile_target;
        encoder_target_rpm = profile_target;
        run_timer_start(active_duration_s);
    }

    else if (strstr(rx_buffer, "STOP") != NULL || strstr(rx_buffer, "RESET") != NULL) {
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
