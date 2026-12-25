# Security audit

## Threat model

The ledger detects accidental or unsophisticated edits when the HMAC key and anchor remain protected. It does not establish remote provider identity, prevent an attacker with write access to the ledger and key from rewriting records, or provide non-repudiation. The anchor is adjacent to the ledger and can be replaced together with it; it is not independently trusted.

## Findings

- Each record is canonicalized, SHA-256 hashed, linked to the prior record, and HMAC-SHA256 authenticated with a 32-byte local key.
- File replacement uses a temporary file, flush/fsync, and `os.replace`, which helps avoid torn writes on supported local filesystems. The full-file rewrite is atomic at the file replacement point, but the ledger and anchor are two separate writes; a crash between them can leave an anchor mismatch and require recovery.
- There is no inter-process lock. Two concurrent writers can race between verification/read and replacement, causing lost updates or integrity failure.
- Partial final lines, malformed JSON, hash/HMAC mismatch, chain breaks, and anchor count/head mismatch are detected. Whole-ledger replacement is detected only while key/anchor remain independently preserved; co-located replacement is outside the guarantee.
- Key rotation is not implemented. Replacing the key invalidates existing HMACs unless a deliberate migration/dual-key scheme is designed.
- `.gitignore` excludes HMAC keys, anchors, JSONL, `.env`, ZIPs, baselines, and generated benchmark output. The repository has no commits/remotes, so no Git exposure was observed. Ignore rules do not protect copies in backups or archives.
- No new dependencies were added. The current audit did not run a vulnerability scanner against a project lockfile because none exists.

No critical defect was demonstrated that justifies changing ledger semantics in this checkpoint. Do not describe the adjacent anchor as independent evidence.
