import json, tempfile, unittest
from pathlib import Path
from evidence_ledger import EvidenceLedger
from provider_adapters import MockProvider
from fingerprinting import BehavioralFingerprinter
from quality_monitor import ResponseQualityMonitor

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'ledger.jsonl'
        self.ledger=EvidenceLedger(self.path)
        for n in range(3):
            obs=MockProvider().generate('Photosynthesis','mock-model')
            score=BehavioralFingerprinter().evaluate_behavior(obs['response_text'])
            quality=ResponseQualityMonitor().evaluate_correctness('Photosynthesis',obs['response_text'])
            self.ledger.create_record(f'OBS-{n}', 'MockProvider','mock-model','Photosynthesis',obs['response_text'],obs['latency_sec'],score['anomaly_score'],score['is_anomaly'],quality_score=quality)
        self.original=self.path.read_bytes()
    def tearDown(self): self.temp.cleanup()
    def test_clean(self): self.assertTrue(self.ledger.verify_chain()[0])
    def test_payload_tamper(self):
        lines=self.original.splitlines();r=json.loads(lines[1]);r['latency_sec']=999;lines[1]=json.dumps(r).encode();self.path.write_bytes(b'\n'.join(lines)+b'\n');self.assertFalse(self.ledger.verify_chain()[0])
    def test_middle_delete(self):
        lines=self.original.splitlines();self.path.write_bytes(b'\n'.join([lines[0],lines[2]])+b'\n');self.assertFalse(self.ledger.verify_chain()[0])
    def test_reorder(self):
        lines=self.original.splitlines();self.path.write_bytes(b'\n'.join([lines[1],lines[0],lines[2]])+b'\n');self.assertFalse(self.ledger.verify_chain()[0])
    def test_truncate(self):
        lines=self.original.splitlines();self.path.write_bytes(b'\n'.join(lines[:-1])+b'\n');self.assertFalse(self.ledger.verify_chain()[0])
    def test_replace(self):
        self.path.write_bytes(b'');self.assertFalse(self.ledger.verify_chain()[0])
    def test_bad_hmac(self):
        lines=self.original.splitlines();r=json.loads(lines[1]);r['hmac_tag']='0'*64;lines[1]=json.dumps(r).encode();self.path.write_bytes(b'\n'.join(lines)+b'\n');self.assertFalse(self.ledger.verify_chain()[0])
    def test_reject_append_after_tamper(self):
        self.path.write_bytes(b'');
        with self.assertRaises(ValueError): self.ledger.create_record(prompt='x',response='y')
    def test_reopen(self): self.assertTrue(EvidenceLedger(self.path).verify_chain()[0])

if __name__=='__main__': unittest.main(verbosity=2)
