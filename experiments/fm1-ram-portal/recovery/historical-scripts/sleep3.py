from pathlib import Path
p=Path('tp/firmware/app.c')
s=p.read_text().replace('uint32_t drawn;', 'uint32_t drawn;\n    int32_t last_delta, last_row, last_value;')
idx=s.index('static void knob(')
s=s[:idx]+'''/* Common signed 0..100 adjustment for loop effects and Sleep. */
static int32_t panel_value(int32_t value, int32_t steps)
{
    return clamp(value + 2 * steps, 0, 100);
}

'''+s[idx:]
s=s.replace('clamp((int32_t)USET[l][ui.setting] + 2 * e, 0, 100)','panel_value(USET[l][ui.setting], e)')
i=s.index('static void night_adjust')
j=s.index('static int night_input',i)
s=s[:i]+'''/* Map discrete menu stops onto the same 0..100 scale. Snap after each
 * event so reversing a turn at either end works on the first click. */
static void night_adjust(int row, int32_t delta, int knob_input)
{
    int32_t lo = row == 3 ? 1 : 0;
    int32_t hi = row == 0 ? 4 : row == 1 ? 1 : row == 2 ?
        (int32_t)(sizeof mins / sizeof mins[0])-1 :
        (night.timer && mins[night.timer] < 10 ? mins[night.timer] : 10);
    int32_t old = row == 0 ? night.level : row == 1 ? night.lights :
        row == 2 ? night.timer : night.fade;
    int32_t span = hi - lo, next = lo;
    if (span > 0) {
        int32_t base = (100 * (clamp(old,lo,hi) - lo) + span/2) / span;
        int32_t d = clamp(delta,-span,span);
        int32_t steps = (50 * (d < 0 ? -d : d) + span/2) / span;
        int32_t pct = panel_value(base, d < 0 ? -steps : steps);
        next += (pct * span + 50) / 100;
    }
    night.focus = row;
    night.dirty = 1;
    night.last_row = knob_input ? row+1 : 5;
    night.last_delta = delta;
    night.last_value = span ? (100*(next-lo)+span/2)/span : 0;
    if (row == 0) night.level = next;
    if (row == 1) night.lights = next;
    if (row == 2) {
        if (next != old) night.changed = 1;
        night.timer = next;
    }
    if (row == 3) night.fade = next;
}

'''+s[j:]
s=s.replace('int e = plat_enc(k);','int32_t e = plat_enc((int)k);').replace('night_adjust(k - EN_K1, e);','night_adjust(k - EN_K1, e, 1);').replace('night.focus, -1);','night.focus, -1, 0);').replace('night.focus, 1);','night.focus, 1, 0);')
s=s.replace('night.focus = 2;', 'night.focus = 2;\n            night.last_row = 0;').replace('night.focus = clamp(night.focus + e','night.last_row = 0;\n                night.focus = clamp(night.focus + e')
s=s.replace('    cv_text(12,61,&FONT_T,"SELECT: ROW   OCT +/-: EDIT",C_WHITE);','''    if (night.last_row) {
        char number[16], line[40];
        line[0] = 0;
        text_cat(line, night.last_row == 5 ? "OCT " : night.last_row == 1 ? "K1 " :
                      night.last_row == 2 ? "K2 " : night.last_row == 3 ? "K3 " : "K4 ");
        if (night.last_delta > 0) text_cat(line,"+");
        int_text(night.last_delta,number);
        text_cat(line,number);
        text_cat(line,"    VALUE ");
        int_text(night.last_value,number);
        text_cat(line,number);
        cv_text(12,60,&FONT_T,line,mint);
    } else cv_text(12,60,&FONT_T,"SELECT: ROW   OCT +/-: EDIT",C_WHITE);''')
s=s.replace('else if (!strcmp(what, "sleepmenu"))','''else if (!strcmp(what, "sleepraw")) *got = night.last_delta;
    else if (!strcmp(what, "sleepvalue")) *got = night.last_value;
    else if (!strcmp(what, "sleepmenu"))''')
p.write_text(s)
(p.parent/'tests'/'reverse.txt').write_text('''wait 3000
press GLO
wait 1100
release GLO
spin K2 -1
expect sleeplights 0
expect sleepraw -1
expect sleepvalue 0
spin K2 1
wait 100
expect sleeplights 1
expect sleepraw 1
expect sleepvalue 100
shot reverse.png
spin K1 -50
spin K1 1
expect sleepvalue 25
spin K1 3
wait 100
expect backlight 16
tap OCT-
expect sleepvalue 75
tap OCT+
expect sleepvalue 100
tap GLO
press GLO
wait 1100
release GLO
spin K2 -1
spin K2 1
expect sleeplights 1
''')
