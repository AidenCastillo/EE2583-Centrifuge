#ifndef I2C_OLED_H
#define I2C_OLED_H
#include "config.h"
//  i2c_OLED.h

#define I2C_WRITE 0
#define I2C_READ 1

// TODO: Filter out unnecessary symbols to reduce size.
// Note: Since it is const, the compiler should place it in program memory instead of RAM.
const unsigned char Font5x7[95][5] = {
    {0x00, 0x00, 0x00, 0x00, 0x00}, // Space (0x20)
    {0x00, 0x00, 0x5F, 0x00, 0x00}, // !
    {0x00, 0x07, 0x00, 0x07, 0x00}, // "
    {0x14, 0x7F, 0x14, 0x7F, 0x14}, // #
    {0x24, 0x2A, 0x7F, 0x2A, 0x12}, // $
    {0x23, 0x13, 0x08, 0x64, 0x62}, // %
    {0x36, 0x49, 0x55, 0x22, 0x50}, // &
    {0x00, 0x05, 0x03, 0x00, 0x00}, // '
    {0x00, 0x1C, 0x22, 0x41, 0x00}, // (
    {0x00, 0x41, 0x22, 0x1C, 0x00}, // )
    {0x14, 0x08, 0x3E, 0x08, 0x14}, // *
    {0x08, 0x08, 0x3E, 0x08, 0x08}, // +
    {0x00, 0x50, 0x30, 0x00, 0x00}, // ,
    {0x08, 0x08, 0x08, 0x08, 0x08}, // -
    {0x00, 0x60, 0x60, 0x00, 0x00}, // .
    {0x20, 0x10, 0x08, 0x04, 0x02}, // /
    {0x3E, 0x51, 0x49, 0x45, 0x3E}, // 0 (0x30)
    {0x00, 0x42, 0x7F, 0x40, 0x00}, // 1
    {0x42, 0x61, 0x51, 0x49, 0x46}, // 2
    {0x21, 0x41, 0x45, 0x4B, 0x31}, // 3
    {0x18, 0x14, 0x12, 0x7F, 0x10}, // 4
    {0x27, 0x45, 0x45, 0x45, 0x39}, // 5
    {0x3C, 0x4A, 0x49, 0x49, 0x30}, // 6
    {0x01, 0x71, 0x09, 0x05, 0x03}, // 7
    {0x36, 0x49, 0x49, 0x49, 0x36}, // 8
    {0x06, 0x49, 0x49, 0x29, 0x1E}, // 9
    {0x00, 0x36, 0x36, 0x00, 0x00}, // :
    {0x00, 0x56, 0x36, 0x00, 0x00}, // ;
    {0x08, 0x14, 0x22, 0x41, 0x00}, // <
    {0x14, 0x14, 0x14, 0x14, 0x14}, // =
    {0x00, 0x41, 0x22, 0x14, 0x08}, // >
    {0x02, 0x01, 0x51, 0x09, 0x06}, // ?
    {0x32, 0x49, 0x79, 0x41, 0x3E}, // @
    {0x7E, 0x11, 0x11, 0x11, 0x7E}, // A (0x41)
    {0x7F, 0x49, 0x49, 0x49, 0x36}, // B
    {0x3E, 0x41, 0x41, 0x41, 0x22}, // C
    {0x7F, 0x41, 0x41, 0x22, 0x1C}, // D
    {0x7F, 0x49, 0x49, 0x49, 0x41}, // E
    {0x7F, 0x09, 0x09, 0x09, 0x01}, // F
    {0x3E, 0x41, 0x49, 0x49, 0x7A}, // G
    {0x7F, 0x08, 0x08, 0x08, 0x7F}, // H
    {0x00, 0x41, 0x7F, 0x41, 0x00}, // I
    {0x20, 0x40, 0x41, 0x3F, 0x01}, // J
    {0x7F, 0x08, 0x14, 0x22, 0x41}, // K
    {0x7F, 0x40, 0x40, 0x40, 0x40}, // L
    {0x7F, 0x02, 0x0C, 0x02, 0x7F}, // M
    {0x7F, 0x04, 0x08, 0x10, 0x7F}, // N
    {0x3E, 0x41, 0x41, 0x41, 0x3E}, // O
    {0x7F, 0x09, 0x09, 0x09, 0x06}, // P
    {0x3E, 0x41, 0x51, 0x21, 0x5E}, // Q
    {0x7F, 0x09, 0x19, 0x29, 0x46}, // R
    {0x46, 0x49, 0x49, 0x49, 0x31}, // S
    {0x01, 0x01, 0x7F, 0x01, 0x01}, // T
    {0x3F, 0x40, 0x40, 0x40, 0x3F}, // U
    {0x1F, 0x20, 0x40, 0x20, 0x1F}, // V
    {0x3F, 0x40, 0x38, 0x40, 0x3F}, // W
    {0x63, 0x14, 0x08, 0x14, 0x63}, // X
    {0x07, 0x08, 0x70, 0x08, 0x07}, // Y
    {0x61, 0x51, 0x49, 0x45, 0x43}, // Z
    // {0x00, 0x00, 0x7F, 0x41, 0x41}, // [
    // {0x02, 0x04, 0x08, 0x10, 0x20}, // '\'
    // {0x00, 0x41, 0x41, 0x7F, 0x00}, // ]
    // {0x04, 0x02, 0x01, 0x02, 0x04}, // ^
    // {0x40, 0x40, 0x40, 0x40, 0x40}, // _
    // {0x00, 0x01, 0x02, 0x04, 0x00} // `
    // {0x20, 0x54, 0x54, 0x54, 0x78}, // a (0x61)
    // {0x7F, 0x48, 0x44, 0x44, 0x38}, // b
    // {0x38, 0x44, 0x44, 0x44, 0x20}, // c
    // {0x38, 0x44, 0x44, 0x48, 0x7F}, // d
    // {0x38, 0x54, 0x54, 0x54, 0x18}, // e
    // {0x08, 0x7E, 0x09, 0x01, 0x02}, // f
    // {0x0C, 0x52, 0x52, 0x52, 0x3E}, // g
    // {0x7F, 0x08, 0x04, 0x04, 0x78}, // h
    // {0x00, 0x44, 0x7D, 0x40, 0x00}, // i
    // {0x20, 0x40, 0x44, 0x3D, 0x00}, // j
    // {0x7F, 0x10, 0x28, 0x44, 0x00}, // k
    // {0x00, 0x41, 0x7F, 0x40, 0x00}, // l
    // {0x7C, 0x04, 0x18, 0x04, 0x78}, // m
    // {0x7C, 0x08, 0x04, 0x04, 0x78}, // n
    // {0x38, 0x44, 0x44, 0x44, 0x38}, // o
    // {0x7C, 0x14, 0x14, 0x14, 0x08}, // p
    // {0x08, 0x14, 0x14, 0x14, 0x7C}, // q
    // {0x7C, 0x08, 0x04, 0x04, 0x08}, // r
    // {0x48, 0x54, 0x54, 0x54, 0x20}, // s
    // {0x04, 0x3F, 0x44, 0x40, 0x20}, // t
    // {0x3C, 0x40, 0x40, 0x20, 0x7C}, // u
    // {0x1C, 0x20, 0x40, 0x20, 0x1C}, // v
    // {0x3C, 0x40, 0x30, 0x40, 0x3C}, // w
    // {0x44, 0x28, 0x10, 0x28, 0x44}, // x
    // {0x0C, 0x50, 0x50, 0x50, 0x3C}, // y
    // {0x44, 0x64, 0x54, 0x4C, 0x44}, // z
    // {0x00, 0x08, 0x36, 0x41, 0x00}, // {
    // {0x00, 0x00, 0x7F, 0x00, 0x00}, // |
    // {0x00, 0x41, 0x36, 0x08, 0x00}, // }
    // {0x10, 0x08, 0x18, 0x10, 0x08}  // ~
};



