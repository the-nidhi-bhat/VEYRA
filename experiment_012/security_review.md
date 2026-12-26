# Experiment 012 security review

## Cryptographic library and algorithm

The implementation uses Ed25519 from `cryptography==51.0.1`, without custom signature primitives. On this Windows 10/Python 3.11 environment, the official PyPI `cp311-abi3-win_amd64` wheel was 4.0 MB and its published SHA-256 was `4cff43c6fde29acf0466adca952a9be5832e08fc4486d2e2bc500578b15c4854`. PyPI listed verified provenance and the license expression `Apache-2.0 OR BSD-3-Clause`. The package was installed only into the ignored project `.venv`; global Python was unchanged. The dependency is pinned in `requirements.txt`.

References: [cryptography Ed25519 documentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) and [PyPI release metadata](https://pypi.org/project/cryptography/).

## Key separation

The encrypted PKCS#8 Ed25519 private key signs checkpoints. The verifier loads only a separately supplied public key. The public key embedded in a bundle is compared to, but never substitutes for, that trusted key. Key generation refuses to overwrite existing files; the CLI prompts interactively and never accepts a passphrase argument. On Windows, file mode bits alone do not establish restrictive ACLs: users must store private keys under controlled ACLs and maintain an offline backup.

The signed checkpoint binds the canonical record count, chain head, record-file digest, manifest digest, key ID, and signer-reported time. The external copy can be stored offline or separately controlled. There is no blockchain, paid service, network timestamp, or automatic publication. The `signed_at_utc` value and local export time are signer/host clock claims, not trusted timestamps.

## Compatibility and privacy

Only a locally verified existing HMAC ledger can be exported. A failed ledger is refused and left untouched. Exported records are allow-listed and omit raw prompts, responses, their hashes, private HMAC keys, local file paths, and unrelated detail fields. This limits disclosure but does not prevent the remaining provider/model/usage/alert metadata from being sensitive. Review a bundle before sharing it.

The public bundle contains exactly its README, canonical manifest, canonical records, signed checkpoint, and public key. The private signing key and local HMAC key/anchor are absent. The README is digest-bound through the manifest.

## Tested failure behavior

The standalone verifier checks strict canonical encoding, schema, hashes, chain order, duplicate IDs, manifest digests, signer identity, signature algorithm, signature bytes, and optional external checkpoint equality. Failures use stable error codes and do not print key contents or passphrases. The 14/14 fixture result is limited to the declared test inputs and does not certify resistance to all attacks.
