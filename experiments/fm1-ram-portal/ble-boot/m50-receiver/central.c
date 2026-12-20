int main(void) {
    test_advertising();
    test_connect_ll();
    test_gatt();
    int n;
    uint8_t p[] = {0x12, 14, 0, 1, 0, 0, 0, 42, 0x3e, 0x75};
    const uint8_t *r;
    for (int i = 0; i < 2; ++i) {
        r = c_att(p, sizeof p, &n);
        check("write and retry", r && n == 1 && r[0] == 0x13);
    }
    p[7] ^= 1;
    r = c_att(p, sizeof p, &n);
    check("bad CRC", r && n == 5 && r[0] == 1 && r[4] == 0x80);
    return fails != 0;
}
