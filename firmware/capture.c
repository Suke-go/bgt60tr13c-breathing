// KIT_CSK_BGT60TR13C, CY8C624AFNI-S2D43. Runs only from SRAM after the
// installed application has initialized the clocks and KitProg3 UART.
#include <stdint.h>
// The host appends the 38 configuration words at offset 0x1000, after
// downloading and verifying the vendor's register profile on this machine.
#define register_list ((const volatile uint32_t *)0x080e1000u)

#define REG(a) (*(volatile uint32_t *)(a))
#define GPIO(p, ofs) REG(0x40310000u + (p)*128 + (ofs))
#define SET(p) GPIO(p, 8)
#define CLR(p) GPIO(p, 4)
#define IN(p) GPIO(p, 16)
#define CFG(p) GPIO(p, 0x44)
#define HSIOM(p, half) REG(0x40300000u + 16*(p) + 4*(half))
#define TX_USED (REG(0x406a0208u) & 0x1ff)
#define TX_BYTE REG(0x406a0240u)
#define RX_USED (REG(0x406a0308u) & 0x1ff)
#define RX_BYTE REG(0x406a0340u)
#define TICKS REG(0xe0001004u)
#define CS 8
#define SCK 4

static void delay_ms(unsigned ms) {
    unsigned start = TICKS;
    while (TICKS - start < ms * 100000u) {}
}

static void put(unsigned byte) {
    while (TX_USED >= 8) {}
    TX_BYTE = byte & 255;
}

static void message(const char *s, unsigned x) {
    while (*s) put(*s++);
    for (int i = 28; i >= 0; i -= 4) put("0123456789abcdef"[(x >> i) & 15]);
    put(13);
    put(10);
}

// SPI mode 0, software CS. The slower clock uses normal MISO timing.
static unsigned transfer(unsigned bits, unsigned data) {
    unsigned result = 0;
    while (bits--) {
        if ((data >> bits) & 1) SET(5) = 1;
        else CLR(5) = 1;
        SET(5) = SCK;
        result = (result << 1) | ((IN(5) >> 1) & 1);
        CLR(5) = SCK;
    }
    return result;
}

static unsigned command(unsigned data) {
    CLR(5) = CS;
    unsigned value = transfer(32, data);
    SET(5) = CS;
    return value & 0xffffff;
}

static void capture(void) {
    HSIOM(5, 0) = 0;
    HSIOM(8, 1) &= ~0xffu;
    HSIOM(9, 0) &= ~0xffff0000u;
    SET(5) = CS;
    CLR(5) = SCK | 1;
    CFG(5) = (CFG(5) & 0xffff0000) | 0x6686;
    SET(8) = 16; // P8.4 wing power
    CFG(8) = (CFG(8) & ~0xf0000u) | 0x60000;
    CLR(9) = 4; // P9.2 reset, P9.3 IRQ
    CFG(9) = (CFG(9) & ~0xff00u) | 0x8600;
    delay_ms(10);
    SET(9) = 4;
    delay_ms(10);
    command(0x0d000000); // SFCTL: explicitly disable high-speed reads
    unsigned chip = command(0x04000000);
    message("CSK chip=", chip);
    if (chip != 0x303) return;
    for (unsigned i = 0; i < 38; i++) {
        unsigned v = register_list[i];
        // CSU1_2: RX1 HP gain 18 dB, VGA 10 dB, 20 kHz high-pass for a nearby chest.
        if (v >> 24 == 0x25) v = (v & ~0x1fu) | (1u << 20) | (2u << 2);
        if (v >> 24 == 0x0d) v = (v & ~0x11fffu) | 2047; // IRQ after 8 x 512 ADC samples
        command(v);
    }
    message("CSK SFCTL=", command(0x0c000000));
    command(register_list[0] | 1);
    uint8_t buf[4 + 4 + 4 + 768 + 2];
    unsigned sent = sizeof buf;
    unsigned contact = TICKS;
    for (unsigned seq = 0;; seq++) {
        // End the experiment on close, and also if the PC disappears.
        while (RX_USED) {
            unsigned byte = RX_BYTE & 255;
            if (byte == 'q') return;
            if (byte == '+') contact = TICKS;
        }
        if (TICKS - contact > 1500000000u) return;
        unsigned wait = TICKS;
        while (!(IN(9) & 8)) {
            if (sent < sizeof buf && TX_USED < 8) put(buf[sent++]);
            if (TICKS - wait > 50000000) {
                message("CSK timeout FSTAT=", command(0xbe000000));
                return;
            }
        }
        unsigned t = TICKS;
        unsigned status = command(0xbe000000);
        if ((status & 0x3fff) != 2048 || (status & 0x8e0000)) {
            message("CSK FIFO=", status);
            return;
        }
        // Coherently average 8 chirps. Send the previous frame as we read
        // the current one to stay below 115200 baud.
        uint16_t sum[512];
        CLR(5) = CS;
        transfer(32, 0xffc00000);
        for (unsigned k = 0; k < 8; k++) {
            for (unsigned i = 0; i < 512; i += 2) {
                unsigned pair = transfer(24, 0);
                sum[i] = (k ? sum[i] : 0) + (pair >> 12);
                sum[i+1] = (k ? sum[i+1] : 0) + (pair & 4095);
                if (sent < sizeof buf && TX_USED < 8) put(buf[sent++]);
            }
        }
        SET(5) = CS;
        while (sent < sizeof buf) put(buf[sent++]);
        buf[0] = 'C'; buf[1] = 'S'; buf[2] = 'K'; buf[3] = '1';
        for (unsigned j = 0; j < 4; j++) {
            buf[4+j] = seq >> (j*8);
            buf[8+j] = t >> (j*8);
        }
        for (unsigned i = 0, j = 12; i < 512; i += 2) {
            unsigned a = (sum[i]+4) >> 3, b = (sum[i+1]+4) >> 3;
            buf[j++] = a >> 4;
            buf[j++] = (a << 4) | (b >> 8);
            buf[j++] = b;
        }
        unsigned crc = 0xffff;
        for (unsigned i = 0; i < 780; i++) {
            crc ^= buf[i] << 8;
            for (int j = 0; j < 8; j++)
                crc = (crc << 1) ^ ((crc & 0x8000) ? 0x1021 : 0);
        }
        buf[780] = crc;
        buf[781] = crc >> 8;
        sent = 0;
    }
}

__attribute__((section(".entry"), noreturn)) void entry(void) {
    REG(0xe000edfc) |= 1u << 24;
    REG(0xe0001000) |= 1;
    capture();
    CLR(9) = 4;
    CLR(8) = 16;
    message("CSK stopped=", 1);
    for (;;) {}
}
