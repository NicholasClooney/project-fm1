"""keep_table.py and keep_seal.py: the placement table for the flasher's keep variants, and the seal."""
import copy
import unittest
import zlib

import keep_seal
import keep_table

SHA = "ab" * 32


def table(**ver):
    entry = {"sha256": SHA, "name": "x", "version": "1", "reviewed": True,
             "packed": {"status": "ok", "slot": "0x000CE000", "sectors": 14},
             "unpacked": {"status": "ok", "slot": "0x000BD000", "sectors": 31}}
    entry.update(ver)
    return {"schema": 1, "sizes": {"packed": {"bytes": 57344, "sectors": 14},
                                    "unpacked": {"bytes": 126976, "sectors": 31}}, "versions": [entry]}


class Table(unittest.TestCase):
    def test_rows_and_generated_source(self):
        t = table()
        self.assertEqual(keep_table.rows(t, "unpacked"), (31, [(bytes.fromhex(SHA), 0xBD000)]))
        src = keep_table.generate(t, "packed")
        self.assertIn("pub const SECTORS", src)
        self.assertIn("0xce000", src.lower())

    def test_unsupported_has_no_row(self):
        t = table(unpacked={"status": "unsupported", "slot": None, "reason": "needs review"})
        self.assertEqual(keep_table.rows(t, "unpacked"), (31, []))

    def test_bad_tables_are_refused(self):
        for mutate in (
            lambda t: t["versions"][0]["unpacked"].update(slot="0x000BD100"),  # not sector aligned
            lambda t: t["versions"][0]["unpacked"].update(slot="0x00001000"),  # inside boot
            lambda t: t["versions"][0]["unpacked"].update(slot="0x00050000"),  # inside the firmware
            lambda t: t["versions"][0].update(sha256="ab"),  # short hash
            lambda t: t["versions"].append(copy.deepcopy(t["versions"][0])),  # duplicate hash
            lambda t: t["versions"][0]["unpacked"].update(sectors=30),  # not the table's size
        ):
            t = table()
            mutate(t)
            with self.assertRaises(Exception):
                keep_table.rows(t, "unpacked")


class Seal(unittest.TestCase):
    def app(self):
        body = bytearray((i * 7 + 3) % 251 for i in range(4000))
        body[100:112] = b"FM1-SEAL" + bytes(4)
        body[200:200 + 9] = b"FM1-FIXUP"
        body[209:200 + 280] = bytes(271)
        body[1000:1016] = keep_seal.TAG
        body[1016:1032] = bytes(16)
        return bytes(body) + keep_seal.trailer(bytes(body)), (990, 80)

    def test_sealed_and_restorable(self):
        app, data = self.app()
        out = keep_seal.seal(app, data)
        self.assertTrue(keep_seal.sealed(out))
        self.assertEqual(zlib.crc32(out[:-8]), keep_seal.SEAL)
        self.assertEqual(len(out), len(app))

    def test_refuses_a_missing_marker_or_a_request_outside_data(self):
        app, data = self.app()
        with self.assertRaises(ValueError):
            keep_seal.seal(app, (10, 50))  # the request record is not inside .data
        with self.assertRaises(ValueError):
            keep_seal.seal(app[:-8] + bytes(8), data)  # no good trailer


if __name__ == "__main__":
    unittest.main()
