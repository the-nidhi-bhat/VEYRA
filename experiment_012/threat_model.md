# Experiment 012 threat model

## Assets and boundaries

Assets are the sanitized evidence records, record-chain root, signature, public-key identity, and trusted checkpoint held by an independent verifier. The Experiment 008–011 ledgers remain in their existing formats and locations. Experiment 012 reads a verified ledger and exports a separate bundle; it never repairs, rewrites, or upgrades historical ledger records in place.

The evidence exporter and signer are part of the VEYRA application trust domain. The standalone verifier is a separate program and does not import the dashboard, monitor, or HMAC ledger implementation. Trust begins only when a verifier obtains the trusted public key and, for rollback/truncation detection, the latest checkpoint through a channel independent of the bundle being checked.

## Attacker classes

| Attacker | Capabilities considered | Expected protection / limit |
|---|---|---|
| Accidental file corruption | Flip bytes, truncate, or damage JSON | Canonical parsing, hashes, chain checks, and signature verification reject malformed or changed bundles. |
| Unprivileged local attacker | Edit, reorder, duplicate, delete, or replace bundle files but cannot read signing key or replace independently held trust files | Record hashes and signed checkpoint detect tested changes; a separately held current checkpoint detects rollback/truncation. Local ACL and endpoint security remain assumptions. |
| Malicious evidence editor | Rewrite records and recompute public hashes | Cannot produce a valid checkpoint signature without signing key; can create a different self-consistent bundle that fails against a pinned key/checkpoint. |
| Compromised monitoring application | Fabricate observations before export or omit events | Signatures authenticate what the exporter signed, not truth or completeness of the application’s observations. External checkpoints can expose later truncation only after checkpoint publication. |
| Privileged host administrator | Control files, process, clock, environment, and local credentials | Not protected if administrator can access the signing key or replace all checkpoints and trusted keys. |
| Signing-key thief | Sign arbitrary records and checkpoints under stolen identity | Can create valid signatures. Previously held independent checkpoints still constrain accepted history; compromise date and pre-compromise authorship cannot be proven by this format alone. |
| Provider manipulating metadata | Lie about returned model/version/provider metadata | Metadata is explicitly labeled provider-reported. Cryptography proves bundle integrity and signer possession, not provider truth or model identity. |
| Bundle deletion/withholding | Remove all copies or refuse to provide them | No cryptographic availability. Independent copies and checkpoints help retention; total deletion is not detectable unless a verifier knows a checkpoint should exist. |
| Rollback attacker | Present an older valid bundle | Detected only when verifier has a newer independently trusted signed checkpoint and supplies it. Without that checkpoint, rollback is not guaranteed detectable. |

## Out of scope

No claim is made against a signer controlling its key and all trusted checkpoints, a malicious or compromised operating system, coercion, side-channel extraction, provider collusion, or fabricated evidence created before signing. A valid signature never proves provider fraud or misconduct.
