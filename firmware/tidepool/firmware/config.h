// SPDX-License-Identifier: MPL-2.0
// Keep preferences separate so disabling autosave never commits an unsaved mix.
static int config_open, manual_only, config_failed;
static const unsigned delays[] = {2,1,3,5,10,15,30,60};
static const unsigned delay_order[] = {1,0,2,3,4,5,6,7};
static unsigned delay_id, pending_id;
static void config_load(void)
{
    uint32_t value = 0;
    config_open = config_failed = 0;
    if (plat_store_load(OBJ_CONFIG,&value,sizeof value)!=sizeof value ||
        (value & ~15u)!=0x43464700u) value=0;
    manual_only=value&1;
    pending_id=delay_id=(value>>1)&7;
}
static void config_adjust(int32_t delta)
{
    int pos=0;
    while (pos<7 && delay_order[pos]!=pending_id) pos++;
    pending_id=delay_order[clamp(pos+delta,0,7)];
}
static int config_write(int manual)
{
    uint32_t value=0x43464700u | (pending_id<<1) | (unsigned)manual;
    config_failed=plat_store_save(OBJ_CONFIG,&value,sizeof value)!=0;
    if (!config_failed) {
        manual_only=manual;
        delay_id=pending_id;
        last_edit=plat_ms();
    }
    return !config_failed;
}
static void config_toggle(void) { config_write(!manual_only); }
static void config_draw(void)
{
    uint16_t mint = RGB(110,236,204), bg = RGB(9,28,42);
    cv_begin(240,80,bg);
    cv_text(10,6,&FONT_B,"CONFIG",mint);
    cv_text(161,6,&FONT_T,"HOME: EXIT",C_WHITE);
    cv_rect(8,29,224,46,RGB(23,62,80));
    cv_text(16,40,&FONT_B,"AUTO SAVE",C_WHITE);
    cv_text(181,40,&FONT_B,manual_only?"OFF":"ON",manual_only?RGB(255,192,112):mint);
    cv_blit(0,0);
    cv_begin(240,80,bg);
    static const char *labels[]={"WAIT 2 SEC","WAIT 1 SEC","WAIT 3 SEC","WAIT 5 SEC","WAIT 10 SEC","WAIT 15 SEC","WAIT 30 SEC","WAIT 60 SEC"};
    cv_text(12,10,&FONT_B,labels[pending_id],C_WHITE);
    cv_text(12,35,&FONT_T,"SELECT   CHANGE WAIT",mint);
    cv_text(12,56,&FONT_T,"RECORDINGS ALWAYS SAVED",C_WHITE);
    cv_blit(0,80);
    cv_begin(240,80,bg);
    cv_text(12,14,&FONT_T,config_failed?"WRITE FAILED - TRY AGAIN":"OCT +/-   ON / OFF",config_failed?RGB(255,136,110):mint);
    cv_text(12,44,&FONT_T,"HOME   APPLY AND EXIT",C_WHITE);
    cv_blit(0,160);
}
