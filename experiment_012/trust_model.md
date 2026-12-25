# Experiment 012 trust model

## Verification identity

The verifier is given an Ed25519 public key through a separately trusted file. Its key identifier is SHA-256 over the DER SubjectPublicKeyInfo bytes. The bundle may contain a copy of the public key for portability, but that copy is not a trust anchor: the verifier compares it to the separately supplied trusted key. The verifier never needs the private signing key.

The signer uses the maintained `cryptography` package and Ed25519. Private keys are encrypted PKCS#8 files created by an explicit key-generation command; the passphrase is requested interactively and never placed on a command line. Key files must be stored under OS access controls and backed up offline. The bundle contains only public keys. No key is committed or generated in a tracked directory.

## Checkpoints

A signed checkpoint binds record count, chain head, record-file digest, manifest digest, schema version, signer key ID, and a signer-reported UTC time. A verifier supplied an independently obtained checkpoint compares the expected count/head and signatures against the bundle; a mismatch rejects the bundle. Copy checkpoints and the public key to a separately controlled, offline location after export. A checkpoint in the same untrusted bundle is useful for integrity checks but is not independent freshness evidence.

No external trusted timestamping authority or publication is used. `signed_at_utc` is a local clock claim inside a signature; it is not an independently established time. A public Git commit also is not treated as a universally trusted timestamp.

## Key lifecycle and failure

Protect signing keys with encrypted storage, restrictive Windows ACLs, and offline backup. If a key is suspected compromised, stop using it, preserve old keys/checkpoints, create a new key ID, and communicate the transition over a separately authenticated channel. This experiment does not provide automatic revocation, hardware-backed key storage, or proof of when compromise began. Loss of the private key prevents new signatures but does not invalidate old signatures; loss of the trusted public key/checkpoint weakens independent verification. Restoring both key and checkpoint from the same compromised host does not restore independence.

## Cryptographic claim

Successful verification establishes that the bundle’s canonical records and manifest match a checkpoint signed by the private key corresponding to the trusted public key, and that the included hash chain is internally continuous. It does not establish that the provider’s statements are true, that records are complete, that an alert is correct, or that any party committed fraud.
