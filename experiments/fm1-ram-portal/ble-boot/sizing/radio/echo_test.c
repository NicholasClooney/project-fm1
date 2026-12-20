/* Compiled alongside the fm1-base fake central in the temporary copy. */
int main(void)
{
    test_advertising();
    test_connect_ll();
    test_gatt();
    uint8_t packet[23] = {0x52, 14, 0};
    int n;
    for (int i = 3; i < 23; i++)
        packet[i] = (uint8_t)(i * 19);
    check("no echo before subscription", !c_att(packet, 23, &n));
    const uint8_t *r = c_att((const uint8_t[]){0x12, 15, 0, 1, 0}, 5, &n);
    check("subscribe", r && n == 1 && r[0] == 0x13);
    check("ignore empty write", !c_att(packet, 3, &n));
    for (int size = 4; size <= 23; size++) {
        r = c_att(packet, size, &n);
        check("notification echoes handle and bytes",
              r && n == size && r[0] == 0x1b && !memcmp(r + 1, packet + 1, n - 1));
    }
    c_att((const uint8_t[]){0x12, 15, 0, 0, 0}, 5, &n);
    check("no echo after unsubscribe", !c_att(packet, 23, &n));
    return fails != 0;
}
