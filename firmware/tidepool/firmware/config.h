// SPDX-License-Identifier: MPL-2.0
// Keep preferences separate so disabling autosave never commits an unsaved mix.
static int config_open, manual_only, config_failed;
static void config_load(void)
{
    uint32_t value = 0;
    config_open = config_failed = 0;
    manual_only = plat_store_load(OBJ_CONFIG, &value, sizeof value) == sizeof value && value == 0x43464701u;
}
static void config_toggle(void)
{
    uint32_t value = 0x43464700u | (unsigned)!manual_only;
    config_failed = plat_store_save(OBJ_CONFIG, &value, sizeof value) != 0;
    if (!config_failed) {
        manual_only = !manual_only;
        last_edit = plat_ms();
    }
}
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
    cv_text(12,10,&FONT_B,manual_only?"SAVE BUTTON ONLY":"SAVE AFTER 2 SECONDS",C_WHITE);
    cv_text(12,35,&FONT_T,"SCENE / LOOPS / MIX / TEMPO",mint);
    cv_text(12,56,&FONT_T,"RECORDINGS ALWAYS SAVED",C_WHITE);
    cv_blit(0,80);
    cv_begin(240,80,bg);
    cv_text(12,14,&FONT_T,config_failed?"WRITE FAILED - TRY AGAIN":"OCT +/-   CHANGE",config_failed?RGB(255,136,110):mint);
    cv_text(12,44,&FONT_T,"HOME   BACK TO TIDEPOOL",C_WHITE);
    cv_blit(0,160);
}
