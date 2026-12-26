# Experiment 013 handoff — recommendations only

Experiment 012 provides a portable signed bundle and offline verifier, with explicit limits around signer compromise, checkpoint custody, completeness, and timestamps. Experiment 013 was not started.

Possible next work, subject to a new scope and authorization:

1. Define a documented signer-key rotation and revocation ceremony with independently authenticated distribution of new public keys and checkpoints.
2. Evaluate OS-protected key stores or hardware-backed signing on supported Windows versions without weakening portable offline verification.
3. Exercise larger histories, concurrent exports, storage failures, and reparse-point/path attacks on representative Windows and Unix filesystems.
4. Define an operational external checkpoint custody process, with explicit retention and recovery responsibilities; do not automatically publish evidence.
5. Review whether a trusted timestamp authority is needed. If none is available, keep all timestamps labeled as local claims.
6. Obtain independent security review before making stronger tamper-resistance claims.

These recommendations are not authorization to start Experiment 013.
