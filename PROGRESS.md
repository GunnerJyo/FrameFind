# FrameFind v0.1.0 development log

- [x] Research and architecture. Empty workspace, Python 3.12, PySide6 Essentials, OpenCV 4.x YuNet + SFace, optional ONNX CUDA, local SQLite. See docs/research.md.
- [x] Recognition and face selection. Pinned both model hashes. Tested multiple references, distinct people, group face selection, CUDA parity and CPU fallback.
- [x] Incremental scanning. Versioned SQLite, session mode, duplicate hashes, cancellation and reconciliation.
- [x] Desktop workflow. Qt worker threads, virtualized gallery, high-resolution preview, dark/light themes.
- [x] Privacy Export and review. Single visible candidate, ambiguity gate, custom regions, metadata controls and source revalidation.
- [x] Performance. Sized file reads, bounded work batches and in-memory thumbnail cache.
- [x] Automated testing. Windows 11, CPython 3.12.14, 31 passed in 26.62 s including optional GPU and HEIF. Ruff lint and formatting passed, pip check passed.
- [x] Packaging and open source documentation. PyInstaller directory build, ZIP verification, SHA-256 sidecar and manual GitHub Actions artifact workflow.
- [x] Final visual and code review. Inspected rendered Qt windows at 1100 × 750, 840 × 650 and the editor at 840 × 620. Fixed compact layout overlap, metadata description truncation, dropdown arrows, checkbox contrast, thumbnail checks, and reference preview cropping.

## Reproduction and measurements

Run the commands in README.md from the repository root. Local builds go in dist/ and source model files are ignored by Git.

- scripts/benchmark.py, 30 warmed passes on the same NASA 512 × 512 PNG including file read, SHA-256, decode, YuNet, SFace and reference crop. CPU 33.24 photos/s (median 30.3 ms), RTX 4060 Laptop CUDA embeddings with CPU detection 47.12 photos/s (median 21.5 ms). Test-specific, not full-library performance or an accuracy study.
- Last full test run, 10,001 tiny 3 × 3 PNGs with a deterministic test detector. Processing after cancellation took 7.375 s, then 2.688 s with all 10,001 cached. These times exclude directory discovery and fixture creation. The large test exercises filesystem traversal, batched reporting, real SQLite and vector comparisons independently of DNN cost.
- Packaging excludes NVIDIA and HEIF wheels. The extracted portable ZIP passed SHA-256 verification and the hidden Windows self-test with offscreen Qt, both models, detection of the NASA fixture and widget construction. The v0.1.0 ZIP is 121,727,305 bytes, SHA-256 `f296efa0b8236850d96a79a997a721bea46b637f102b3b2b9ee5bb83ffeed20b`. See [continuous integration](https://github.com/GunnerJyo/FrameFind/actions/workflows/ci.yml) for hosted test runs.

## Remaining release work

1. Validate on a clean Windows installation, Linux and macOS, including screen reader and physical high-DPI multi-monitor checks.
2. Benchmark representative full-resolution collections and assess thresholds and missed faces on diverse, consented examples. The two public test portraits are regression fixtures.
3. Evaluate Windows code signing and keep the upstream source links for bundled libraries available alongside every release.

Never publish or upload user photos. Keep downloads outside app execution.
