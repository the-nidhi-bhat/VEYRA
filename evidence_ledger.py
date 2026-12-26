"""Authenticated append-only JSONL ledger; local anchor must be independently protected."""
import hashlib, hmac, json, os, secrets, tempfile, threading, time, uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

GENESIS = '0' * 64

RESERVED_DETAILS_KEYS = frozenset({
    'schema_version', 'observation_id', 'timestamp_utc', 'provider', 'claimed_model',
    'prompt_hash', 'response_hash', 'latency_sec', 'anomaly_score', 'alert_status',
    'quality_score', 'source', 'previous_hash', 'current_hash', 'hmac_tag',
})

_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS = {}


def _thread_lock_for(path):
    key = os.path.normcase(os.path.abspath(os.fspath(path)))
    with _LOCKS_GUARD:
        return _PATH_LOCKS.setdefault(key, threading.RLock())

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')

def sha(value):
    return hashlib.sha256(value).hexdigest()

class EvidenceLedger:
    def __init__(self, filepath='evidence_ledger.jsonl', key_path=None, anchor_path=None, create=True):
        self.filepath = Path(filepath)
        self.key_path = Path(key_path) if key_path else self.filepath.with_suffix('.key')
        self.anchor_path = Path(anchor_path) if anchor_path else self.filepath.with_suffix('.anchor.json')
        self.lock_path = self.filepath.with_suffix(self.filepath.suffix + '.lock')
        self._thread_lock = _thread_lock_for(self.lock_path)
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        if any(path.is_symlink() for path in (self.filepath, self.key_path, self.anchor_path, self.lock_path)):
            raise ValueError('Ledger, key, anchor, and lock paths must not be symbolic links')
        with self._exclusive():
            if not self.key_path.exists():
                if self.filepath.exists() and self.filepath.stat().st_size:
                    raise ValueError('Existing ledger has no key; refusing to create a replacement')
                if not create: raise FileNotFoundError(self.key_path)
                self._atomic_write(self.key_path, secrets.token_bytes(32), mode=0o600)
            self.key = self.key_path.read_bytes()
            if len(self.key) != 32: raise ValueError('Expected 32-byte HMAC key')
            if not self.filepath.exists():
                if self.anchor_path.exists(): raise ValueError('Ledger missing but anchor exists')
                if not create: raise FileNotFoundError(self.filepath)
                self._atomic_write(self.filepath, b'')
            if not self.anchor_path.exists():
                if self.filepath.stat().st_size: raise ValueError('Existing ledger has no anchor; refusing silent reinitialization')
                self._save_anchor(0, GENESIS)

    @contextmanager
    def _exclusive(self):
        """Serialize ledger operations across threads and local processes."""
        with self._thread_lock:
            self.lock_path.parent.mkdir(parents=True, exist_ok=True)
            with self.lock_path.open('a+b') as handle:
                try:
                    os.chmod(self.lock_path, 0o600)
                except OSError:
                    pass
                handle.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    deadline = time.monotonic() + 30.0
                    while True:
                        try:
                            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                            break
                        except OSError:
                            if time.monotonic() >= deadline:
                                raise TimeoutError('Timed out waiting for the local evidence ledger lock')
                            time.sleep(0.01)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                try:
                    if os.fstat(handle.fileno()).st_size == 0:
                        handle.write(b'\0')
                        handle.flush()
                    yield
                finally:
                    if os.name == 'nt':
                        import msvcrt
                        handle.seek(0)
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _atomic_write(path, data, mode=0o600):
        path = Path(path)
        fd, temp = tempfile.mkstemp(prefix='.ps7-', dir=path.parent)
        try:
            os.chmod(temp, mode)
            with os.fdopen(fd, 'wb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            for attempt in range(5):
                try:
                    os.replace(temp, path)
                    break
                except PermissionError as exc:
                    # Windows scanners can briefly hold newly written files.
                    # Retry only the known sharing/access-denied codes; all
                    # other failures remain immediate and fail closed.
                    if os.name != 'nt' or getattr(exc, 'winerror', None) not in (5, 32) or attempt == 4:
                        raise
                    time.sleep(0.02 * (attempt + 1))
        finally:
            if os.path.exists(temp): os.unlink(temp)

    def _save_anchor(self, count, head):
        self._atomic_write(self.anchor_path, canonical({'count':count,'head':head}))

    def _read(self):
        data = self.filepath.read_bytes()
        if data and not data.endswith(b'\n'): raise ValueError('Partial ledger line')
        return [json.loads(line) for line in data.splitlines()]

    def read_verified_snapshot(self):
        """Read a consistent snapshot while verifying chain and anchor under lock."""
        with self._exclusive():
            valid, _, errors = self._verify_chain_unlocked()
            if not valid:
                raise ValueError('Refusing snapshot of invalid ledger: ' + str(errors))
            return self._read()

    def verify_chain(self, anchor_hash=None):
        with self._exclusive():
            return self._verify_chain_unlocked(anchor_hash)

    def _verify_chain_unlocked(self, anchor_hash=None):
        violations=[]
        try: records=self._read()
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as e:
            return False, [], ['INVALID_LEDGER: '+str(e)]
        previous=GENESIS
        for i, record in enumerate(records):
            try:
                payload={k:v for k,v in record.items() if k not in ('current_hash','hmac_tag')}
                expected=sha(canonical(payload))
                if not hmac.compare_digest(str(record.get('current_hash','')), expected): violations.append(f'HASH_MISMATCH:{i}')
                mac=hmac.new(self.key, canonical(payload), hashlib.sha256).hexdigest()
                if not hmac.compare_digest(str(record.get('hmac_tag','')),mac): violations.append(f'HMAC_MISMATCH:{i}')
                if record.get('previous_hash') != previous: violations.append(f'CHAIN_BROKEN:{i}')
                previous=record.get('current_hash','')
            except (TypeError, ValueError, AttributeError) as e: violations.append(f'INVALID_RECORD:{i}:{e}')
        try:
            anchor=json.loads(self.anchor_path.read_text('utf-8'))
            if anchor.get('count') != len(records) or anchor.get('head') != previous:
                violations.append('ANCHOR_MISMATCH')
        except (OSError, ValueError, AttributeError): violations.append('ANCHOR_MISSING_OR_INVALID')
        if anchor_hash is not None and previous != anchor_hash: violations.append('EXTERNAL_ANCHOR_MISMATCH')
        return not violations, [], violations

    def create_record(self, observation_id=None, provider='mock', claimed_model='unspecified', prompt='', response='', latency_sec=0.0, anomaly_score=0.0, alert_status=0, quality_score=None, source='synthetic', details=None):
        with self._exclusive():
            valid, _, errors=self._verify_chain_unlocked()
            if not valid: raise ValueError('Refusing append to invalid ledger: '+str(errors))
            records=self._read()
            payload={
                'schema_version':'1.2' if details is not None else '1.1', 'observation_id':str(observation_id or uuid.uuid4()),
                'timestamp_utc':datetime.now(timezone.utc).isoformat(), 'provider':str(provider),
                'claimed_model':str(claimed_model), 'prompt_hash':sha(prompt.encode()),
                'response_hash':sha(response.encode()), 'latency_sec':float(latency_sec),
                'anomaly_score':float(anomaly_score), 'alert_status':int(bool(alert_status)),
                'quality_score':quality_score, 'source':source,
                'previous_hash':records[-1]['current_hash'] if records else GENESIS
            }
            if details is not None:
                if not isinstance(details, dict):
                    raise TypeError('details must be a dict or None')
                normalized_details=json.loads(canonical(details).decode('utf-8'))
                collision=RESERVED_DETAILS_KEYS.intersection(normalized_details)
                if collision:
                    raise ValueError('details contains reserved keys: '+', '.join(sorted(collision)))
                payload['details'] = normalized_details
            encoded=canonical(payload)
            record={**payload,'current_hash':sha(encoded),'hmac_tag':hmac.new(self.key,encoded,hashlib.sha256).hexdigest()}
            # Replace the complete file atomically to avoid torn JSONL writes.
            self._atomic_write(self.filepath,self.filepath.read_bytes()+canonical(record)+b'\n')
            self._save_anchor(len(records)+1,record['current_hash'])
            return record
