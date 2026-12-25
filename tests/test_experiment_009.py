import csv, json, unittest
from pathlib import Path
from fingerprinting import BehavioralFingerprinter
from quality_monitor import QUALITY_PROBES, ResponseQualityMonitor

ROOT=Path(__file__).resolve().parents[1]

class Experiment009Tests(unittest.TestCase):
 def test_diagnostic_reproduces_current_detector_miss(self):
  data=json.loads((ROOT/'experiment_009'/'diagnostic_sweep.json').read_text())
  prompt=QUALITY_PROBES['factual_photosynthesis']['prompt'];base='Plants use sunlight to make glucose through photosynthesis.'
  detector=BehavioralFingerprinter();quality=ResponseQualityMonitor()
  for row in data['results']:
   response=base+' '+('uncertain '*row['insertions'])
   result=detector.evaluate_behavior(response,prompt)
   q=quality.evaluate(prompt,response,'factual_photosynthesis')
   self.assertAlmostEqual(result['ttr'],row['ttr'])
   self.assertEqual(result['is_anomaly'],row['is_anomaly'])
   self.assertEqual(q['passed'],row['quality_passed'])
   self.assertFalse(result['is_anomaly'])
 def test_result_csv_is_grounded_and_undefined_is_blank(self):
  with (ROOT/'experiment_009'/'results.csv').open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
  self.assertEqual(len(rows),7)
  subtle=next(r for r in rows if r['scenario']=='behavior_subtle')
  self.assertEqual((int(subtle['TP']),int(subtle['FN'])),(0,40))
  self.assertEqual(subtle['precision'],'')
 def test_manifest_claims_no_external_usage(self):
  m=json.loads((ROOT/'experiment_009'/'experiment_manifest.json').read_text())
  self.assertEqual(m['external_provider_calls'],0);self.assertEqual(m['model_downloads'],0)

if __name__=='__main__':unittest.main()
