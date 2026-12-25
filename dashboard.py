"""Ledger-backed local dashboard with inline SVG charts."""
import html,json,math
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from evidence_ledger import EvidenceLedger
LEDGER=Path('evidence_ledger.jsonl')

def status():
 try:
  ledger=EvidenceLedger(LEDGER,create=False);ok,_,errors=ledger.verify_chain();records=ledger._read()
  if not ok:return {'verified':False,'errors':errors,'observations':len(records),'recent':[],'alerts':[],'latency':[],'behavior':[],'quality':[]}
  good=[r for r in records if isinstance(r,dict)]
  lat=[float(r['latency_sec']) for r in good if isinstance(r.get('latency_sec'),(int,float)) and math.isfinite(r['latency_sec'])]
  beh=[float(r.get('anomaly_score',0)) for r in good if isinstance(r.get('anomaly_score'),(int,float))]
  qual=[];alerts=[]
  for r in good:
   d=r.get('details') if isinstance(r.get('details'),dict) else {};q=d.get('quality')
   if isinstance(q,dict) and q.get('evaluated') and isinstance(q.get('score'),(int,float)):qual.append(float(q['score']))
   if isinstance(d.get('alerts'),list):alerts.extend(d['alerts'])
  return {'verified':True,'errors':[],'observations':len(records),'recent':good[-50:][::-1],'alerts':alerts[-100:],'latency':lat[-50:],'behavior':beh[-50:],'quality':qual[-50:]}
 except Exception as e:return {'verified':False,'errors':[type(e).__name__+': '+str(e)],'observations':0,'recent':[],'alerts':[],'latency':[],'behavior':[],'quality':[]}

def svg(values,color):
 if not values:return '<p>No verified persisted observations to plot.</p>'
 n=len(values);lo=min(values);hi=max(values);span=hi-lo or 1
 pts=' '.join('%d,%.1f'%(20+i*760/max(1,n-1),85-(v-lo)/span*65) for i,v in enumerate(values))
 return '<svg viewBox="0 0 800 100" role="img" aria-label="persisted observation trend" style="width:100%%;height:auto"><polyline fill="none" stroke="%s" stroke-width="3" points="%s"/></svg><small>n=%d · min=%.3f · max=%.3f</small>'%(color,pts,n,lo,hi)

class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path not in ('/','/api/status'):self.send_error(404);return
  d=status()
  if self.path=='/api/status':
   body=json.dumps(d,default=str).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
  counts={}
  for a in d['alerts']:counts[a.get('category','unknown')]=counts.get(a.get('category','unknown'),0)+1
  rows=''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'%(html.escape(str(r.get('timestamp_utc',''))),html.escape(str(r.get('provider',''))),html.escape(str(r.get('claimed_model',''))),html.escape(str(r.get('latency_sec',''))),html.escape(str(r.get('source','unknown')))) for r in d['recent'])
  alerts=''.join('<li>%s — %s</li>'%(html.escape(str(a.get('rule_id',''))),html.escape(str(a.get('message','')))) for a in d['alerts']) or '<li>No persisted alerts</li>'
  verified='VERIFIED' if d['verified'] else 'UNVERIFIED'; error=html.escape('; '.join(d['errors']) or 'No integrity errors')
  page='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Infinity Monitor</title><style>body{font:15px system-ui;background:#0b1020;color:#e9edf7;padding:24px}main{max-width:1100px;margin:auto}.panel{background:#17213a;padding:18px;border-radius:14px;margin:14px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}table{width:100%%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #34415a;text-align:left}.ok{color:#52d6a4}.bad{color:#ff7485}</style><main><small>TEAM INFINITY / EXPERIMENT 008</small><h1>Verify What You Pay For</h1><section id="monitoring-overview" class="panel"><h2>Overview</h2><p>%d persisted observations · %d persisted alerts · <b class="%s">%s</b></p></section><div class="grid"><section id="latency-chart" class="panel"><h2>Latency timeline</h2>%s</section><section id="behavior-chart" class="panel"><h2>Behavior anomaly trend</h2>%s</section><section id="quality-results" class="panel"><h2>Quality trend</h2>%s</section></div><section id="alert-history" class="panel"><h2>Alert history and breakdown</h2><p>%s</p><ul>%s</ul></section><section id="integrity-status" class="panel"><h2>Evidence integrity</h2><p class="%s">%s</p><code>%s</code></section><section id="observation-details" class="panel"><h2>Observation details and source</h2><div style="overflow:auto"><table><tr><th>UTC</th><th>Provider</th><th>Model</th><th>Latency s</th><th>Source</th></tr>%s</table></div></section></main>'''%(d['observations'],len(d['alerts']),'ok' if d['verified'] else 'bad',verified,svg(d['latency'],'#57c7ff'),svg(d['behavior'],'#ffbd59'),svg(d['quality'],'#52d6a4'),html.escape(', '.join('%s: %d'%(k,v) for k,v in sorted(counts.items())) or 'None'),alerts,'ok' if d['verified'] else 'bad',verified,error,rows)
  body=page.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8000),Handler).serve_forever()
