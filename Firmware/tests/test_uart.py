"""Compare master and working UART paths using their actual ISR and handler.

Host register mocks verify software behavior, not physical UART signalling.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MOCK = r'''
#ifndef MOCK_XC_H
#define MOCK_XC_H
#include <stdint.h>
#define __interrupt()
unsigned char OSCCON, INTCON, OPTION_REG, TRISA, TRISB, TRISC;
unsigned char PORTA, LATA, LATC, ANSELA, ANSELB, ANSELC, IOCBP, IOCBN, IOCAF, IOCBF;
unsigned char TMR1ON, TMR0, TMR1H, TMR1L, TMR0IF, SPBRG, RCREG, TXREG;
unsigned char TRISC5, TRISC4, TXIF = 1, RCIF;
union { unsigned char value; struct { unsigned RX9D:1, OERR:1, FERR:1, ADDEN:1, CREN:1, SREN:1, RX9:1, SPEN:1; } bits; } mock_rcsta;
union { unsigned char value; struct { unsigned TX9D:1, TRMT:1, BRGH:1, SENDB:1, SYNC:1, TXEN:1, TX9:1, CSRC:1; } bits; } mock_txsta;
#define RCSTA mock_rcsta.value
#define RCSTAbits mock_rcsta.bits
#define TXSTA mock_txsta.value
#define TXEN mock_txsta.bits.TXEN
#define SYNC mock_txsta.bits.SYNC
unsigned char SPEN;
#define BRGH mock_txsta.bits.BRGH
struct { unsigned char IOCAP0, IOCAP2, IOCAP5; } IOCAPbits;
struct { unsigned char IOCAN0, IOCAN2, IOCAN5; } IOCANbits;
struct { unsigned char IOCAF5; } IOCAFbits;
struct { unsigned char TXCKSEL, RXDTSEL; } APFCON0bits;
struct { unsigned char RCIE; } PIE1bits;
struct { unsigned char RCIF, TMR1IF; } PIR1bits;
struct { unsigned char IOCIF, IOCIE, GIE, PEIE; } INTCONbits;
#endif
'''
PRELUDE = r'''
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "xc.h"
#include "state.c"
#include "uart.h"
volatile unsigned long time_remaining_s;
unsigned int rpm = 1234;
volatile unsigned char timer_100ms_ticks, tach_flag;
unsigned int fan_pulse_count;
#define TMR1_PRELOAD_H 0x3c
#define TMR1_PRELOAD_L 0xb0
#define TIME_ENCODER_PIN_MASK 5
void encoder_isr(void) {}
void time_encoder_isr(void) {}
static char response[512];
static int capture_printf(const char *format, ...) {
    va_list args; va_start(args, format);
    int result = vsnprintf(response + strlen(response), sizeof(response) - strlen(response), format, args);
    va_end(args); return result;
}
#define printf capture_printf
'''
TEST = r'''
#undef printf
static void send(const char *command) {
    response[0] = 0;
    while (*command) {
        RCREG = *command++;
        PIR1bits.RCIF = 1;
        ISR();
        PIR1bits.RCIF = 0;
        if (command_ready) uart_command_handler();
    }
}
int main(void) {
    clockAndpin_config(); usartConfig(); setup_comms();
    assert(TRISC & (1 << 5));
    assert(ANSELC == 0 && APFCON0bits.RXDTSEL == 1 && APFCON0bits.TXCKSEL == 1);
    assert(SPBRG == 25 && RCSTAbits.CREN && RCSTAbits.SPEN && !RCSTAbits.RX9);
    assert(TXEN && BRGH && !SYNC && PIE1bits.RCIE);
    INTCONbits.GIE = INTCONbits.PEIE = 1;
    send("SET SPEED 1500\r\n");
    assert(config_get_speed() == 1500 && !strcmp(response, "OK SPEED 1500\r\n"));
    send("SET TIME 30\n");
    assert(config_get_duration() == 30 && !strcmp(response, "OK TIME 30\r\n"));
    send("START\r"); assert(centrifuge_state == CENTRIFUGE_RUNNING);
    assert(active_get_speed() == 1500 && active_get_duration() == 30);
    time_remaining_s = 29;
    send("STATUS\r\n"); assert(!strcmp(response, "STATE RUNNING SPEED 1500 TIME 29 RPM 1234\r\n"));
    send("STOP\n"); assert(centrifuge_state == CENTRIFUGE_IDLE && time_remaining_s == 0);
    send("SET SPEED 4501\n"); assert(!strcmp(response, "ERR SPEED_RANGE\r\n"));
    assert(config_get_speed() == 1500);
    send("RESET\n"); assert(active_get_speed() == 0 && active_get_duration() == 0);
    // Old protocol is silently ignored by both versions.
    send("TARGET:2000\n"); assert(!response[0] && config_get_speed() == 1500);
    // A terminator is required, and completing it dispatches the command.
    send("STATUS"); assert(!response[0] && rx_index == 6);
    send("\n"); assert(strstr(response, "STATE IDLE"));
    // Both versions recover from an overrun for the next complete command.
    RCSTAbits.OERR = 1; PIR1bits.RCIF = 1; ISR(); RCSTAbits.OERR = 0;
    send("STATUS\n"); assert(strstr(response, "STATE IDLE"));
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix="centrifuge-uart-") as directory:
    root = Path(directory)
    (root / "xc.h").write_text(MOCK)
    for version in ("origin/master", "working"):
        def read(file):
            if version == "working": return (ROOT / file).read_text()
            return subprocess.check_output(["git", "show", f"{version}:Firmware/{file}"], cwd=ROOT, text=True)
        main = read("main.c")
        isr = main[main.index("void __interrupt() ISR"):main.index("int main()")]
        (root / "test.c").write_text(PRELUDE + read("include/uart.c") + isr + TEST)
        subprocess.run(["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-variable", "-I", str(root), "-I", str(ROOT / "include"), str(root / "test.c"), "-o", str(root / "test")], check=True)
        subprocess.run([str(root / "test")], check=True)
        print(f"UART setup, ISR, commands and overrun recovery passed: {version}")
