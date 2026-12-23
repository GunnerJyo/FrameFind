# Architecture research

| Reference | Useful approach | FrameFind decision |
| --- | --- | --- |
| [find-photos-by-face](https://github.com/giyorah/find-photos-by-face) | Simple CLI with one frontal input and folder copy | Add grouped reference selection and a review step before copying. |
| [FaceFinderGUI](https://github.com/williamhart-az/FaceFinderGUI) | DeepFace, incremental pickle archive, orientation handling | Use transactional SQLite with typed numeric buffers. Avoid executable pickle deserialization. |
| [face-recognition-search](https://github.com/bassalemi/face-recognition-search) | Local server, CUDA, perceptual deduplication | Native desktop process, SHA-256 for exact file duplicates. |
| [Photo-Finder](https://github.com/buildwithneel/Photo-Finder) | Tkinter, multi-angle references, hash-based indexing | Keep reference vectors in memory, use Qt for a virtualized gallery. |
| [face_search](https://github.com/ethan1819/face_search) | PySide6, incremental path stamps, ranked best-face retrieval | Store all boxes for redaction, fingerprint files again before writing. |
| [FaceSorter](https://github.com/ChuckBuilds/FaceSorter) | Streamlit clustering and review across identities | Limit search to one requested person per session and export only explicit selections. |

These were design references. No source code, weights or artwork were copied from the six projects.

[InsightFace](https://github.com/deepinsight/insightface#license) distinguishes its MIT code from restricted pretrained models. See [model provenance](models.md) for the independently licensed alternative. [OpenCV 4.x](https://docs.opencv.org/4.x/d0/dd4/tutorial_dnn_face.html) documents the face APIs used here. Stay on the latest checked 4.x wheel (4.14.0.94) for that API baseline despite the newer 5.x major. The [CPU wheel](https://pypi.org/project/opencv-python-headless/) keeps GUI and inference dependencies separate. [ONNX Runtime CUDA](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html) can accelerate SFace on equipped source installations. Avoid making the base runtime depend on NVIDIA libraries.

Use [Qt worker threads](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html) and [PyInstaller directory bundles](https://pyinstaller.org/en/stable/usage.html) with [replaceable Qt libraries](https://www.qt.io/development/open-source-lgpl-obligations). Version checks use PyPI release metadata and actual Windows CPython 3.12 wheels.