void I2C_OLED_Commands(unsigned char Slave, unsigned char *Cmds, char Max) {
    i2c_Start();
    i2c_Address(Slave, I2C_WRITE);
    i2c_Write(0x00); // Control byte: Co = 0 (stream of subsequent bytes are commands), D/C# = 0 (Next byte is a command)
    
    for (int i = 0; i < Max; i++) {
        i2c_Write(Cmds[i]); 
    }
    
    i2c_Stop();
}

// I2C_OLED_Command(unsigned char); sends a command to the OLED
void I2C_OLED_Command(unsigned char Slave, unsigned char Cmd) {
    I2C_OLED_Commands(Slave, &Cmd, 1);
}

//void I2C_OLED_BLoff(char)   note put 0=off and 1=on
//Only call this function outside of other I2C_OLED functions
//all other functions turn the display back on because that bit is included as 1
void I2C_OLED_BLoff(unsigned char Slave, char Disp){
    if(Disp) {
        I2C_OLED_Command(Slave, 0xAF); // Display ON
    } else {
        I2C_OLED_Command(Slave, 0xAE); // Display OFF
    }
}

//I2C_OLED_Init() sets up the OLED, ready, turned on, 4 bit 2 line mode and cleared @ home
// TODO: Clean up the initialization for what doesn't need to be set.
static void I2C_OLED_Init(unsigned char Slave) {
    // Sequence to turn on the onboard charge pump and map pixels properly
    I2C_OLED_Command(Slave, 0xAE); // Turn display off
    I2C_OLED_Command(Slave, 0x2E); // Deactivate scrolling, including after MCU-only reset
    I2C_OLED_Command(Slave, 0xD5); // Set display clock divide ratio
    I2C_OLED_Command(Slave, 0x80); // Suggested ratio
    I2C_OLED_Command(Slave, 0xA8); // Set multiplex ratio
    I2C_OLED_Command(Slave, 0x3F); // 1/64 duty (64 lines)
    I2C_OLED_Command(Slave, 0xD3); // Set display offset
    I2C_OLED_Command(Slave, 0x00); // No offset
    I2C_OLED_Command(Slave, 0x40); // Set start line to 0
    I2C_OLED_Command(Slave, 0x8D); // Enable charge pump command
    I2C_OLED_Command(Slave, 0x14); // Switch on charge pump
    I2C_OLED_Command(Slave, 0x20); // Set memory addressing mode
    I2C_OLED_Command(Slave, 0x02); // Page addressing mode (Default/Easiest)
    I2C_OLED_Command(Slave, 0xA1); // Segment remap (flip horizontally for standard orientation)
    I2C_OLED_Command(Slave, 0xC8); // COM Output Scan Direction (flip vertically)
    I2C_OLED_Command(Slave, 0xDA); // COM pins hardware configuration
    I2C_OLED_Command(Slave, 0x12);
    I2C_OLED_Command(Slave, 0x81); // Set contrast control
    I2C_OLED_Command(Slave, 0xCF); // Bright value
    I2C_OLED_Command(Slave, 0xD9); // Set pre-charge period
    I2C_OLED_Command(Slave, 0xF1);
    I2C_OLED_Command(Slave, 0xDB); // Set VCOMH deselect level
    I2C_OLED_Command(Slave, 0x40);
    I2C_OLED_Command(Slave, 0xA4); // Entire display ON (Resume to RAM content)
    I2C_OLED_Command(Slave, 0xA6); // Set normal display (not inverted)
    I2C_OLED_Command(Slave, 0xAF); // Turn display panel ON
}

