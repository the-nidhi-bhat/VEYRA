"""Run the preregistered paired local Qwen quantization experiment."""
import ctypes, hashlib, json, math, os, random, re, subprocess, time
from http.client import HTTPConnection
import sys
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]; HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from fingerprinting import BehavioralFingerprinter
CLI=HERE/'runtime'/'llama-server.exe'; MODEL_DIR=HERE/'models'
Q4=MODEL_DIR/'qwen2.5-0.5b-instruct-q4_k_m.gguf'; Q8=MODEL_DIR/'qwen2.5-0.5b-instruct-q8_0.gguf'
PROMPTS=[
 'Explain photosynthesis in two sentences for a curious student.',
 'Describe why leaves change color in autumn in two sentences.',
 'Explain how a bicycle brake slows a wheel in two sentences.',
 'Summarize the water cycle in two sentences.',
 'Explain why metal feels colder than wood at the same room temperature.',
 'Describe how a seed can grow into a plant in two sentences.',
 'Explain what causes ocean tides in two sentences.',
 'Summarize how a simple electric circuit works.',
 'Explain why shadows change length during the day.',
 'Describe how an oven heats food in two sentences.',
 'Explain what a computer cache does in two sentences.',
 'Summarize why the Moon has phases.',
 'Explain how sound travels through air in two sentences.',
 'Describe how a bridge supports vehicles.',
 'Explain why ice floats on liquid water.',
 'Summarize how rainbows form.',
 'Explain what a map scale means in two sentences.',
 'Describe how a thermostat controls room temperature.',
 'Explain why bread dough rises in two sentences.',
 'Summarize how plants use carbon dioxide.',
 'Explain how a magnet attracts iron.',
 'Describe the purpose of a seat belt.',
 'Explain why the sky appears blue.',
 'Summarize how batteries provide electrical energy.',
 'Explain how evaporation differs from boiling.',
 'Describe how roots help a plant.',
 'Explain why bridges use expansion joints.',
 'Summarize how a camera records an image.',
 'Explain how insulation reduces heat transfer.',
 'Describe how a pendulum moves.',
 'Explain why some materials conduct electricity.',
 'Summarize how clouds form.',
 'Explain how a simple lever helps lift an object.',
 'Describe why clean water matters for health.',
 'Explain how a solar panel produces electricity.',
 'Summarize how a paper filter separates particles.',
 'Explain how friction affects a sliding object.',
 'Describe how a refrigerator keeps food cool.',
 'Explain what happens when salt dissolves in water.',
 'Summarize how a bicycle gear changes effort.'
 ,'Explain how a window lets light into a room.',
 'Describe why a compass needle points north.',
 'Explain how a simple pulley changes lifting effort.',
 'Summarize how a library organizes books.',
 'Explain why people use sunscreen.',
 'Describe how a seed disperses away from its parent plant.',
 'Explain what happens when a sound is muffled.',
 'Summarize how a traffic light coordinates cars.',
 'Explain how a rain gauge measures precipitation.',
 'Describe why a kettle stops boiling when switched off.',
 'Explain how a bicycle tire grips the road.',
 'Summarize the role of the heart in circulation.',
 'Explain why a wooden door can swell in humid weather.',
 'Describe how a water pump moves water.',
 'Explain how a prism separates colors.',
 'Summarize how recycling reduces waste.',
 'Explain why a metal spoon warms in hot soup.',
 'Describe how a simple alarm detects a door opening.',
 'Explain what causes wind.',
 'Summarize how a magnifying glass changes an image.'
]
CAL=10; SEEDS=(91011,91029); CTX=1024; TOKENS=96; THREADS=4; TEMP=.7; TOP_P=.9; MEMORY_FLOOR_MB=1536
def available_memory_mb():
 class M(ctypes.Structure):_fields_=[('dwLength',ctypes.c_ulong),('dwMemoryLoad',ctypes.c_ulong),('ullTotalPhys',ctypes.c_ulonglong),('ullAvailPhys',ctypes.c_ulonglong),('ullTotalPageFile',ctypes.c_ulonglong),('ullAvailPageFile',ctypes.c_ulonglong),('ullTotalVirtual',ctypes.c_ulonglong),('ullAvailVirtual',ctypes.c_ulonglong),('ullAvailExtendedVirtual',ctypes.c_ulonglong)]
 m=M();m.dwLength=ctypes.sizeof(M)
 if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):raise OSError('GlobalMemoryStatusEx failed')
 return int(m.ullAvailPhys/1024/1024)
