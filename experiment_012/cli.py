"""Key-generation and sanitized evidence-export commands for Experiment 012."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path

from experiment_012.crypto_signing import SigningError, generate_keypair, load_private_key, public_key_id
from experiment_012.exporter import ExportFailure, export_ledger


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    keygen = commands.add_parser("keygen", help="create an encrypted Ed25519 signing key and a public key")
    keygen.add_argument("--private-key", required=True, type=Path)
    keygen.add_argument("--public-key", required=True, type=Path)
    export = commands.add_parser("export", help="export a locally verified HMAC ledger as a signed bundle")
    export.add_argument("--ledger", required=True, type=Path)
    export.add_argument("--ledger-hmac-key", type=Path)
    export.add_argument("--ledger-anchor", type=Path)
    export.add_argument("--private-key", required=True, type=Path)
    export.add_argument("--bundle", required=True, type=Path)
    export.add_argument("--checkpoint-copy", type=Path,
                        help="write a separate copy of the signed checkpoint to independently controlled storage")
    args = parser.parse_args(argv)
    try:
        if args.command == "keygen":
            first = getpass.getpass("New signing-key passphrase: ")
            second = getpass.getpass("Repeat passphrase: ")
            if first != second:
                raise SigningError("passphrases did not match")
            key_id = generate_keypair(args.private_key, args.public_key, first)
            print(json.dumps({"created": True, "algorithm": "Ed25519", "key_id": key_id,
                              "private_key_file": str(args.private_key),
                              "public_key_file": str(args.public_key),
                              "note": "Keep the encrypted private key offline; distribute the public key through a separately authenticated channel."},
                             sort_keys=True, indent=2))
            return 0
        passphrase = getpass.getpass("Signing-key passphrase: ")
        private_key = load_private_key(args.private_key, passphrase)
        result = export_ledger(args.ledger, private_key, args.bundle,
                               checkpoint_copy_path=args.checkpoint_copy,
                               ledger_key_path=args.ledger_hmac_key,
                               ledger_anchor_path=args.ledger_anchor)
        result["signature_algorithm"] = "Ed25519"
        result["signing_key_id"] = public_key_id(private_key.public_key())
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except (SigningError, ExportFailure) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 2
    except OSError:
        print(json.dumps({"ok": False, "error": "file operation failed; inspect the supplied paths locally"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
