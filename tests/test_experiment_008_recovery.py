import json, tempfile, unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch
import dashboard
from evidence_ledger import EvidenceLedger
from experiment_008 import confusion, run, SCENARIOS

class RecoveryTests(unittest.TestCase):
 def test_balanced_controls_and_disjoint_calibration(self):
  with tempfile.TemporaryDirectory() as td:
   out=run(td);blob=json.loads((Path(td)/'raw_results.json').read_text())
   self.assertTrue(blob['calibration']['evaluation_ids_disjoint'])
   self.assertTrue(blob['calibration']['threshold_frozen_before_evaluation'])
   for name in SCENARIOS:
    rows=[r for r in blob['results'] if r['scenario']==name]
    self.assertEqual(sum(r['case']=='control' for r in rows),40)
    self.assertEqual(sum(r['case']=='positive' for r in rows),40)
    self.assertEqual(out['scenario_metrics'][name]['n'],80)
 def test_metrics_from_labels_and_predictions(self):
  m=confusion([1,1,0,0],[1,0,1,0])
  self.assertEqual((m['TP'],m['FP'],m['TN'],m['FN']),(1,1,1,1))
  self.assertEqual(m['precision'],.5);self.assertEqual(m['recall'],.5)
 def test_dashboard_charts_from_persisted_records(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'ledger.jsonl';l=EvidenceLedger(p);l.create_record(prompt='a',response='b',latency_sec=.42,anomaly_score=.3,quality_score=.75,source='synthetic',details={'quality':{'evaluated':True,'score':.75},'alerts':[]})
   with patch.object(dashboard,'LEDGER',p):
    s=dashboard.status();self.assertEqual(s['latency'],[.42]);self.assertEqual(s['behavior'],[.3]);self.assertEqual(s['quality'],[.75])
 def test_tampered_ledger_not_verified_or_plotted(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'ledger.jsonl';l=EvidenceLedger(p);l.create_record(latency_sec=.4);raw=p.read_text().replace('0.4','9.4');p.write_text(raw)
   with patch.object(dashboard,'LEDGER',p):s=dashboard.status()
   self.assertFalse(s['verified']);self.assertEqual(s['latency'],[])

if __name__=='__main__':unittest.main()