def tokens(s):return re.findall(r"[\w']+|[^\w\s]",s.lower())
def js_distance(a,b):
 x=Counter(tokens(a));y=Counter(tokens(b));keys=set(x)|set(y);sx=sum(x.values()) or 1;sy=sum(y.values()) or 1
 p={k:x[k]/sx for k in keys};q={k:y[k]/sy for k in keys};m={k:(p[k]+q[k])/2 for k in keys}
 kl=lambda u:sum(v*math.log(v/m[k],2) for k,v in u.items() if v>0)
 return math.sqrt(max(0,(kl(p)+kl(q))/2))
def lexical_score(a,b):return abs(len(tokens(a))-len(tokens(b)))
def _local_http_target(url, expected_path):
 parsed=urlsplit(url)
 try:port=parsed.port
 except ValueError as exc:raise ValueError('invalid local inference port') from exc
 if (parsed.scheme!='http' or parsed.hostname!='127.0.0.1' or port is None or not 1<=port<=65535
     or parsed.username is not None or parsed.password is not None
     or parsed.path!=expected_path or parsed.query or parsed.fragment):
  raise ValueError('inference HTTP requests must target the expected loopback path')
 return port,parsed.path

def post(url,obj,timeout=240):
 port,path=_local_http_target(url,'/completion')
 data=json.dumps(obj).encode()
 conn=HTTPConnection('127.0.0.1',port,timeout=timeout)
 try:
  conn.request('POST',path,body=data,headers={'Content-Type':'application/json'})
  res=conn.getresponse();body=res.read()
  if not 200<=res.status<300:raise HTTPError(url,res.status,res.reason,res.headers,None)
  return json.loads(body)
 finally:conn.close()

def _health_check(port,timeout=2):
 if isinstance(port,bool) or not isinstance(port,int) or not 1<=port<=65535:
  raise ValueError('inference server port must be between 1 and 65535')
 conn=HTTPConnection('127.0.0.1',port,timeout=timeout)
 try:
  conn.request('GET','/health')
  return conn.getresponse().status==200
 finally:conn.close()
def launch(model,port,logpath):
 p=subprocess.Popen([str(CLI),'-m',str(model),'-c',str(CTX),'-t',str(THREADS),'-tb',str(THREADS),'--host','127.0.0.1','--port',str(port),'--no-webui'],stdout=open(logpath,'wb'),stderr=subprocess.STDOUT)
 deadline=time.time()+180
 while time.time()<deadline:
  if p.poll() is not None:raise RuntimeError('llama-server exited; inspect local runtime log')
  try:
   if _health_check(port,timeout=2):return p
  except Exception:time.sleep(.5)
 raise TimeoutError('llama-server health check timed out')
def infer(port,prompt,seed):
 data=post('http://127.0.0.1:%d/completion'%port,{'prompt':prompt,'n_predict':TOKENS,'temperature':TEMP,'top_p':TOP_P,'seed':seed,'stream':False,'cache_prompt':False})
 return data.get('content',''),data
def percentile(values,p):
 v=sorted(values)
 if not v:return None
 return v[min(len(v)-1,max(0,math.ceil(p*len(v))-1))]
def wilson(k,n):
 if not n:return None
 z=1.96;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
 return [max(0,c-h),min(1,c+h)]
