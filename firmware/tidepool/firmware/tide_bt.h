// SPDX-License-Identifier: MPL-2.0
static int bt_page, bt_index, bt_saved;
static int bt_entry(int i, char *name) {
    return bt_saved ? plat_bta_known(i,name) : plat_bta_found(i,name);
}
static void bt_key(unsigned k) {
    int s=plat_bta_state();
    if(k==B_FX || k==B_HOME) {
        bt_page=!bt_page;
        if(bt_page && s==PLAT_BTA_OFF) {
#ifdef PLAT_WEB
            bta_script("add","Demo Speaker",0);
            bta_script("add","Demo Headphones",0);
#endif
            plat_bta_on(1);
            bt_index=0;
            bt_saved=plat_bta_known(0,0)!=0;
            if(!bt_saved) plat_bta_scan(1);
        } else if(!bt_page && s==PLAT_BTA_SCANNING) plat_bta_scan(0);
        ui.redraw=7;
        return;
    }
    if(k==B_ENV) { plat_bta_on(0); bt_page=0; ui.redraw=7; return; }
    if(k==B_SAVE && s>=PLAT_BTA_PAGING && s<=PLAT_BTA_STREAMING) {
        plat_bta_hangup(); return;
    }
    if(s>=PLAT_BTA_PAGING && s<=PLAT_BTA_STREAMING) return;
    if(k==B_SEL) { bt_saved=0; bt_index=0; plat_bta_scan(1); }
    if(k==B_EDIT) { plat_bta_scan(0); bt_saved=1; bt_index=0; }
    if(k==B_OCTUP && bt_entry(bt_index+1,0)) bt_index++;
    if(k==B_OCTDN && bt_index) bt_index--;
    if(k==B_SAVE && bt_entry(bt_index,0)) {
        plat_bta_scan(0);
        if(bt_saved) plat_bta_reconnect(bt_index);
        else plat_bta_pick(bt_index);
    }
}
static void bt_draw(void) {
    static const char *const status[]={"OFF","SCANNING","FOUND","IDLE","CONNECTING","LINKED","PAIRING","STREAMING","REFUSED","NO DEVICE","FAILED","READY"};
    char name[17]={0};
    unsigned s=plat_bta_state();
    int active=s>=PLAT_BTA_PAGING && s<=PLAT_BTA_STREAMING;
    int found=bt_entry(bt_index,name);
    int i;
    for(i=0;i<16 && name[i];i++) if((unsigned char)name[i]<32 || (unsigned char)name[i]>126) name[i]='?';
    cv_begin(240,80,RGB(9,28,42));
#ifdef PLAT_WEB
    cv_text(8,4,&FONT_B,"BT DEMO",C_WHITE);
#else
    cv_text(8,4,&FONT_B,"BT AUDIO",C_WHITE);
#endif
    cv_text(100,4,&FONT_B,s<12?status[s]:"?",RGB(99,227,199));
    cv_text(8,24,&FONT_B,found?name:"--",C_WHITE);
    cv_text(8,45,&FONT_T,active?"SAVE: DISCONNECT   FX: EXIT":bt_saved?"SAVED   OCT: PICK   SAVE: LINK":"OCT: PICK   SAVE: LINK   FX: EXIT",C_WHITE);
    cv_text(8,62,&FONT_T,"SEL: SCAN  EDIT: SAVED  ENV: OFF",C_WHITE);
    cv_blit(0,0);
}
