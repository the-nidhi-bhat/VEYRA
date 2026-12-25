import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class Experiment010ResultTests(unittest.TestCase):
 def test_preregistered_run_counts_and_controls(self):
  data=json.loads((ROOT/'experiment_010'/'benchmark_results.json').read_text(encoding='utf8'))
  s=data['summary'];self.assertEqual(s['protocol'],'preregistered_protocol_v2.md')
  self.assertEqual((s['calibration_clusters'],s['evaluation_clusters'],s['query_count']),(10,20,120))
  cases=data['cases'];self.assertEqual(len(cases),80)
  self.assertEqual(sum(r['scenario']=='Q4_to_Q8' for r in cases),40)
  self.assertEqual(sum(r['scenario']=='Q4_to_Q4' for r in cases),20)
  self.assertEqual(sum(r['scenario']=='Q8_to_Q8' for r in cases),20)
 def test_negative_result_not_recast_as_success(self):
  data=json.loads((ROOT/'experiment_010'/'benchmark_results.json').read_text(encoding='utf8'))
  for detector in ('distributional_js','length_delta'):
   result=data['summary']['overall'][detector]
   self.assertEqual((result['TP'],result['FN'],result['FP']),(0,40,0))
   self.assertIsNone(result['precision']);self.assertEqual(result['recall'],0.0)
 def test_model_manifest_matches_authorized_quantizations(self):
  manifest=json.loads((ROOT/'experiment_010'/'model_manifest.json').read_text(encoding='utf8'))
  self.assertEqual({x['quantization'] for x in manifest['files']},{'Q4_K_M','Q8_0'})
  self.assertEqual(manifest['runtime']['name'],'llama.cpp')
  self.assertEqual(manifest['runtime']['license'],'MIT')

if __name__=='__main__':unittest.main()