//I2C_OLED_Pos(unsigned char Pos) moves cursor to specified position.
// The screen has 128 horizontal pixels and 8 pages (0-7), each page is 8 pixels tall.
void I2C_OLED_Pos(unsigned char Slave, unsigned char Page, unsigned char Column) {
    if (Page > 7)    Page = 7; 
    if (Column > 127) Column = 127;
    unsigned char cmds[3];
    cmds[0] = 0xB0 + Page;                 // Set page start address
    cmds[1] = 0x00 + (Column & 0x0F);      // Set lower nibble of column address
    cmds[2] = 0x10 + ((Column >> 4) & 0x0F); // Set higher nibble of column address
    I2C_OLED_Commands(Slave, cmds, 3);
}

//IC2_OLED_Write_String(unsigned char *, char Max)  sends string to the I2C OLED display
void I2C_OLED_SWrite(unsigned char Slave, unsigned char *Data, char Max) {
    i2c_Start();
    i2c_Address(Slave, I2C_WRITE);
    i2c_Write(0x40); // Control byte: Co = 0, D/C# = 1 (All subsequent bytes are raw data RAM writes)
    
    for (int j = 0; j < Max; j++) {
        i2c_Write(Data[j]); 
    }
    
    i2c_Stop();
}

void OLED_PrintChar(unsigned char Slave, char c) {
    unsigned char index = c - 32; 
    
    // 5 bytes per character in the Font5x7 array
    I2C_OLED_SWrite(Slave, (unsigned char*)Font5x7[index], 5);
    
    // Send 1 empty column byte as spacing between letters
    unsigned char space = 0x00;
    I2C_OLED_SWrite(Slave, &space, 1);
}

void OLED_PrintString(unsigned char Slave, const char *str) {
    unsigned char index;
    unsigned char i;
    char c;

    i2c_Start();
    i2c_Address(Slave, I2C_WRITE);
    i2c_Write(0x40);

    while ((c = *str++) != '\0') {
        if (c < 32 || c > 126) { // ASCII ranges between 32 and 126 for printable characters
            c = '?';
        }
        index = c - 32;
        
        for (i = 0; i < 5; i++) {
            i2c_Write(Font5x7[index][i]); // Send each byte of the character
        }
        
        i2c_Write(0x00); // Send 1 empty column byte as spacing between letters
    }

    i2c_Stop();
}

