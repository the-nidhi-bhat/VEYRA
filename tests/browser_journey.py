from playwright.sync_api import sync_playwright
with sync_playwright() as w:
 b=w.chromium.launch(channel='msedge')
 p=b.new_page(color_scheme="light", reduced_motion="reduce")
 p.goto('http://127.0.0.1:8909/')
 assert p.locator('html').get_attribute('data-theme') == 'light'
 p.click('#help')
 p.click('#quick-tour')
 p.click('#tour-skip')
 p.wait_for_selector('#judge-demo')
 p.route('**/api/status',lambda route:route.fulfill(json={"verified":False,"demo_scenarios":[],"recent":[]}))
 p.click('#refresh-status')
 p.wait_for_selector('#global-status:text("Ledger verification failed")')
 assert p.locator('#export-evidence').is_disabled()
 assert p.locator('.sample').count()==0
 p.unroute('**/api/status')
 p.route('**/api/status',lambda route:route.fulfill(body="invalid"))
 p.click('#refresh-status')
 p.wait_for_selector('#global-status:text("Unreadable server response")')
 p.unroute('**/api/status')
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_default_timeout(30000)
 for width in [1440,1024,768,390,360]:
  p.set_viewport_size(dict(width=width,height=900))
  p.goto('http://127.0.0.1:8909/')
  p.locator('#scene').scroll_into_view_if_needed()
  p.wait_for_selector('#scene circle')
  for theme in ['dark','light']:
   if p.locator('html').get_attribute('data-theme')!=theme:
    p.click('#theme')
   p.reload()
   assert p.locator('html').get_attribute('data-theme')==theme
   assert p.evaluate('document.documentElement.scrollWidth')<=width
   p.wait_for_function("Number(document.querySelector('#world-map').dataset.dotCount)>2000")
   print(width,theme,p.get_attribute('#world-map','data-dot-count'),p.evaluate('performance.now()'))
   if width in (1440,360):
    import tempfile
    p.screenshot(path=tempfile.gettempdir()+f'/veyra-{width}-{theme}.png')
  if width==1440:
   p.emulate_media(reduced_motion='no-preference')
   print('30 animation frames, ms',p.evaluate("""async()=> {
    const start=performance.now();
    for(let i=0;i<30;i++) await new Promise(requestAnimationFrame);
    return performance.now()-start;
   }"""))
   p.emulate_media(reduced_motion='reduce')
  p.click('#help')
  p.click('#quick-tour')
  p.click('#tour-next')
  p.click('#tour-back')
  p.keyboard.press('Escape')
  assert p.locator('#tour-tip').is_hidden()
  if width in (1440,360):
   if p.get_attribute('html','data-theme')!=('dark' if width==1440 else 'light'):
    p.click('#theme')
   p.click('#help')
   p.click('#quick-tour')
   p.select_option('#scenario-select','metadata_substitution')
   for i, action in enumerate([None,'#run-scenario',None,'.demo-reveal','#mode-select','#run-monitor',None,None,'#export-evidence','#verify-export',None]):
    p.wait_for_selector(f'#tour-progress:text("{i+1} OF 11")')
    if action=='#mode-select':
     p.select_option(action,'degraded_quality')
    elif action:
     assert p.is_disabled('#tour-next')
     p.click(action)
    p.click('#tour-next')
   assert p.evaluate("localStorage.getItem('veyra-tour-complete')")=='true'
  p.click('#help')
  p.click('#own-pace')
  p.click('[data-help="latency"]')
  p.keyboard.press('Escape')
  assert p.locator('[data-help="latency"]').evaluate('e=>e===document.activeElement')
  p.click('.brand')
  p.click('#compare')
  p.click('.tools [data-go="overview"]')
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
   if name=='overview':
    for key in ['quality','speed','alerts','behavior','latency']:
     p.select_option('#series',key)
     p.wait_for_selector('.sample')
   if name=='investigation':
    p.wait_for_selector('#alert-list .alert-card')
   if name=='evidence':
    p.click('#export-evidence')
    p.click('#verify-export')
    p.wait_for_selector('#global-status:text("Signed evidence verifies")')
    p.click('#tamper-export')
    p.wait_for_selector('#global-status:text("Altered copy rejected")')
  if width == 1440:
   p.select_option('#scenario-select','honest_provider')
   p.click('#run-scenario')
   p.click('#demo-result button')
   p.wait_for_selector('#demo-result a')
   p.click('#reset')
  p.select_option('#scenario-select','metadata_substitution')
  p.click('#run-scenario')
  p.click('#demo-result button')
  p.wait_for_selector('#demo-result a')
  assert 'Simulated scenario: metadata substitution' in p.inner_text('#demo-result')
  p.click('#reset')
  assert p.locator('#progress').get_attribute('value')=='1'
  p.route('**/api/status',lambda route:route.abort())
  p.click('#refresh-status')
  p.wait_for_selector('#global-status:text("Connection lost")')
  p.unroute('**/api/status')
  p.click('#refresh-status')
  p.wait_for_selector('#global-status:text("Local ledger verified")')
 assert not errors, errors
