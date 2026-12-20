"""Host model of the linked leaf's disassembly subset. No target execution."""
import hashlib
import operator
import re
import struct


def check(folder, raw):
    asm = (folder/'asm').read_text()
    assert len(re.findall(r'call -?\d+ <sha256_transform>', asm)) == 3
    leaf = asm.split('<sha256_transform>:\n')[1].split('\n\n')[0]
    lines = leaf.splitlines()
    code = {int(line.split(':')[0], 16): line.split('\t')[-1] for line in lines}
    start = min(code)
    ops = list(code.values())
    assert ops[:2] == ['[--sp] = {r15-r4}', 'sp += -256']
    assert ops[-3:] == ['sp += 256', '{r15-r4} = [sp++]', 'rts']
    k, = re.findall(r'^\s*([0-9a-f]+)\s+\w+\s+100\s+1\s+k$', (folder/'link.map').read_text(), re.M)
    k = int(k, 16)
    ctx, sp = 4096, 8192
    mask = 0xffffffff
    binary = {'+': operator.add, '^': operator.xor, '|': operator.or_, '&': operator.and_,
              '>>': operator.rshift, '<<': operator.lshift,
              '<>': lambda x, n: (x >> n) | (x << (32-n))}

    def block(state, data, src):
        # Model the balanced push/pop separately. No other access to saves.
        regs = {'r0': ctx, 'r1': src, 'sp': sp-304}
        words = {ctx+76+4*i: x for i, x in enumerate(state)}
        words.update({k+i: struct.unpack_from('<I', raw, k-0x1c02000+i)[0]
                      for i in range(0, 256, 4)})
        reads, writes = [], []
        pc = 2

        def value(s):
            return regs[s] if s in regs else int(s)

        def address(base, delta):
            a = regs[base]
            if delta == '++=4':
                regs[base] += 4
                return a
            return a + int(delta[1:])

        for _ in range(5000):
            if pc == len(ops)-3:
                break
            op = ops[pc]
            pc += 1
            branch = re.fullmatch(r'if \(--(r\d+) != 0\) goto (-?\d+) <sha256_transform\+0x(\w+)>', op)
            if branch:
                counter, disp, offset = branch.groups()
                target = start + int(offset, 16)
                assert target == list(code)[pc] + int(disp)
                regs[counter] -= 1
                if regs[counter]:
                    pc = list(code).index(target)
                continue
            store = re.fullmatch(r'\[(r\d+)(.+)\] = (r\d+)', op)
            if store:
                a = address(store[1], store[2])
                writes.append(a)
                words[a] = regs[store[3]]
                continue
            dst, assign, rhs = op.split(' ', 2)
            assert re.fullmatch(r'r(?:[0-9]|1[0-5])', dst)
            load = re.fullmatch(r'(b?)\[(r\d+)(.+)\]( \(u\))?', rhs)
            if load:
                a = address(load[2], load[3])
                if load[1]:
                    assert load[4] and src <= a < src+64
                    reads.append(a)
                    x = data[a-src]
                else:
                    x = words[a]
            elif ' ' in rhs:
                left, symbol, right = rhs.split()
                x = binary[symbol](value(left), value(right))
            else:
                x = value(rhs)
            regs[dst] = (x if assign == '=' else binary[assign[0]](regs[dst], x)) & mask
        else:
            raise AssertionError('loop bound')
        assert reads == list(range(src, src+64))
        assert writes == list(range(sp-304, sp-48, 4)) + list(range(ctx+76, ctx+108, 4))
        assert regs['sp'] == sp-304 and regs['r2'] == k+256
        return [words[ctx+76+i] for i in range(0, 32, 4)]

    for n in (0, 1, 3, 55, 56, 63, 64, 65, 119, 120, 255, 256):
        data = bytes(range(n))
        padded = data + b'\x80' + bytes((55-n) % 64) + struct.pack('>Q', n*8)
        state = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]
        for i in range(0, len(padded), 64):
            state = block(state, padded[i:i+64], ctx if i else 1025+n%4)
        assert struct.pack('>8I', *state) == hashlib.sha256(data).digest()
    print('PASS linked leaf model, 12 lengths, alias and alignment, bounded reads/writes')
