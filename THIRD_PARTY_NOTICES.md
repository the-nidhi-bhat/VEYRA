# Third-party components and provenance

VEYRA's original project source code and original documentation are provided under the [Apache License, Version 2.0](LICENSE), except where otherwise indicated. Third-party materials retain their respective upstream terms. This document is a provenance index, not a replacement for upstream license texts or notices.

## Runtime and development dependencies

| Component | Role | Upstream licensing and source |
| --- | --- | --- |
| Python | Runtime and standard library | [Python license](https://docs.python.org/3/license.html) |
| cryptography 51.0.1 | Ed25519 signing and verification | Apache-2.0 OR BSD-3-Clause, as recorded in the [E012 security review](experiment_012/security_review.md); [upstream project](https://github.com/pyca/cryptography) |
| pytest 9.1.1 | Optional development tests | MIT; [license at the declared release](https://github.com/pytest-dev/pytest/blob/9.1.1/LICENSE) |

The source checkout does not vendor dependency wheels or the Python interpreter. Installed dependencies and their transitive dependencies retain their own licenses and notices. Consult installed distribution metadata and upstream terms before redistributing a bundled environment.

## Historical model research

Experiment 010 used the Qwen2.5-0.5B-Instruct GGUF Q4_K_M and Q8_0 files and a llama.cpp Windows CPU runtime. The [model manifest](experiment_010/model_manifest.json) records repository revisions, file hashes and upstream licenses:

- [Qwen model repository](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5d) — Apache-2.0 as recorded in the manifest.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) — MIT as recorded in the manifest.

Neither model weights nor the downloaded inference runtime are distributed in this source repository. Historical experiment outputs are retained for reproducibility and must not be represented as a license grant over underlying model weights, third-party content or provider services.

Project contributors should preserve applicable upstream copyright and license notices when adding or redistributing third-party materials. No affiliation with or endorsement by these upstream projects is implied.
The request illustration bundles Three.js 0.180.0 Vector3 under the [MIT license](docs/THREE-LICENSE.txt). Rebuild from static/scene.mjs with esbuild 0.25.12 using --bundle --minify --outfile=static/pipeline.js.
