"""Host-only counterexamples. No target addresses are dereferenced."""

import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "radio"))
from model import Block, layout, vector_write

TOP = 0x80000
VECTORS = TOP - 128 * 4
UPDATE = VECTORS - 128
BLE = (29, 45)


def words(start, size):
    return set(range(start, start + size, 4))


def reset_cuts(install, restore):
    """Words different from entry if retained at each operation boundary."""
    table = list(range(128))  # distinct synthetic entry cookies
    original = table.copy()
    yield set()
    for index in install:
        table[index] = -1
        yield {i for i in range(128) if table[i] != original[i]}
    for index in restore:
        table[index] = original[index]
        yield {i for i in range(128) if table[i] != original[i]}


class Ownership(unittest.TestCase):
    def test_sdk_regions(self):
        for tlb in (0, 8192):
            ram_size = VECTORS - tlb - 52 - 128
            self.assertEqual(tlb + ram_size, 0x7FD4C)
            self.assertEqual(tlb + ram_size + 52, 0x7FD80)
        self.assertEqual(0x7C000 + 0x3D50, UPDATE - 48)  # fm1-base NOINIT

    def test_named_aliases(self):
        # SPEC §6.1, offsets relative to R. Include rescue over status/request.
        named = set()
        for offset, size in ((0, 16), (8, 80), (136, 24), (160, 32),
                             (216, 8), (224, 4)):
            named.update(words(UPDATE + offset, size))
        aliases = {i for i in range(128) if VECTORS + i * 4 in named}
        self.assertEqual(aliases, set(range(2, 16)) | {22, 23, 24})
        self.assertTrue(aliases.isdisjoint(BLE))
        self.assertEqual([VECTORS + 4*i for i in BLE], [0x7FE74, 0x7FEB4])

    def test_first_store_stays_blocked(self):
        for index in range(128):
            with self.assertRaisesRegex(Block, "reserved"):
                vector_write(index)
        with self.assertRaisesRegex(Block, "reserved"):
            vector_write(0, 128)

    def test_two_word_loan(self):
        for install in itertools.permutations(BLE):
            for restore in itertools.permutations(BLE):
                cuts = list(reset_cuts(install, restore))
                self.assertEqual(cuts, [set(), {install[0]}, set(BLE),
                                        {restore[1]}, set()])

    def test_full_init_then_restore_only_ble(self):
        cuts = list(reset_cuts(range(128), BLE))
        self.assertIn(2, cuts[3])  # r0's pointee already damaged
        self.assertEqual(cuts[-1], set(range(128)) - set(BLE))

    def test_private_shadow_does_not_redirect_dispatch(self):
        # Adjacent to round 2's hypothetical DMA window, aligned to 512.
        spans = layout({"boot": (0x2000, 4192), "dma": (0x3060, 1508),
                        "shadow": (0x3800, 512)})
        lo, hi = spans["shadow"]
        for index in BLE:
            self.assertNotIn(VECTORS + 4*index, range(lo, hi))
        with self.assertRaisesRegex(Block, "overlaps"):
            layout({"shadow": (0x3600, 512), "dma": (0x3060, 1508)})
