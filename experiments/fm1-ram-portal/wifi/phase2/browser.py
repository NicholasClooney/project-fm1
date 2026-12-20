from playwright.sync_api import sync_playwright
import urllib.request,urllib.error,os
url='http://127.0.0.1:18371/'
for path in ['backup','info']:
 try:urllib.request.urlopen(url+path)
 except urllib.error.HTTPError as e:assert e.code==403
 else:raise AssertionError(path)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROME','/tmp/chromium'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 page.on('pageerror',lambda e:print(e))
 page.set_default_timeout(5000)
 page.goto(url+'#TEST_123')
 page.click('#b')
 page.wait_for_selector('#d')
 with page.expect_download() as dl:page.click('#d')
 data=dl.value.path().read_bytes()
 assert data==bytes(range(256))*4096
 for i in (0,1):
  page.set_input_files('#f',dict(name='USB.bin',mimeType='application/octet-stream',buffer=bytes([i])+data[1:]))
  page.wait_for_function('document.querySelector("#v").textContent.startsWith("'+('1 ' if i else '全部')+'")')
  print(page.inner_text('#v'))
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
 print(page.inner_text('#o'))
 b.close()
