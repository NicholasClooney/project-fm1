# SPDX-License-Identifier: MIT
"""Loopback checks against the same poll function used on target."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from queue import Queue
import socket
import subprocess
import sys
from threading import Event, Thread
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
        lengths = [line for line in headers.split(b"\r\n")
                   if line.lower().startswith(b"content-length:")]
        assert lengths == [b"Content-Length: %d" % len(body)]
        request.headers = headers
        return int(headers.split()[1]), body

    post = "POST /probe HTTP/1.1"
    key = "X-FM1: " + parts.fragment
    length = "Content-Length: 4096"
    good = f"{post}\r\n{key}\r\n{length}"
    assert request(good, data) == (200, receipt)
    assert request(good, data[:-1])[0] == 400
    pattern = bytes(range(256)) * 4096
    for n in (1, 4095, 4097, 204800, 262144, 524288, 786432, 1048575, 1048576):
        body = pattern[:n]
        expected = b'{"bytes":%d,"crc32":"%08x"}' % (n, zlib.crc32(body))
        assert request(good.replace("4096", str(n)), body) == (200, expected)
        lines = request.headers.decode().split("\r\n")
        assert lines.count(f"X-FM1-Bytes: {n}") == 1
        assert lines.count(f"X-FM1-CRC32: {zlib.crc32(body):08x}") == 1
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


def check_framing(browser):
    """Gate the actual TCP close independently of the response bytes."""
    pattern = bytes(range(256)) * 4096
    plans = Queue()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != "/":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Connection", "close")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(Path(__file__).with_name("index.html").read_bytes())

        def do_POST(self):
            response, received, start_reply, written, release = plans.get(timeout=15)
            received.put((self.path, self.headers.get("X-FM1"),
                          self.rfile.read(int(self.headers["Content-Length"]))))
            self.close_connection = True
            if not start_reply.wait(30):
                return
            for start in range(0, len(response), 7):
                self.wfile.write(response[start:start + 7])
            written.set()
            release.wait(60)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        page = browser.new_page()
        try:
            page.goto(f"http://127.0.0.1:{server.server_port}/#TEST_123")
            status = page.get_by_role("status")
            button = page.locator("#send")
            page.evaluate("""() => {
                const proto=XMLHttpRequest.prototype, send=proto.send
                proto.send=function(body){
                    window.loaded=0
                    window.request=this
                    this.onprogress=e=>window.loaded=e.loaded
                    send.call(this,body)
                }
            }""")

            def post(with_length, cut=None, timeout=False):
                received, start_reply, written, release = Queue(), Event(), Event(), Event()
                headers = (b"HTTP/1.1 200 OK\r\nConnection: close\r\n"
                           b"Cache-Control: no-store\r\nContent-Type: application/json\r\n")
                if with_length:
                    headers += b"Content-Length: %d\r\n" % len(receipt)
                payload = receipt[:cut]
                plans.put((headers + b"\r\n" + payload, received, start_reply, written, release))
                try:
                    button.click()
                    assert received.get(timeout=15) == ("/probe", "TEST_123", body)
                    expect(status).to_contain_text("等待设备回执响应头")
                    start_reply.set()
                    assert written.wait(15)
                    if with_length and cut is None:
                        expect(status).to_have_text(success)
                    else:
                        if payload:
                            page.wait_for_function("n=>window.loaded===n", arg=len(payload))
                            expect(status).to_contain_text("等待完整回执正文")
                        else:
                            # Chrome may buffer headers until the first body byte.
                            expect(status).to_contain_text("等待")
                        expect(button).to_be_disabled()
                        if timeout:
                            page.evaluate("window.request.timeout=1")
                            label = "等待完整回执正文" if payload else ""
                            expect(status).to_contain_text(label + "超时，传输未确认")
                            expect(button).to_have_text("从头重试")
                            return
                finally:
                    start_reply.set()
                    release.set()
                if cut is None:
                    expect(status).to_have_text(success)
                else:
                    expect(button).to_have_text("从头重试")
                    expect(status).to_contain_text("无法确认")

            for n in (4096, 204800, 262144, 524288, 786432, 1048575, 1048576):
                page.locator("select").select_option(str(n))
                body = pattern[:n]
                crc = zlib.crc32(body)
                receipt = b'{"bytes":%d,"crc32":"%08x"}' % (n, crc)
                success = f"设备回执校验成功 · {n} 字节 · CRC32 {crc:08x}"
                post(False)
                post(False, timeout=True)
                post(True)
                for cut in (0, -1):
                    post(True, cut, timeout=True)
                    post(True, cut)
                    post(True)
                print(f"{n} bytes: close vs length, missing/truncated and retry passed", flush=True)
        finally:
            page.close()
            server.shutdown()


def check_header_receipt(browser):
    """The receipt in the response headers confirms the page even if the body never arrives."""
    n = 262144
    body = bytes(range(256)) * 1024
    crc = zlib.crc32(body)
    receipt = b'{"bytes":%d,"crc32":"%08x"}' % (n, crc)
    plans = Queue()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Connection", "close")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(Path(__file__).with_name("index.html").read_bytes())

        def do_POST(self):
            headers, payload, release = plans.get(timeout=15)
            self.rfile.read(int(self.headers["Content-Length"]))
            self.close_connection = True
            self.wfile.write(b"HTTP/1.1 200 OK\r\nConnection: close\r\nCache-Control: no-store\r\n"
                             b"Content-Type: application/json\r\n" + headers
                             + b"Content-Length: %d\r\n\r\n" % len(receipt) + payload)
            self.wfile.flush()
            release.wait(60)

    good = b"X-FM1-Bytes: %d\r\nX-FM1-CRC32: %08x\r\n" % (n, crc)
    wrong_crc = b"X-FM1-Bytes: %d\r\nX-FM1-CRC32: %08x\r\n" % (n, crc ^ 1)
    wrong_bytes = b"X-FM1-Bytes: %d\r\nX-FM1-CRC32: %08x\r\n" % (n - 1, crc)
    wrong_body = b'{"bytes":%d,"crc32":"%08x"}' % (n, crc ^ 1)
    success = f"设备回执校验成功 · {n} 字节 · CRC32 {crc:08x}"
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        page = browser.new_page()
        try:
            page.goto(f"http://127.0.0.1:{server.server_port}/#TEST_123")
            page.locator("select").select_option(str(n))
            status = page.get_by_role("status")
            button = page.locator("#send")

            def run(headers, payload):
                release = Event()
                plans.put((headers, payload, release))
                button.click()
                return release

            # Headers and one body byte (Chrome holds headers until a body byte), the rest never arrives.
            release = run(good, receipt[:1])
            try:
                expect(status).to_have_text(success)
                expect(button).to_have_text("再次发送")
                expect(button).to_be_enabled()
            finally:
                release.set()
            # Headers and the whole body: the same text, nothing changes later.
            release = run(good, receipt)
            try:
                expect(status).to_have_text(success)
                page.wait_for_timeout(300)
                expect(status).to_have_text(success)
            finally:
                release.set()
            # Headers confirm, then a body that disagrees is shown as a mismatch.
            release = run(good, wrong_body)
            try:
                expect(status).to_contain_text("回执正文与之不一致")
                expect(button).to_have_text("从头重试")
            finally:
                release.set()
            # Headers that disagree with the data never confirm.
            for headers in (wrong_crc, wrong_bytes):
                release = run(headers, receipt)
                try:
                    expect(status).to_have_text("校验失败，回执不匹配")
                    expect(button).to_have_text("从头重试")
                finally:
                    release.set()
            print("header receipt: confirmed without body, mismatches shown", flush=True)
        finally:
            page.close()
            server.shutdown()


def check_page(url, data, receipt):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get(
            "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            headless=True, args=["--disable-background-networking"])
        check_framing(browser)
        check_header_receipt(browser)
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
            expect(status).to_contain_text("校验失败" if body != b"{" else "回执异常")
        page.route("**/probe", lambda route: route.fulfill(status=409), times=1)
        button.click()
        expect(status).to_contain_text("HTTP 409")

        def verify(body):
            before = len(sent)
            button.click()
            expect(status).to_have_text(
                f"设备回执校验成功 · {len(body)} 字节 · CRC32 {zlib.crc32(body):08x}", timeout=15000)
            assert len(sent) == before + 1 and sent[-1].post_data_buffer == body
            assert sent[-1].headers["x-fm1"] == urlsplit(url).fragment
            assert sent[-1].url == url.split("#")[0] + "probe"
            expect(page.locator("#stats")).to_contain_text(f"{len(body)} / {len(body)} 字节")
            expect(page.locator("#stats")).to_contain_text("KiB/s")
            expect(page.locator("#stats")).to_contain_text("秒")

        pattern = bytes(range(256)) * 4096
        for n in (204800, 262144, 524288, 786432, 1048575, 1048576):
            mode.select_option(str(n))
            expect(status).to_have_text(f"{n} 字节，等待发送")
            verify(pattern[:n])

        # Inject upload and pre-header timeouts without waiting two minutes.
        for complete, label in [(False, "浏览器发送超时"), (True, "等待设备回执响应头超时")]:
            page.evaluate("""complete=>{
                const proto=XMLHttpRequest.prototype, send=proto.send
                proto.send=function(body){
                    proto.send=send
                    window.limit=this.timeout
                    this.upload.onprogress({loaded:complete?body.length:256})
                    this.ontimeout()
                    this.onload()
                }
            }""", complete)
            button.click()
            assert page.evaluate("window.limit") == 120000
            expect(status).to_have_text(label + "，传输未确认")
            expect(button).to_have_text("从头重试")
            verify(pattern)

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
        def hold_receipt():
            page.evaluate("""() => {
                window.late=null
                const proto=XMLHttpRequest.prototype, send=proto.send
                proto.send=function(body){
                    proto.send=send
                    // Hide the receipt headers: this holds the body-only confirmation path.
                    this.getResponseHeader=()=>null
                    const done=this.onload, progress=this.upload.onprogress
                    this.onload=()=>{window.late=()=>{done();progress({loaded:1})}}
                    send.call(this,body)
                }
            }""")
            button.click()
            page.wait_for_function("typeof window.late==='function'")
            expect(page.locator("input")).to_be_disabled()

        hold_receipt()
        expect(status).to_contain_text("已收到响应头，等待完整回执正文")
        expect(page.locator("#stats")).to_contain_text("浏览器已发送")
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
        check_changes(page, url, sent, select, verify, hold_receipt)
        browser.close()


def check_changes(page, url, sent, select, verify, hold_receipt):
    mode = page.locator("select")
    button = page.locator("#send")
    status = page.get_by_role("status")
    file = page.locator("input")
    key = urlsplit(url).fragment
    page.evaluate("""() => {
        window.posts=0
        const proto=XMLHttpRequest.prototype, send=proto.send
        proto.send=function(data){window.posts++;send.call(this,data)}
    }""")

    def change_hash(value):
        page.evaluate("""value=>new Promise(resolve=>{
            addEventListener('hashchange',()=>resolve(true),{once:true})
            location.hash=value
        })""", value)
        assert file.evaluate("f=>!f.files.length")
        expect(page.locator("#stats")).to_be_empty()
        expect(button).to_have_text("发送 4 KiB 测试数据")

    def choose(data):
        mode.select_option("file")
        select(data)

    before = len(sent)
    for bad in ("", "00000000", "abc", "a23456789", "1234567!"):
        change_hash(bad)
        choose(bytes(21))
        expect(status).to_contain_text("重新扫描")
        expect(button).to_be_disabled()
        button.evaluate("b=>b.click()")
    assert len(sent) == before and page.evaluate("posts") == 0

    change_hash("STALEKEY")
    button.click()
    expect(status).to_contain_text("重新扫描")
    expect(button).to_have_text("从头重试")

    def hold_read():
        choose(bytes(23))
        page.evaluate("""() => {
            File.prototype.arrayBuffer=function(){
                delete File.prototype.arrayBuffer
                return new Promise(resolve=>{window.releaseRead=()=>resolve(new ArrayBuffer(this.size))})
            }
        }""")
        button.click()
        expect(file).to_be_disabled()

    # Resolve the read in the same turn as the switch, before hashchange runs.
    before = page.evaluate("posts")
    hold_read()
    page.evaluate("""key=>new Promise(resolve=>{
        addEventListener('hashchange',()=>resolve(true),{once:true})
        location.hash=key
        window.releaseRead()
    })""", key)
    assert file.evaluate("f=>!f.files.length")
    assert page.evaluate("posts") == before
    expect(status).to_contain_text("等待发送")

    # Replace the File without dispatching change. Size alone cannot identify it.
    hold_read()
    page.evaluate("""() => {
        const dt=new DataTransfer()
        dt.items.add(new File([new Uint8Array(23).fill(9)],'sample'))
        document.querySelector('input').files=dt.files
        window.releaseRead()
    }""")
    expect(status).to_have_text("23 字节，等待发送")
    assert page.evaluate("posts") == before
    verify(bytes([9]) * 23)

    hold_read()
    page.evaluate("""() => {
        document.querySelector('select').value='4096'
        window.releaseRead()
    }""")
    expect(status).to_have_text("4096 字节，等待发送")
    assert page.evaluate("posts") == before + 1
    verify(bytes(range(256)) * 16)

    # A queued success and progress callback must not revive an old selection.
    for size in (11, 7):
        choose(bytes(7))
        hold_receipt()
        replacement = bytes([4]) * size
        select(replacement)
        page.evaluate("window.late()")
        expect(status).to_have_text(f"{size} 字节，等待发送")
        expect(page.locator("#stats")).to_be_empty()
        verify(replacement)

    choose(bytes(5))
    hold_receipt()
    change_hash("STALEKEY")
    page.evaluate("window.late()")
    expect(status).to_contain_text("等待发送")
    expect(page.locator("#stats")).to_be_empty()
    change_hash(key)
    verify(bytes(range(256)) * 16)
    mode.select_option("204800")
    expect(status).to_have_text("204800 字节，等待发送")
    hold_receipt()
    page.evaluate("document.querySelector('select').value='4096';window.late()")
    expect(status).to_have_text("4096 字节，等待发送")
    expect(page.locator("#stats")).to_be_empty()

    # Change the selection or session with a live request before a reply.
    for kind in ("file", "preset", "session"):
        held = []
        page.route("**/probe", lambda route: held.append(route), times=1)
        choose(bytes(23))
        before = page.evaluate("posts")
        with page.expect_request("**/probe"):
            button.click()
        with page.expect_event("requestfailed", predicate=lambda r: r.method == "POST"):
            if kind == "session":
                change_hash("STALEKEY")
            elif kind == "file":
                select(bytes([1]) * 23)
            else:
                mode.evaluate("""m=>{
                    m.value='204800'
                    m.dispatchEvent(new Event('change'))
                }""")
        held[0].abort()
        if kind == "session":
            change_hash(key)
        expect(status).to_contain_text("等待发送")
        expect(page.locator("#stats")).to_be_empty()
        assert page.evaluate("posts") == before + 1
    choose(bytes(37))
    verify(bytes(37))
    change_hash("STALEKEY")
    expect(status).to_contain_text("等待发送")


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
