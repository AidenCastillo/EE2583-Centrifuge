#include <stdio.h>
#include <stdlib.h>
#include <xc.h>

#include "include/config.h"
#include "include/uart.h"
#include "include/i2c.h"
#include "include/i2c_OLED.h"

// CONFIG1
#pragma config FOSC = INTOSC    // Oscillator Selection (INTOSC oscillator
#pragma config WDTE = OFF       // Watchdog Timer Enable (WDT disabled)
#pragma config PWRTE = OFF      // Power-up Timer Enable (PWRT disabled)
#pragma config MCLRE = ON       // MCLR Pin Function Select  MCLR
#pragma config CP = OFF         // Flash Program Memory Protect disabled
#pragma config CPD = OFF        // Data Memory Code Protection disabled
#pragma config BOREN = OFF      // Brown-out Reset disabled
#pragma config CLKOUTEN = OFF   // Clock Out disabled.
#pragma config IESO = OFF       // Internal/External Switchover disabled
#pragma config FCMEN = OFF      // Fail-Safe Clock Monitor Enable disabled

// CONFIG2
#pragma config WRT = OFF        // Flash Memory Self-Write Protection off
#pragma config PLLEN = OFF      // PLL Enable (4x PLL disabled)
#pragma config STVREN = ON      // Stack Overflow/Underflow Reset Enable 
#pragma config BORV = LO        // Brown-out Reset Voltage Selection low
#pragma config LVP = ON        // Low-Voltage Programming Enabled

//Function Prototypes

//Global Variables 
long PWM_freq = 1000;
int TMR2PRESCALE = 4;

#define OLED_ADDR 0x3C

void __interrupt() ISR(void) {
    // Check if Timer1 overflow interrupt occurred
    if (TMR1IF) {

    }
}

void toggleLED(int ledPin) {
    LATC ^= (1 << ledPin);
}

void setLED(int ledPin, int state) {
    if (state) {
        LATC |= (1 << ledPin);
    } else {
        LATC &= ~(1 << ledPin);
    }
}

int main(){
    /*Clock and Pin Configuration*/
    clockAndpin_config();      //Configures clock and pins, enables timers
    
    /*USART CONFIG*/
    usartConfig();
    setup_comms();

#ifdef OLED
    i2c_Init();  // Initialize I2C communication

    I2C_OLED_Init(OLED_ADDR);

    OLED_Clear(OLED_ADDR);

    I2C_OLED_Pos(OLED_ADDR, 0, 0); 
    OLED_PrintString(OLED_ADDR, "OLED INITIALIZED");

    I2C_OLED_Pos(OLED_ADDR, 2, 20);
    OLED_PrintString(OLED_ADDR, "HELLO WORLD");
#endif

    while(1){
        // Main loop
    }

    return 0;
}
