/* Host-only trace boundary. Include the original interpreter around these hooks. */
#include <stdio.h>
#include <stdlib.h>
#include "ble_rf_tables_v15.h"
#define FM1_WL_A00 0x11900u
#define FM1_WL_VCO_BAND (*(volatile uint32_t *)0x11938u)
static struct { unsigned addr, op, gop; } fm1_ble_bc;
static unsigned fm1_ble_crumb, seed, reg;
#define LOG(tag,a,b,c) printf("%u %s %u %u %u\n", fm1_ble_rf_stat.ops, tag, (unsigned)(a), (unsigned)(b), (unsigned)(c))
#define FM1_RF_REG(a) (LOG("read",a,reg,0),reg)
#define fm1_icfg() 512
#define fm1_irq_off() LOG("off",0,0,0)
#define fm1_irq_on() LOG("on",0,0,0)
#define fm1_bbp_win_wr(w,e,v) LOG("win",w,e,v)
#define fm1_bbp_win_rd(w,e) (LOG("readwin",w,e,seed),seed++ & 255)
#define fm1_bbp(a,v,r) (LOG("bbp",a,v,r),0)
#define fm1_rfspi(a,c,v) LOG("spi",a,c,v)
#define fm1_delay_us(n) LOG("delay",n,0,0)
#define fm1_ble_vco_scan(v) LOG("vco",v,0,0)
#define fm1_rf_cal_scan(c) LOG("scan",0,0,0)
#define fm1_rf_cal_trim(c,x) LOG("trim",0,0,0)
#define fm1_rfc_cal_att(a) LOG("att",a,0,0)
#define fm1_rf_cal_reg(a,v,x) (LOG("calreg",a,v,0),(v)^seed)
#define fm1_rf_cal_win(w,e,v,x) (LOG("calwin",w,e,v),((v)^seed)&255)
#define fm1_rf_cal_rfd_w1(c,e,v) (LOG("bank",e,v,0),(v)^seed)
#define fm1_rf_cal_rfd_w0(e,v,x) (LOG("dc",e,v,0),(v)^seed)
static struct { unsigned bank121; } fm1_rfc;
