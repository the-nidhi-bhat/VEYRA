"""Add cluster-aware intervals and export the completed inference results."""
import csv,json,random
from pathlib import Path
HERE=Path(__file__).resolve().parent
def wilson(k,n):
 if not n:return None
 z=1.96;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*((p*(1-p)/n+z*z/(4*n*n))**.5)/d
 return [max(0,c-h),min(1,c+h)]
def confusion(rows,detector,thresholds):
 pred=[]
 for r in rows:
  if detector=='distributional_js':pred.append(r['js']>thresholds['distributional_js'])
  elif detector=='length_delta':pred.append(r['lexical_length_delta']>thresholds['length_delta'])
  else:pred.append(bool(r['baseline_behavior']))
 y=[bool(r['truth']) for r in rows];tp=sum(a and b for a,b in zip(y,pred));fp=sum((not a) and b for a,b in zip(y,pred));tn=sum((not a) and (not b) for a,b in zip(y,pred));fn=sum(a and (not b) for a,b in zip(y,pred))
 return {'TP':tp,'FP':fp,'TN':tn,'FN':fn,'recall':tp/(tp+fn) if tp+fn else None,'fpr':fp/(fp+tn) if fp+tn else None}
def main():
 path=HERE/'benchmark_results.json';data=json.loads(path.read_text(encoding='utf8'));s=data['summary'];cases=data['cases']
 thresholds={'distributional_js':s['threshold_js_frozen'],'length_delta':s['threshold_length_frozen']};rng=random.Random(91110);clusters=sorted({r['cluster'] for r in cases});boot={k:{'recall':[],'fpr':[]} for k in set(thresholds)|{'veyra_frozen_behavior'}}
 by={c:[r for r in cases if r['cluster']==c] for c in clusters}
 for _ in range(10000):
  sample=[]
  for _ in clusters:sample.extend(by[rng.choice(clusters)])
  for det in boot:
   v=confusion(sample,det,thresholds)
   for metric in ('recall','fpr'):
    if v[metric] is not None:boot[det][metric].append(v[metric])
 intervals={}
 for det,vals in boot.items():
  intervals[det]={}
  for metric,x in vals.items():
   x.sort();intervals[det][metric]=[x[int(.025*(len(x)-1))],x[int(.975*(len(x)-1))]] if x else None
 s['cluster_bootstrap_95']={'seed':91110,'replicates':10000,'unit':'prompt cluster','intervals':intervals}
 effects={}
 for det,field in [('distributional_js','js'),('length_delta','lexical_length_delta')]:
  pos=[r[field] for r in cases if r['truth']];neg=[r[field] for r in cases if not r['truth']];wins=sum(a>b for a in pos for b in neg);ties=sum(a==b for a in pos for b in neg);auc=(wins+.5*ties)/(len(pos)*len(neg)) if pos and neg else None
  effects[det]={'positive_n':len(pos),'control_n':len(neg),'positive_median':sorted(pos)[len(pos)//2] if pos else None,'control_median':sorted(neg)[len(neg)//2] if neg else None,'mann_whitney_auc':auc,'cliffs_delta':(2*auc-1) if auc is not None else None}
 s['distribution_effect_sizes']=effects
 path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
 keys=[]
 for row in cases:
  for k in row:
   if k not in keys:keys.append(k)
 with (HERE/'benchmark_results.csv').open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(cases)
 print(json.dumps({'cluster_bootstrap_95':s['cluster_bootstrap_95'],'csv_rows':len(cases)},indent=2))
if __name__=='__main__':main()
