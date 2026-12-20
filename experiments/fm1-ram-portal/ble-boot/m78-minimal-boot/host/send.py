#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["bleak>=0.22"]
# ///
"""M78 test sender: the one host entry point for the minimal-boot RAM test.

Finds the FM-1 advertising as "FM1-M78", connects, and writes the stub payload
to the stage's GATT characteristic (0xFFF1) in 16 byte chunks. Each write is a
4 byte little-endian offset followed by data, with an ATT write request, so the
device acknowledges every chunk. The device verifies SHA-256 and shows it on
screen. Nothing is read back.

    uv run ble-boot/m78-minimal-boot/host/send.py            # send the stub
    uv run ble-boot/m78-minimal-boot/host/send.py --dry-run  # print only
    python3 -m unittest discover -s ble-boot/m78-minimal-boot/host   # tests
"""
import argparse
import asyncio
import hashlib
import struct
import sys

DEVICE_NAME = "FM1-M78"
SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000fff1-0000-1000-8000-00805f9b34fb"
CHUNK = 16  # ATT MTU 23: 3 byte header + 4 byte offset + 16 data = 23
STUB_LENGTH = 1024


def stub_payload(length=STUB_LENGTH):
    """Known bytes. The build script pins their SHA-256 into the image."""
    return bytes((i * 7 + 3 + (i >> 8)) & 255 for i in range(length))


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def chunk_writes(payload, size=CHUNK):
    """Yield the characteristic values: u32 LE offset then up to size data bytes."""
    if size < 1 or size > CHUNK:
        raise ValueError("chunk size must be 1..%d" % CHUNK)
    for offset in range(0, len(payload), size):
        yield struct.pack("<I", offset) + payload[offset:offset + size]


async def send_payload(transport, payload, retries=3, progress=None):
    """Write every chunk through transport.write(value). A failed write is
    retried with the same value: the device accepts a repeat of its last chunk."""
    total = 0
    for value in chunk_writes(payload):
        for attempt in range(retries + 1):
            try:
                await transport.write(value)
                break
            except Exception:
                if attempt == retries:
                    raise
        total += len(value) - 4
        if progress:
            progress(total, len(payload))
    return sha256_hex(payload)


class BleakTransport:
    """Real transport. bleak is imported late so tests need no BLE stack."""

    def __init__(self, name=DEVICE_NAME, timeout=20.0):
        self.name, self.timeout, self.client = name, timeout, None

    async def __aenter__(self):
        from bleak import BleakClient, BleakScanner
        device = await BleakScanner.find_device_by_name(self.name, timeout=self.timeout)
        if device is None:
            raise RuntimeError("no device advertising %r within %.0f s" % (self.name, self.timeout))
        print("found", device.name, device.address)
        self.client = BleakClient(device, timeout=self.timeout)
        await self.client.connect()
        print("connected")
        return self

    async def __aexit__(self, *exc):
        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass

    async def write(self, value):
        await self.client.write_gatt_char(CHAR_UUID, value, response=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="print length and SHA-256, no Bluetooth")
    ap.add_argument("--name", default=DEVICE_NAME)
    ap.add_argument("--timeout", type=float, default=20.0)
    args = ap.parse_args(argv)
    payload = stub_payload()
    print("payload %d bytes sha256 %s" % (len(payload), sha256_hex(payload)))
    if args.dry_run:
        return 0

    def progress(done, total):
        if done == total or done % 256 == 0:
            print("sent %d/%d" % (done, total))

    async def run():
        async with BleakTransport(args.name, args.timeout) as t:
            await send_payload(t, payload, progress=progress)

    asyncio.run(run())
    print("done: the screen should be green if the SHA-256 matched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
