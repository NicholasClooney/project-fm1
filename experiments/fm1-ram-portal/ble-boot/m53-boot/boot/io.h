typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef volatile u8 *Bytes;
#define R 0x1c7fd80
#define X 0x2000000
#define SPI 0x11c00
#define CACHE 0x1eee008
#define D 0x500c0
#define MUX 0x5101c
#ifdef HOST
u32 get(u32);
void put(u32, u32);
Bytes mem(u32);
u32 bus(Bytes);
void jump(u32, Bytes);
void fence(void);
void mask(void);
void selected(void);
void parked(void);
#else
static inline u32 get(u32 a) { return *(volatile u32 *)a; }
static inline void put(u32 a, u32 v) { *(volatile u32 *)a = v; }
#define mem(a) ((Bytes)(a))
#define bus(p) ((u32)(p))
#define jump(a, p) ((void (*)(Bytes))(a))(p)
#define mask() __asm__ volatile("cli" ::: "memory")
#define fence() __asm__ volatile("csync" ::: "memory")
#endif
static inline void field(u32 a, u32 clear, u32 set) {
  put(a, (get(a) & ~clear) | set);
}
static inline void settle(u32 n) {
  for (volatile u32 i = 0; i < n; i++) {
  }
}
static inline u16 half(Bytes p) { return p[0] | p[1] << 8; }
static inline u32 word(Bytes p) { return half(p) | ((u32)half(p + 2) << 16); }
int wait_for(u32, u32, u32);
int power(void);
int keys(void);
int fuse(u32, u32, u32 *);
void fallback(void);
void local(void);
void release(void);
void play_entry(void);
