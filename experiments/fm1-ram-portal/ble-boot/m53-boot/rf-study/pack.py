from binascii import crc_hqx
import struct


def pack(data):
    stream = bytearray()
    literals = bytearray()

    def flush():
        if literals:
            stream.append(len(literals)-1)
            stream.extend(literals)
            literals.clear()

    pos = 0
    while pos < len(data):
        best = distance = 0
        for back in range(1, min(256, pos)+1):
            n = 0
            while n < min(128, len(data)-pos) and data[pos+n] == data[pos+n-back]:
                n += 1
            if n > best:
                best, distance = n, back
        if best >= 3:
            flush()
            stream.extend((127+best, distance-1))
            pos += best
        else:
            literals.append(data[pos])
            pos += 1
            if len(literals) == 128:
                flush()
    flush()
    return struct.pack('<HHH', len(stream)+6, len(data), crc_hqx(data, 0)) + stream
