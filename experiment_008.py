"""Balanced synthetic detector evaluation with disjoint calibration and test sets."""
import csv, json, random, statistics, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import URLError
from urllib.request import Request, urlopen
from alert_engine import AlertEngine
from fingerprinting import BehavioralFingerprinter
from latency_monitor import LatencyMonitor, build_baseline
from quality_monitor import QUALITY_PROBES, ResponseQualityMonitor

SEED=8008; N_CAL=40; N_PER_CELL=40
PROMPT=QUALITY_PROBES['factual_photosynthesis']['prompt']
SCENARIOS={'behavior_obvious':'behavior','behavior_subtle':'behavior','latency_only':'latency','quality_only':'quality','combined':'combined','provider_error':'provider_error','timeout':'timeout'}

def _ci95(k,n):
    if n==0:return None
    p=k/n;z=1.96; den=1+z*z/n;center=(p+z*z/(2*n))/den;half=z*((p*(1-p)/n+z*z/(4*n*n))**.5)/den
    return [max(0,center-half),min(1,center+half)]

def confusion(y,p):
    tp=sum(bool(a) and bool(b) for a,b in zip(y,p));fp=sum(not bool(a) and bool(b) for a,b in zip(y,p));tn=sum(not bool(a) and not bool(b) for a,b in zip(y,p));fn=sum(bool(a) and not bool(b) for a,b in zip(y,p))
    div=lambda a,b: a/b if b else None
    return {'n':len(y),'TP':tp,'FP':fp,'TN':tn,'FN':fn,'precision':div(tp,tp+fp),'recall':div(tp,tp+fn),'specificity':div(tn,tn+fp),'false_positive_rate':div(fp,fp+tn),'recall_ci95':_ci95(tp,tp+fn),'false_positive_rate_ci95':_ci95(fp,fp+tn)}

def _real_timeout():
    class Slow(ThreadingHTTPServer):
        def handle_error(self,request,client_address):pass
    class SlowHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            time.sleep(.08);self.send_response(200);self.end_headers();self.wfile.write(b'ok')
        def log_message(self,*args):pass
        def handle_error(self,request,client_address):pass
    server=Slow(('127.0.0.1',0),SlowHandler);Thread(target=server.serve_forever,daemon=True).start();start=time.perf_counter(); timed=False
    try:
        try:urlopen(Request('http://127.0.0.1:%d/'%server.server_port),timeout=.005).read()
        except (TimeoutError,URLError):timed=True
    finally:server.shutdown();server.server_close()
    return timed,time.perf_counter()-start

def run(output_dir='experiment_008_results'):
    rng=random.Random(SEED);cal=[rng.uniform(.085,.115) for _ in range(N_CAL)];baseline=build_baseline(cal);frozen=baseline['threshold_sec']
    behavior=BehavioralFingerprinter(); quality=ResponseQualityMonitor(); latency=LatencyMonitor(baseline); rows=[]; scenario_metrics={}
    # Each scenario has matched negative controls and positive held-out cases.
    for scenario,kind in SCENARIOS.items():
        ys=[];ps=[];delays=[];samples=[]
        scenario_rows=[]
        for label in ('control','positive'):
            for i in range(N_PER_CELL):
                is_positive=label=='positive'; text='Photosynthesis uses light energy to help plants make glucose.'; sec=rng.uniform(.085,.115); error=None
                if is_positive and scenario=='behavior_obvious':text='repeat repeat repeat repeat repeat repeat repeat repeat'
                if is_positive and scenario=='behavior_subtle':text='Plants use sunlight to make glucose through photosynthesis.'
                if is_positive and scenario=='latency_only':sec=2.5
                if is_positive and scenario=='quality_only':text='I cannot provide the requested information.'
                if is_positive and scenario=='combined':text='wrong wrong wrong wrong wrong wrong';sec=2.5
                if is_positive and scenario=='provider_error':error='provider_error'
                t0=time.perf_counter()
                if is_positive and scenario=='timeout':error,sec=_real_timeout();error=None if not error else 'timeout'
                b=behavior.evaluate_behavior(text,PROMPT);l=latency.evaluate(sec);q=quality.evaluate(PROMPT,text,'factual_photosynthesis')
                pred=bool(error or b['is_anomaly'] or l.get('breach') or (q.get('evaluated') and not q.get('passed')));runtime=time.perf_counter()-t0
                truth=is_positive;ys.append(truth);ps.append(pred);samples.append({'label':label,'prediction':pred})
                if truth and pred:delays.append(i+1)
                row={'scenario':scenario,'case':label,'seed':SEED,'calibration_ids':list(range(N_CAL)),'evaluation_id':'%s-%s-%03d'%(scenario,label,i),'ground_truth':truth,'prediction':pred,'latency_sec':sec,'behavior_anomaly':b['is_anomaly'],'quality_evaluated':q['evaluated'],'quality_passed':q['passed'],'provider_error':error,'runtime_sec':runtime,'approx_request_cost_usd':0.0};rows.append(row);scenario_rows.append(row)
        m=confusion(ys,ps);m.update({'positive_n':N_PER_CELL,'control_n':N_PER_CELL,'mean_detection_delay_observations':statistics.mean(delays) if delays else None,'detection_delay_events':len(delays),'mean_detector_runtime_sec':statistics.mean(r['runtime_sec'] for r in scenario_rows),'approx_request_cost_usd':0.0})
        scenario_metrics[scenario]=m
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    blob={'seed':SEED,'synthetic_only':True,'calibration':{'n':N_CAL,'evaluation_ids_disjoint':True,'samples_sec':cal,'threshold_frozen_sec':frozen,'threshold_frozen_before_evaluation':True},'scenario_metrics':scenario_metrics,'results':rows}
    (out/'raw_results.json').write_text(json.dumps(blob,indent=2)+'\n',encoding='utf8')
    with (out/'raw_results.csv').open('w',newline='',encoding='utf8') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    lines=['# Experiment 008 balanced synthetic evaluation','',f"Calibration n={N_CAL}; held-out evaluation threshold frozen at {frozen:.4f}s. Each scenario: {N_PER_CELL} controls + {N_PER_CELL} positive cases. Synthetic only.",'','| Scenario | N | TP | FP | TN | FN | Precision | Recall | Specificity | FPR |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s,m in scenario_metrics.items():lines.append('| %s | %d | %d | %d | %d | %d | %s | %s | %s | %s |'%(s,m['n'],m['TP'],m['FP'],m['TN'],m['FN'],m['precision'],m['recall'],m['specificity'],m['false_positive_rate']))
    (out/'metrics_report.md').write_text('\n'.join(lines)+'\n',encoding='utf8');return blob

if __name__=='__main__':print(json.dumps(run()['scenario_metrics'],indent=2))
