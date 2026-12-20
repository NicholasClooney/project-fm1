"""One-shot synthetic APP1 transaction. No address dereferences or callbacks."""
from binascii import crc_hqx
from dataclasses import dataclass
from hashlib import sha256

BASE, LIMIT, CAP = 0x30000, 0x7f000, 131072
ORDER = ('stop_input', 'stop_schedule', 'mask', 'handlers_idle', 'dma_idle',
         'rf_off', 'clear_pending', 'restore_ownership', 'release_timer',
         'watchdog_off', 'lsb60', 'validate', 'sync', 'spy')


@dataclass(frozen=True)
class Policy:
    version: int
    length: int
    digest: bytes
    # Trusted exclusive ranges for BSS, DMA, stack, in that order.
    runtime: tuple


class Refusal(ValueError):
    pass


class Transaction:
    def require(self, ok):
        if not ok:
            self.rescue = True
            self.offset = 0
            raise Refusal("discard and quarantine")

    def __init__(self, policy, epoch):
        self.rescue = False
        self.offset = self.phase = self.calls = self.tick = 0
        self.epoch, self.policy = epoch, policy
        self.require(type(epoch) is int and epoch > 0 and
                     type(policy.version) is int and policy.version > 0 and
                     type(policy.length) is int and 16 <= policy.length <= CAP and
                     type(policy.digest) is bytes and len(policy.digest) == 32 and
                     type(policy.runtime) is tuple and len(policy.runtime) == 3)
        spans = [(BASE, BASE + policy.length)]
        for pair in policy.runtime:
            self.require(type(pair) is tuple and len(pair) == 2 and
                         all(type(x) is int for x in pair))
            low, high = pair
            self.require(BASE <= low < high <= LIMIT and low % 4 == 0 and
                         all(high <= a or low >= b for a, b in spans))
            spans.append(pair)
        self.ram = bytearray([0xa5]) * CAP

    def write(self, epoch, offset, chunk):
        self.require(not self.rescue and not self.phase and epoch == self.epoch and
                     type(offset) is int and offset == self.offset and
                     type(chunk) is bytes and 1 <= len(chunk) <= 16 and
                     len(chunk) <= self.policy.length - offset)
        self.offset += len(chunk)
        self.ram[offset:self.offset] = chunk

    def validate(self):
        image = bytes(self.ram[:self.offset])
        self.require(len(image) == self.policy.length and image[-8:-4] == b'APP1' and
                     image[-2:] == b'\x01\x01' and
                     crc_hqx(image[:-8], 0) == int.from_bytes(image[-4:-2], 'little') and
                     sha256(image).digest() == self.policy.digest)

    def observe(self, epoch, tick, event, *, confirmed, fault=None):
        # Zero retries. Any reset, late write, pending IRQ, or unknown evidence
        # must be supplied as a fault or missing confirmation.
        self.require(not self.rescue and epoch == self.epoch and
                     self.offset == self.policy.length and self.phase < len(ORDER) and
                     event == ORDER[self.phase] and confirmed is True and fault is None and
                     type(tick) is int and self.tick <= tick < 500)
        self.tick = tick
        self.phase += 1
        if event in ('validate', 'spy'):
            self.validate()
        if event == 'spy':
            self.calls += 1
            self.rescue = True  # simulated immediate return
            self.offset = 0
            return 0x01c30000, 60
