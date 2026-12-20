# SPDX-License-Identifier: MIT
"""Loopback checks against the same poll function used on target."""
import os
import socket
import subprocess
import sys
from urllib.parse import urlsplit
import zlib

from playwright.sync_api import expect, sync_playwright


def check_http(url, data, receipt):
    parts = urlsplit(url)

    def request(head, body=b""):
        with socket.create_connection((parts.hostname, parts.port), timeout=5) as sock:
            sock.sendall(head.encode() + b"\r\n\r\n" + body)
            sock.shutdown(socket.SHUT_WR)
            msg = sock.makefile("rb").read()
        headers, body = msg.split(b"\r\n\r\n", 1)
        assert b"Cache-Control: no-store" in headers and b"Connection: close" in headers
        return int(headers.split()[1]), body

    post = "POST /probe HTTP/1.1"
    key = "X-FM1: " + parts.fragment
    length = "Content-Length: 4096"
    good = f"{post}\r\n{key}\r\n{length}"
    assert request(good, data) == (200, receipt)
    assert request(good, data[:-1])[0] == 400
    pattern = bytes(range(256)) * 4096
    for n in (1, 4095, 4097, 204800, 1048575, 1048576):
        body = pattern[:n]
        expected = b'{"bytes":%d,"crc32":"%08x"}' % (n, zlib.crc32(body))
        assert request(good.replace("4096", str(n)), body) == (200, expected)
    for path in ("backup", "info", "check", "sector/0/0", "apply", "probe?x"):
        for verb in ("GET", "POST"):
            assert request(good.replace("POST /probe", f"{verb} /{path}"))[0] == 404
    for auth in ("", "\r\nX-FM1: 00000000", "\r\nX-FM1: STALEKEY"):
        assert request(f"{post}\r\n{length}{auth}")[0] == 403
    for value in ("0", "1048577", "4294967296", "+4096", "-1", ""):
        assert request(good.replace("4096", value))[0] in (400, 413)
    assert request(f"{post}\r\n{key}")[0] == 400
    for head in (good, "GET / HTTP/1.1"):
        for extra in ("Transfer-Encoding: chunked", "A: 1\r\na: 2", "bad header",
                      "Content-Length: 1", "A: " + "x" * 2048):
            assert request(head + "\r\n" + extra)[0] == 400


def check_page(url, data, receipt):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get(
            "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            headless=True, args=["--disable-background-networking"])
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
        page.goto(url)
        assert page.evaluate("document.documentElement.scrollWidth <= 390")
        expect(page.get_by_text("局域网内明文传输", exact=False)).to_be_visible()
        expect(page.get_by_text("仅测试传输，不写入设备")).to_be_visible()
        button = page.locator("#send")
        mode = page.locator("select")
        expect(button).to_have_text("发送 4 KiB 测试数据")
        status = page.get_by_role("status")
        sent = []
        page.on("request", lambda r: sent.append(r) if r.method == "POST" else None)
        button.evaluate("b=>{b.click();if(!b.disabled)throw Error();b.click()}")
        expect(status).to_contain_text("校验成功 · 4096 字节 · CRC32 a2912082")
        assert len(sent) == 1 and sent[0].post_data_buffer == data
        assert sent[0].headers["x-fm1"] == urlsplit(url).fragment
        assert sent[0].url == url.split("#")[0] + "probe"

        for body in (receipt.replace(b"4096", b"4095"), receipt.replace(b"a291", b"0000"), b"{"):
            page.route("**/probe", lambda route: route.fulfill(status=200, body=body), times=1)
            button.click()
            expect(status).to_contain_text("校验失败" if body != b"{" else "无法确认")
        page.route("**/probe", lambda route: route.fulfill(status=409), times=1)
        button.click()
        expect(status).to_contain_text("HTTP 409")
        def verify(body):
            before = len(sent)
            button.click()
            expect(status).to_have_text(
                f"校验成功 · {len(body)} 字节 · CRC32 {zlib.crc32(body):08x}", timeout=15000)
            assert len(sent) == before + 1 and sent[-1].post_data_buffer == body
            assert sent[-1].headers["x-fm1"] == urlsplit(url).fragment
            assert sent[-1].url == url.split("#")[0] + "probe"
            expect(page.locator("#stats")).to_contain_text(f"{len(body)} / {len(body)} 字节")
            expect(page.locator("#stats")).to_contain_text("KiB/s")
            expect(page.locator("#stats")).to_contain_text("秒")

        for n in (204800, 1048576):
            mode.select_option(str(n))
            verify(bytes(range(256)) * (n // 256))

        mode.select_option("file")
        before = len(sent)

        def select(body):
            page.set_input_files("input", dict(name="sample", mimeType="application/octet-stream",
                                                buffer=body))

        for size in (0, 1048577):
            select(bytes(size))
            expect(button).to_be_disabled()
        assert len(sent) == before
        for size in (1, 1048576):
            edge = bytes(size)
            select(edge)
            expect(status).to_contain_text("等待发送")
            assert len(sent) == before
            verify(edge)
            before = len(sent)
        sample = b"\xff\x00\x13" * 1763
        select(sample)
        expect(status).to_contain_text("等待发送")
        assert len(sent) == before
        verify(sample)

        def drop(route):
            assert route.fetch().status == 200
            route.abort()

        page.route("**/probe", drop, times=1)
        button.click()
        expect(status).to_contain_text("无法确认")
        expect(button).to_have_text("从头重试")
        verify(sample)

        # Hold a real success callback, cancel, then release it during a new upload.
        page.evaluate("""() => {
            const proto=XMLHttpRequest.prototype, send=proto.send
            proto.send=function(body){
                proto.send=send
                const done=this.onload
                this.onload=()=>{window.late=done}
                send.call(this,body)
            }
        }""")
        button.click()
        page.wait_for_function("typeof window.late==='function'")
        expect(status).to_contain_text("等待设备回执")
        page.locator("#cancel").click()
        expect(status).to_contain_text("已取消")
        expect(button).to_have_text("从头重试")
        button.evaluate("b=>{b.click();window.late();if(!b.disabled)throw Error()}")
        expect(status).to_contain_text("校验成功")
        assert sent[-1].post_data_buffer == sample

        # Cancel while the network request is outstanding, then re-send every byte.
        held = []
        page.route("**/probe", lambda route: held.append(route), times=1)
        with page.expect_request("**/probe"):
            button.click()
        page.locator("#cancel").click()
        expect(status).to_contain_text("已取消")
        assert held
        held[0].abort()
        verify(sample)
        assert page.evaluate("document.documentElement.scrollWidth <= 390")
        page.goto(url.split("#")[0] + "#STALEKEY")
        button.click()
        expect(status).to_contain_text("重新扫描")
        browser.close()


if __name__ == "__main__":
    data = bytes(range(256)) * 16
    receipt = b'{"bytes":4096,"crc32":"%08x"}' % zlib.crc32(data)
    with subprocess.Popen([sys.argv[1]], stdout=subprocess.PIPE, text=True) as host:
        try:
            url = host.stdout.readline().strip()
            check_http(url, data, receipt)
            check_page(url, data, receipt)
            print("loopback and 390px headless browser passed")
        finally:
            host.terminate()
