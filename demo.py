"""Run to create explicitly synthetic observations; no external model calls."""
from pathlib import Path
from evidence_ledger import EvidenceLedger
from provider_adapters import MockProvider
from fingerprinting import BehavioralFingerprinter
from quality_monitor import ResponseQualityMonitor

path=Path('evidence_ledger.jsonl')
ledger=EvidenceLedger(path)
for mode in ('normal','degraded_behavior','throttled'):
    observation=MockProvider(mode).generate('Photosynthesis','DEMO-MOCK')
    result=BehavioralFingerprinter().evaluate_behavior(observation['response_text'])
    quality=ResponseQualityMonitor().evaluate_correctness('Photosynthesis',observation['response_text'])
    record=ledger.create_record(provider='SyntheticMock',claimed_model='DEMO-MOCK',prompt='Photosynthesis',response=observation['response_text'],latency_sec=observation['latency_sec'],anomaly_score=result['anomaly_score'],alert_status=result['is_anomaly'],quality_score=quality,source='synthetic')
    print(mode,record['observation_id'],result['is_anomaly'])
print('Ledger valid:',ledger.verify_chain()[0])
