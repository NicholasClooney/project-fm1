from pathlib import Path
p=Path('tp/firmware/app.c')
s=p.read_text().replace('int level, lights, timer, fade;', 'int level, lights, timer, fade, focus, dirty;\n    uint32_t drawn;').replace('{0, 15, 30, 45, 60, 90, 120}', '{0, 1, 2, 3, 5, 10, 15, 30, 45, 60, 90, 120}').replace('    if (elapsed < night.duration) {','    if (fade > night.duration) fade = night.duration;\n    if (elapsed < night.duration) {')
i=s.index('static int night_input')
s=s[:i]+'''static void night_adjust(int row, int delta)
{
    night.focus = row;
    night.dirty = 1;
    if (row == 0) night.level = clamp(night.level + delta, 0, 4);
    if (row == 1) night.lights = delta > 0;
    if (row == 2) {
        int next = clamp(night.timer + delta, 0, (int)(sizeof mins / sizeof mins[0])-1);
        if (next != night.timer) night.changed = 1;
        night.timer = next;
    }
    if (row == 3) night.fade = clamp(night.fade + delta, 1, 10);
}

'''+s[i:]
i=s.index('            if (k == EN_K1) night.level')
j=s.index('        if (pressed & ((1u << B_GLO)',i)
s=s[:i]+'''            if (k >= EN_K1) night_adjust(k - EN_K1, e);
            if (k == EN_SELECT) {
                night.focus = clamp(night.focus + e, 0, 3);
                night.dirty = 1;
            }
        }
        if (pressed & (1u << B_OCTDN)) night_adjust(night.focus, -1);
        if (pressed & (1u << B_OCTUP)) night_adjust(night.focus, 1);
'''+s[j:]
s=s.replace('night.menu = 1;', 'night.menu = 1;\n            night.focus = 2;\n            night.dirty = 1;\n            night.drawn = now - 60u;').replace('    if (night.menu) { night_draw(now); return; }','''    if (night.menu) {
        uint32_t age = now - night.drawn;
        if ((night.dirty && age >= 50u) || age >= 1000u) {
            night_draw(now);
            night.drawn = now;
            night.dirty = 0;
        }
        return;
    }''').replace('BLACK: ANY KEY TO WAKE','SELECT: ROW   OCT +/-: EDIT')
for n,t in enumerate(['SCREEN','LIGHTS','TIMER','FADE']):
 s=s.replace(f'"K{n+1}  {t}",C_WHITE',f'"K{n+1}  {t}",night.focus == {n} ? RGB(255,195,85) : C_WHITE')
s=s.replace('int_text(night.fade,t);','int_text(night.timer && mins[night.timer] < night.fade ? mins[night.timer] : night.fade,t);')
s=s.replace('if (row == 3) night.fade = clamp(night.fade + delta, 1, 10);','''if (row == 3) {
        int limit = night.timer && mins[night.timer] < 10 ? mins[night.timer] : 10;
        night.fade = clamp((night.fade > limit ? limit : night.fade) + delta, 1, limit);
    }''')
p.write_text(s)
d=p.parent/'tests'
a=d/'sleep.txt';a.write_text(a.read_text().replace('spin K3 1','spin K3 6'))
(d/'turns.txt').write_text(Path('/tmp/turns.txt').read_text().replace('expect sleeptimer 15','expect sleeptimer 1'))
(d/'short.txt').write_text('''wait 3000
tapkey w4
tap PLAY
press GLO
wait 1100
release GLO
'''+''.join('tap OCT+\nexpect sleeptimer %d\n'%v for v in [1,2,3,5,10,15,30,45,60,90,120])+'''tap OCT-
expect sleeptimer 90
spin K3 -50
tap OCT+
expect sleeptimer 1
spin SELECT -1
tap OCT-
expect sleeplights 0
spin SELECT -1
tap OCT-
wait 100
expect backlight 12
spin SELECT 3
tap OCT-
expect sleepfade 1
tap GLO
wait 30000
expect sleepgain 49
wait 30000
expect held 1
expect sleepblack 1
''')
