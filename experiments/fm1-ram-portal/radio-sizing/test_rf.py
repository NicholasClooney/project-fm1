"""Compare the actual format-3 interpreter and scratch variants at the bus helpers."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from rf_trace import transform

CASES = ["base", "ramp", "slim", "delta", "ramp+slim", "ramp+slim+delta",
         "ramp+slim+span", "ramp+slim+burst", "ramp+slim+span+burst"]


def harness(chip):
    text = (chip / "fm1_ble_rf.h").read_text()

    def part(start, end):
        return text[text.index(start):text.index(end, text.index(start))]

    code = (Path(__file__).with_name("rf_mock.h").read_text()
            + part("#define FM1_RF_BURST_GROUPS", "#define FM1_RF_SECT_BT")
            + part("static struct fm1_ble_rf_stat fm1_ble_rf_stat;", "static uint32_t fm1_bbp(")
            + part("static uint8_t fm1_rf_cal_on;", "static struct fm1_rf_cal fm1_rfc;")
            + part("static uint8_t fm1_rfc_x187", "/* The Wi-Fi IQ")
            + part("static int fm1_rfc_is187", "/* §16.1 group 7")
            + part("static uint32_t fm1_rf_field", "#if FM1_RF_WIFI_IQ\n/* After"))
    return (code.replace('section(".ram_text"), ', '')
            .replace("FM1_RF_REG(a) = v;", 'LOG("reg",a,v,0); reg = v;')
            .replace("FM1_RF_REG(a[i]) = v[i];", 'LOG("burst",a[i],v[i],0);')
            .replace("fm1_ble_rf_section(p[pc + 1]);", 'LOG("section",p[pc+1],0,0); fm1_ble_rf_section(p[pc+1]);')
            .replace("trim[nt++] = p[pc + 1];", '{ LOG("field",p[pc+1],p[pc+2],0); trim[nt++] = p[pc + 1]; }')
            .replace("trim[nt++] = p[q + 1];", 'LOG("burstfield",p[q+1],0,0); trim[nt++] = p[q + 1];')
            .replace("while (p[q] == 0x8B) q += 3;", 'while (p[q] == 0x8B) { LOG("burstfield",p[q+1],0,0); q += 3; }')
            + """
int main(int argc, char **argv) {
    seed = atoi(argv[1]);
    reg = seed << 14;
    fm1_rf_cal_on = atoi(argv[2]);
    fm1_rfc.bank121 = seed & 127;
    uint8_t x[256];
    for (unsigned i=0; i<256; ++i) x[i] = seed*(i+1);
    fm1_ble_rf_run(x,x+32,x+64,x+96);
    LOG("end",fm1_ble_rf_stat.skipped,fm1_ble_rf_stat.trims,fm1_ble_rf_stat.delay_us);
    return fm1_ble_rf_stat.ops != 3454 || fm1_ble_rf_stat.delay_us != 157 ||
           fm1_ble_rf_stat.trims != 101 || fm1_ble_rf_stat.skipped != 3537 ||
           fm1_rfc_scanned != fm1_rf_cal_on || fm1_rfc_trimmed != fm1_rf_cal_on ||
           fm1_ble_rf_stat.bad_op || fm1_ble_rf_stat.burst != 16 ||
           fm1_ble_rf_stat.lut_words != 512 || !fm1_ble_rf_stat.ran;
}
""")


def check(source):
    expected = {}
    for case in CASES:
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            root = Path(tmp)
            chip = root / "bsp/chip"
            chip.mkdir(parents=True)
            for file in ("fm1_ble_rf.h", "ble_rf_tables_v15.h"):
                shutil.copy(source / "bsp/chip" / file, chip)
            if case != "base":
                transform(root, case)
            test = chip / "trace.c"
            test.write_text(harness(chip))
            exe = root / "trace"
            subprocess.run(["cc", "-std=c11", "-O2", "-Wno-unused-value", test, "-o", exe], check=True)
            for seed in ("0", "1", "173"):
                for live in ("0", "1"):
                    output = subprocess.check_output([exe, seed, live])
                    if output != expected.setdefault((seed, live), output):
                        raise ValueError((case, seed, live))
            print(case, len(output.splitlines()), output.splitlines()[-1])


if __name__ == "__main__":
    check(Path(sys.argv[1]))
