from playwright.sync_api import sync_playwright
with sync_playwright() as w:
 b=w.chromium.launch(channel='msedge')
 p=b.new_page()
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_default_timeout(12000)
 for width in [1440,820,390]:
  p.set_viewport_size(dict(width=width,height=900))
  p.goto('http://127.0.0.1:8893/')
  p.wait_for_selector('#scene circle')
  for theme in ['dark','light']:
   if p.locator('html').get_attribute('data-theme')!=theme:
    p.click('#theme')
   p.reload()
   assert p.locator('html').get_attribute('data-theme')==theme
   assert p.evaluate('document.documentElement.scrollWidth')<=width
  if width != 820: p.click('#theme')
  p.click('#compare')
  p.locator('[data-go="monitoring"]').first.focus()
  p.keyboard.press('Enter')
  p.fill('#prompt-input',' ')
  p.click('#run-monitor')
  assert not p.locator('#prompt-input').evaluate('e=>e.checkValidity()')
  p.fill('#prompt-input','Explain what photosynthesis is in two or three sentences.')
  for mode,label in [('normal','Known answer passed'),('degraded_quality','Expected concepts missing')]:
   p.select_option('#mode-select',mode)
   p.click('#run-monitor')
   p.get_by_text(label,exact=True).wait_for()
  for name in ['overview','monitoring','investigation','evidence','judge-demo']:
   p.click('[data-panel="'+name+'"]')
   p.wait_for_selector('#'+name)
   p.click('#theme')
   p.click('#theme')
   print(width,name,p.evaluate('document.documentElement.scrollWidth'))
   assert p.evaluate('document.documentElement.scrollWidth')<=width
   if name=='evidence':
    p.click('#export-evidence')
    p.click('#verify-export')
    p.wait_for_selector('#global-status:text("Signed evidence verifies")')
    p.click('#tamper-export')
    p.wait_for_selector('#global-status:text("Altered copy rejected")')
  p.click('#run-scenario')
  p.click('#demo-result button')
  p.wait_for_selector('#demo-result a')
  p.click('#reset')
  assert p.locator('#progress').get_attribute('value')=='1'
  p.route('**/api/status',lambda route:route.abort())
  p.click('#refresh-status')
  p.wait_for_selector('#global-status:text("Connection lost")')
  p.unroute('**/api/status')
  p.click('#refresh-status')
  p.wait_for_selector('#global-status:text("Local ledger verified")')
 assert not errors, errors