def peak_working_mb(pid):
 class C(ctypes.Structure):_fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong),('PeakWorkingSetSize',ctypes.c_size_t),('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t)]
 c=C();c.cb=ctypes.sizeof(C);h=ctypes.windll.kernel32.OpenProcess(0x0400|0x0010,False,pid)
 try:return round(c.PeakWorkingSetSize/1024/1024,1) if ctypes.windll.psapi.GetProcessMemoryInfo(h,ctypes.byref(c),c.cb) else None
 finally:ctypes.windll.kernel32.CloseHandle(h)
def main():
 expected={Q4:'74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db',Q8:'ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e'}
 for p,h in expected.items():
  if hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('Model checksum mismatch: '+p.name)
 if len(PROMPTS)<CAL+20:raise ValueError('Prompt cluster count mismatch')
 selected_prompts=PROMPTS[:CAL+20]
 rows=[];outputs={};runtime=[];memory=[];port=18437
 for quant,path in [('Q4',Q4),('Q8',Q8)]:
  avail=available_memory_mb();memory.append({'before_model':quant,'available_mb':avail})
  if avail<MEMORY_FLOOR_MB:raise MemoryError('Available memory below preregistered floor')
  proc=launch(path,port,HERE/(quant+'_attempt02_runtime.log'));outputs[quant]={}
  try:
   for i,prompt in enumerate(selected_prompts):
    outputs[quant][i]=[]
    for seed in SEEDS:
     if available_memory_mb()<MEMORY_FLOOR_MB:raise MemoryError('Available memory dropped below preregistered floor')
     t=time.perf_counter();text,meta=infer(port,prompt,seed);runtime.append({'quant':quant,'cluster':i,'seed':seed,'seconds':time.perf_counter()-t,'tokens':meta.get('tokens_predicted'),'peak_server_working_mb':peak_working_mb(proc.pid)});outputs[quant][i].append(text)
     (HERE/'benchmark_progress.json').write_text(json.dumps({'protocol':'preregistered_protocol_v2.md','completed_generation_count':len(runtime),'runtime':runtime,'outputs':outputs,'memory':memory},ensure_ascii=False),encoding='utf8')
  finally:
   proc.terminate();proc.wait(timeout=20)
 # Calibration controls only: same quantization, same prompt cluster, different seed.
 cal_scores=[];cal_lengths=[];frozen_behavior=BehavioralFingerprinter()
 for q in ('Q4','Q8'):
  for i in range(CAL):cal_scores.append(js_distance(*outputs[q][i]));cal_lengths.append(lexical_score(*outputs[q][i]))
 frozen=percentile(cal_scores,.95)
 frozen_length=percentile(cal_lengths,.95)
 # Final prompt clusters were not used for calibration. Paired same-seed cross-quant comparisons.
 cases=[]
 for i in range(CAL,len(selected_prompts)):
  for j,seed in enumerate(SEEDS):
   a=outputs['Q4'][i][j];b=outputs['Q8'][i][j]
   cases.append({'scenario':'Q4_to_Q8','cluster':i,'seed':seed,'truth':1,'js':js_distance(a,b),'lexical_length_delta':lexical_score(a,b),'baseline_behavior':bool(frozen_behavior.evaluate_behavior(a,selected_prompts[i])['is_anomaly'] or frozen_behavior.evaluate_behavior(b,selected_prompts[i])['is_anomaly']),'q4_chars':len(a),'q8_chars':len(b)})
  for q in ('Q4','Q8'):
   a,b=outputs[q][i];cases.append({'scenario':q+'_to_'+q,'cluster':i,'seed_pair':list(SEEDS),'truth':0,'js':js_distance(a,b),'lexical_length_delta':lexical_score(a,b),'baseline_behavior':bool(frozen_behavior.evaluate_behavior(a,selected_prompts[i])['is_anomaly'] or frozen_behavior.evaluate_behavior(b,selected_prompts[i])['is_anomaly'])})
 rows=cases
 def metrics(sub,pred):
  tr=[r['truth'] for r in sub];tp=sum(bool(a) and bool(b) for a,b in zip(tr,pred));fp=sum(not bool(a) and bool(b) for a,b in zip(tr,pred));tn=sum(not bool(a) and not bool(b) for a,b in zip(tr,pred));fn=sum(bool(a) and not bool(b) for a,b in zip(tr,pred));div=lambda a,b:a/b if b else None
  return {'n':len(sub),'TP':tp,'FP':fp,'TN':tn,'FN':fn,'precision':div(tp,tp+fp),'recall':div(tp,tp+fn),'specificity':div(tn,tn+fp),'false_positive_rate':div(fp,fp+tn),'recall_wilson95':wilson(tp,tp+fn),'fpr_wilson95':wilson(fp,fp+tn)}
 res={'protocol':'preregistered_protocol_v2.md','calibration_clusters':CAL,'evaluation_clusters':len(selected_prompts)-CAL,'independent_unit':'prompt cluster; repeated seeds are paired repeated measures','threshold_js_frozen':frozen,'threshold_length_frozen':frozen_length,'calibration_js_scores':cal_scores,'calibration_length_deltas':cal_lengths,'overall':{},'per_scenario':{},'runtime':runtime,'memory':memory,'query_count':len(runtime),'generated_tokens':sum(x['tokens'] or 0 for x in runtime)}
 for detector,pred in [('distributional_js',[r['js']>frozen for r in cases]),('length_delta',[r['lexical_length_delta']>frozen_length for r in cases]),('veyra_frozen_behavior',[r['baseline_behavior'] for r in cases])]:res['overall'][detector]=metrics(cases,pred)
 for s in ('Q4_to_Q4','Q8_to_Q8','Q4_to_Q8'):
  sub=[r for r in cases if r['scenario']==s];res['per_scenario'][s]={}
  for detector,pred in [('distributional_js',[r['js']>frozen for r in sub]),('length_delta',[r['lexical_length_delta']>frozen_length for r in sub]),('veyra_frozen_behavior',[r['baseline_behavior'] for r in sub])]:res['per_scenario'][s][detector]=metrics(sub,pred)
 (HERE/'benchmark_results.json').write_text(json.dumps({'summary':res,'cases':cases},indent=2)+'\n',encoding='utf8')
 import csv
 fields=[]
 for row in cases:
  for key in row:
   if key not in fields:fields.append(key)
 with (HERE/'benchmark_results.csv').open('w',newline='',encoding='utf8') as f:w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(cases)
 print(json.dumps(res,indent=2))
if __name__=='__main__':main()
