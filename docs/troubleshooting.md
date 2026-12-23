# Troubleshooting

| Symptom | What to check |
| --- | --- |
| Windows cannot start the app | Extract the whole ZIP, including _internal. Verify its SHA-256 against the sidecar from a trusted source. Use 64-bit Windows and a supported Microsoft Visual C++ runtime. The local build is unsigned. |
| A model is missing or damaged | Restore a verified portable distribution. From source, run `python scripts/fetch_models.py` in the project environment. Do not substitute a similarly named model. |
| No face detected | Try a larger frontal face in better lighting. The detector works at a maximum long edge of 1,280 px. Cropping a reference may help. Check Skipped for unreadable images. |
| Incorrect matches | Add a second reference of the same person under different lighting, raise the threshold, inspect Review and check the target on each export. |
| CPU displayed on an NVIDIA system | The portable build uses CPU. In source mode, install requirements-cuda.txt with a compatible driver, select Automatic and restart. CPU fallback remains available. |
| HEIC images absent | Add the optional pillow-heif package in a source environment. Licensing of the binary wheel differs from its Python source. |
| Corrupt or locked index | Close other FrameFind instances. Select Session only or delete the index in Settings, then rescan. Deleting the index removes the cached face data for all roots. |
| A changed photo still appears | Size and filesystem timestamps may have been preserved. Checked previews and exports reject changed content. Delete the index and search again. |
| Export skipped a file | Check for renamed files, access errors, available disk space, path length and source changes. Export to a writable local folder. Successfully written files remain after cancellation. |
| Destination controls missing on a small display | Scroll the right-hand panel of Privacy Export. Use Fit to restore the whole photo after zooming. |
| UI runs invisibly after the smoke test | Remove the QT_QPA_PLATFORM environment override or start a new terminal. |
| Slow or incomplete first scan | A full decode and face analysis is required for each new image. Availability, storage speed, number of faces and image size affect throughput. Progress time excludes initial directory discovery. |

When reporting issues, use public fixtures and the settings version. Remove personal names, paths and biometric data. See [security reporting](../SECURITY.md).