// Since we have limited ram, we need to clear w/ a function that loops through the entire display and clears it.
void OLED_Clear(unsigned char Slave) {
    unsigned char empty_byte = 0x00; 
    unsigned char page, col;
    
    for (page = 0; page < 8; page++) {
        I2C_OLED_Pos(Slave, page, 0);
        i2c_Start();
        i2c_Address(Slave, I2C_WRITE);
        i2c_Write(0x40); 
        for (col = 0; col < 128; col++) {
            i2c_Write(empty_byte);
        }
        i2c_Stop();
    }
}
// 18 six-pixel characters occupy columns 10..117: ten pixels of margin on
// either side. Rewrite all 128 columns, including both margins, so older
// labels and digits cannot leave remnants outside the centered text field.
#if OLED_COMPACT_UI
static void OLED_PrintCentered(unsigned char slave, unsigned char page, const char *text) {
    char row[19];
    unsigned char length = 0;
    unsigned char i;
    unsigned char start;
    while (length < 18 && text[length] != '\0') length++;
    for (i = 0; i < 18; i++) row[i] = ' ';
    start = (18 - length) / 2;
    for (i = 0; i < length; i++) row[start + i] = text[i];
    row[18] = '\0';
    I2C_OLED_Pos(slave, page, 0);
    i2c_Start();
    i2c_Address(slave, I2C_WRITE);
    i2c_Write(0x40);
    for (i = 0; i < 128; i++) {
        unsigned char pixels = 0;
        if (i >= 10 && i < 118) {
            unsigned char offset = i - 10;
            unsigned char glyph_column = offset % 6;
            char c = row[offset / 6];
            if (c < 32 || c > 126) c = '?';
            if (glyph_column < 5) pixels = Font5x7[c - 32][glyph_column];
        }
        i2c_Write(pixels);
    }
    i2c_Stop();
}
#endif

void display_RPM_Display(unsigned char Slave,
                         unsigned int target,
                         unsigned int current) {
    char buffer[22];

#if OLED_COMPACT_UI
    sprintf(buffer, "SET %4u RPM", target);
    OLED_PrintCentered(Slave, 2, buffer);
    sprintf(buffer, "NOW %4u RPM", current);
    OLED_PrintCentered(Slave, 4, buffer);
    OLED_PrintCentered(Slave, 6, "");
#else
    unsigned int raw_hardware_duty =
        (CCPR2L << 2) | ((CCP2CON >> 4) & 0x03);

    unsigned int fan_duty = raw_hardware_duty;

#if FAN_PWM_INVERTED
    fan_duty = 1000U - raw_hardware_duty;
#endif

    unsigned int duty_percent = fan_duty / 10U;


    I2C_OLED_Pos(Slave, 2, 0);
    sprintf(buffer, "TARGET:  %4d RPM", target);
    OLED_PrintString(Slave, buffer);

    I2C_OLED_Pos(Slave, 4, 0);
    sprintf(buffer, "ACTUAL:  %4d RPM", current);
    OLED_PrintString(Slave, buffer);

    I2C_OLED_Pos(Slave, 6, 0);
    sprintf(buffer, "DRIVE:   %3d%%    ", duty_percent);
    OLED_PrintString(Slave, buffer);
#endif
}

void display_Encoder_Setting(unsigned char Slave,
                             unsigned int encoder_target,
                             unsigned int current_target) {
    char buffer[22];

#if OLED_COMPACT_UI
    extern unsigned int rpm;
    (void)current_target;
    sprintf(buffer, "SET*%4u RPM", encoder_target);
    OLED_PrintCentered(Slave, 2, buffer);
    sprintf(buffer, "NOW %4u RPM", rpm);
    OLED_PrintCentered(Slave, 4, buffer);
    OLED_PrintCentered(Slave, 6, "CLICK TO SET");
#else
    I2C_OLED_Pos(Slave, 2, 0);
    sprintf(buffer, "SET:     %4d RPM", encoder_target);
    OLED_PrintString(Slave, buffer);

    I2C_OLED_Pos(Slave, 4, 0);
    sprintf(buffer, "CURRENT: %4d RPM", current_target);
    OLED_PrintString(Slave, buffer);

    I2C_OLED_Pos(Slave, 6, 0);
    OLED_PrintString(Slave, "PRESS TO CONFIRM ");
#endif
}

#endif
