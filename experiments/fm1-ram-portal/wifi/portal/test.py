from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 page.goto('http://127.0.0.1:18371/')
 for size in [0,3,204801]:
  if size: page.set_input_files('input',dict(name='test.bin',mimeType='application/octet-stream',buffer=b'a'*size))
  page.click('button')
  page.wait_for_function('!document.querySelector("button").disabled')
  t=page.inner_text('output')
  print(t)
  assert {0:'765f51ae',3:'f007732d',204801:'超出范围'}[size] in t
 b.close()
