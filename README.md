# FrameFind

**Find yourself in thousands of photos.**

[![Tests](https://github.com/GunnerJyo/FrameFind/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GunnerJyo/FrameFind/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/GunnerJyo/FrameFind)](https://github.com/GunnerJyo/FrameFind/releases/latest)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

FrameFind is a free, offline desktop app for finding one person in a local photo collection. Choose a face, scan a folder and export selected originals or copies with other detected faces hidden. No account, API key, tracking or background downloads.

**[Download FrameFind v0.1.0 for Windows x64](https://github.com/GunnerJyo/FrameFind/releases/download/v0.1.0/FrameFind-v0.1.0-windows-x64.zip)** · [SHA-256 checksum](https://github.com/GunnerJyo/FrameFind/releases/download/v0.1.0/FrameFind-v0.1.0-windows-x64.zip.sha256) · [All releases](https://github.com/GunnerJyo/FrameFind/releases)

![FrameFind home screen in dark mode](docs/home.png)

## Windows quick start

Extract the entire Windows ZIP. Keep the `_internal` directory next to **FrameFind.exe** and double-click the executable. Both verified models are inside. The portable build is unsigned and runs on CPU without Python or CUDA. Windows may show a warning for an unfamiliar publisher.

1. Drop one or more photos of the same person into the window. For group photos, choose one face per reference.
2. Pick a local folder. **Start Search** includes subfolders. Pause, resume or cancel at any time. Subsequent scans reuse the local index unless Session only is enabled.
3. Inspect **Matches**, **Review** and **Skipped**. Move the threshold left for more results. A cosine score measures resemblance and cannot establish identity. Sort by similarity, name or folder. Identical file contents can be collapsed.
4. Click or press Space to select. Double-click or press Enter to preview the original with the best face outlined. Zoom with the wheel or choose 1:1. Open location shows the containing folder.
5. Select all applies to the visible group. Selections persist across filters. Check the hidden selection count before exporting. **Export copies** preserves original bytes, including every face, embedded thumbnail and GPS tag.

## Privacy Export

![After preview showing a masked face and one visible reference face, using public-domain fixtures](docs/privacy.png)

FrameFind keeps at most one detected target unmasked. Review conflicting candidates and confirm the person to leave visible. Use **Before** to inspect numbered faces. Drag a rectangle to add a mask, or choose an existing mask and redraw it. A redrawn automatic mask still covers its original detection. **After** shows the output pixels.

Choose Gaussian blur, pixelation or opaque solid colour. Strength controls blur and pixelation. Padding expands automatic masks. **Remove metadata** is enabled initially. Turning it off permits camera make, model and timestamp only. GPS and embedded previews are always omitted from privacy copies. Choose a local destination and export to new PNG files. Name collisions receive numbered suffixes.

**Inspect each output before sharing.** Detection can miss people, especially small, turned or obscured faces. Use opaque masks for sensitive content. Blur and pixelation can leave identifying details. Labels, reflections, clothing, backgrounds and filenames can identify people too.

## Install from source

Use 64-bit CPython 3.12. The tested Windows runtime was 3.12.14. The explicit setup step contacts OpenCV Zoo for approximately 39 MB of model data and verifies pinned SHA-256 hashes. After setup, the app works offline.

To check out this release, run the following commands. If you downloaded the source archive, open a terminal in the extracted folder and skip this step.

```sh
git clone --branch v0.1.0 https://github.com/GunnerJyo/FrameFind.git
cd FrameFind
```

Run these commands in PowerShell on Windows.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts\fetch_models.py
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m framefind
```

For a runtime-only source checkout, install requirements.txt in place of requirements-dev.txt. The program expects the repository assets and models directories to stay together. Keep this layout or use the portable build. The source screenshots show the optional HEIF plug-in installed.

On Linux or macOS with Python 3.12 and supported Qt system libraries, use the following commands. These platforms still require release validation.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python scripts/fetch_models.py
PYTHONPATH=src .venv/bin/python -m framefind
```

### Optional Windows acceleration and HEIF

The portable package uses CPU inference and handles JPG, JPEG, BMP, PNG, TIFF and WebP. The installed source version detects optional packages at startup. Install only the options you need and restart FrameFind.

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-cuda.txt
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: pillow-heif==1.9.0
```

Automatic mode accelerates SFace embeddings on a compatible NVIDIA GPU and driver. The optional environment adds several GB of NVIDIA runtime libraries. Detection stays on CPU. A failed CUDA probe or inference falls back to OpenCV CPU. The HEIF binary wheel includes GPLv2 x265. Both options are excluded from the redistributable build. See [third-party notices](THIRD_PARTY_NOTICES.md).

## Test and build Windows x64

With requirements-dev.txt installed and models verified, run these commands at the repository root.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs
.\.venv\Scripts\python.exe scripts\benchmark.py
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm FrameFind.spec
.\.venv\Scripts\python.exe scripts\bundle.py
```

The build replaces the generated dist/FrameFind directory. The bundle script checks weights, dependencies and ZIP integrity and creates a SHA-256 sidecar. To smoke-test the executable without opening the UI, use a fresh PowerShell session.

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
$p = Start-Process -FilePath .\dist\FrameFind\FrameFind.exe -ArgumentList '--self-test','tests/fixtures/astronaut.png' -PassThru -Wait -WindowStyle Hidden
$p.ExitCode
```

A successful check returns 0. The GitHub Actions release workflow is manually triggered and only builds an artifact. Public distribution, signing and corresponding-source preparation are separate maintainer steps.

## Privacy, storage and limits

- Use photos you are authorized to process. Choose non-synced local folders for fully offline use. The operating system may fetch files from synced folders.
- Reference crops, thumbnails and search selections are held in memory. The default unencrypted SQLite index stores file paths, stamps, hashes, face positions and numeric embeddings. On Windows the default directory is `%LOCALAPPDATA%\FrameFind`. The settings file also stores your chosen default export folder.
- Use **Settings → Session only** before searching to bypass persistent embeddings. **Delete local index** removes existing index files. It does not remove exports, preferences, backups or filesystem remnants.
- Images over 64 megapixels or 256 MiB are skipped. Multi-page TIFFs and animations use the first frame. Privacy PNGs use 8-bit RGB, flatten transparency on white and omit colour profiles. Ordinary copies keep the entire original.
- The model is fallible. Recognition has not been calibrated on a representative collection. A failed detection or read cannot be exported from FrameFind. Inspect those originals manually.

## Project guide

[Architecture](docs/architecture.md) · [Research and alternatives](docs/research.md) · [Models and hashes](docs/models.md) · [Troubleshooting](docs/troubleshooting.md) · [Development log](PROGRESS.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Original code © GunnerJyo and contributors, [Apache-2.0](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for model, library, font and test image terms.
