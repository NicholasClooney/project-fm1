#ifndef M78_SCREEN_H
#define M78_SCREEN_H
// FM-1 240x240 ST7789 on SPI1, port from rust-poc/backup/m-unbricker/src/lcd.rs (MIT). Pixel bytes go
// out one at a time (no DMA, no flash, no SPI0). Colors are RGB565.
enum { RED = 0xf800, GREEN = 0x07e0, YELLOW = 0xffe0, BLUE = 0x001f, GRAY = 0x8410, WHITE = 0xffff, BLACK = 0 };
void screen_init(void);
void screen_rect(unsigned x, unsigned y, unsigned w, unsigned h, unsigned color);
#endif
