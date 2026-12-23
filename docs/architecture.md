# FrameFind architecture

The application separates user decisions, image analysis, local state and export. The modules under src/framefind have the following responsibilities.

| Module | Responsibility |
| --- | --- |
| main.py, ui/home.py | Native window, settings, drag and drop, one chosen face per reference |
| jobs.py, scan.py | Separate QThread for long tasks, condition-based cancel/pause, batches and progress |
| photos.py, recognition.py | File snapshots, EXIF orientation, detection, alignment, unit vectors and comparison |
| index.py | One SQLite connection per scan, versioned cache and deletion reconciliation |
| ui/results.py, ui/gallery.py | Live filters, explicit selections, model/view painting and bounded thumbnails |
| privacy.py, ui/editor.py, ui/viewer.py | Review policy, full-resolution coordinates, editing and preview |
| export.py | Checked source snapshots, collision-safe original copies or masked PNG output |
| resources.py | Model names, pinned digests and bundled paths |

## Retrieval

1. A worker verifies model files. YuNet uses OpenCV on CPU with an input long edge up to 1,280 px, score cutoff 0.70 and NMS threshold 0.30. It returns one box and five landmarks per detection. Boxes are projected back to oriented image coordinates.
2. SFace alignment produces a 112 × 112 crop. Each 128-component feature is normalized. Automatic mode tries the optional ONNX Runtime CUDA provider, checks it against a CPU probe and falls back during initialization or inference. CPU is sufficient for all functions.
3. Multiple references must depict one person. The score for each candidate face is its maximum dot product with any selected reference. The highest face score ranks the photo. Raising the cutoff narrows results without recomputing the embeddings.
4. Matches must meet the selected cutoff and 0.40 floor. A runner-up above the user cutoff or within 0.06 of the winner triggers review. Review includes weak matches down to 0.10 below the cutoff. Lower scores are filtered out. Unreadable photos and no detections are kept in Skipped and excluded from export.

## Local storage and performance

Directory discovery collects paths, excluding symlinks and junctions. One image is processed at a time. Workers deliver at most 128 records per batch or send updates after roughly 140 ms. The ranking view retains lightweight records without vectors. Two thumbnail workers share a 96-item memory cache keyed by digest. Images are never cached on disk by FrameFind.

The SQLite primary key is scan root plus path. Size, modification time, change/creation stamp and analysis version determine reuse. Each row stores a SHA-256 digest, JSON rectangles, little-endian float32 vectors and a scan marker. Each completed batch commits. Missing entries are removed after successful enumeration of that same root. Cancelled scans and inaccessible directories suppress deletion reconciliation. An unchanged cached file is not rehashed during scanning. A replacement preserving all stamp fields can leave stale results, but preview and export reject changed bytes. Clear the index if necessary. Session mode substitutes in-memory SQLite. Changing or clearing reference photos affects only memory.

## Export safety

Exactly one detected face may be kept. A changed target or ambiguous photo requires explicit confirmation. Failed analysis blocks export. Every other detection gets a rectangular mask with adjustable padding. Redrawing an automatic region cannot uncover its core. Overlaps favour masking, so a nearby target can be partially covered. Manual masks can cover additional people. Before and After share the same oriented coordinates and masking function.

Each export rechecks the source SHA-256, then uses the same bytes for output. Exclusive creation prevents overwriting existing paths. Failed writes remove their partial file. Cancel stops between photos and keeps successful copies. Original export is byte-for-byte. Privacy Export writes an 8-bit RGB PNG from new pixel storage. No original JPEG, thumbnail, XMP, GPS, profile or secondary page is copied. With removal off, only bounded camera make, model and date strings are copied. None of these controls scrub text visible in pixels, filenames, clothing or backgrounds.
