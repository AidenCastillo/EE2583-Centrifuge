#include <stdio.h>
#include <stdlib.h>
#include <xc.h>

#include "include/config.h"
#include "include/uart.h"
#include "include/i2c.h"
#include "include/i2c_OLED.h"
#include "include/pwm.h"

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

#define OLED_ADDR 0x3C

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
    pwm_init();
    
    while(1) {
        // Run fan at Low Speed (~25% / 1V effective)
        set_fan_speed(250); 
        OLED_Clear(OLED_ADDR);
        I2C_OLED_Pos(OLED_ADDR, 0, 0);
        OLED_PrintString(OLED_ADDR, "Fan Speed: Low");
        __delay_ms(4000);
        
        // Run fan at Medium Speed (~60% / 2.4V effective)
        set_fan_speed(600);
        OLED_Clear(OLED_ADDR);
        I2C_OLED_Pos(OLED_ADDR, 0, 0);
        OLED_PrintString(OLED_ADDR, "Fan Speed: Medium");
        __delay_ms(4000);
        
        // Run fan at Max Speed (100% / 4V effective)
        set_fan_speed(1000); 
        OLED_Clear(OLED_ADDR);
        I2C_OLED_Pos(OLED_ADDR, 0, 0);
        OLED_PrintString(OLED_ADDR, "Fan Speed: Max");
        __delay_ms(4000);
    }

    return 0;
}
