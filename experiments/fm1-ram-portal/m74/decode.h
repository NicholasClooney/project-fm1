U reg=op<128;
// Keep captured words separate from live field and bank patches.
const B *fields_end=p;
if(reg) {
    if(op<43) {
        index=op;
        base=word(p);
        p+=4;
    } else if(op!=43) {
        U bits=WIDE && op>=96?*p++:1u;
        base^=bits<<(op&31);
    }
}
U a=reg?4u*ble_rf_addr[index]:p[0];
U v=reg?base:rmw?last:p[1];
