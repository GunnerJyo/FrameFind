# Model inventory

Both files are the full-precision ONNX releases from [OpenCV Zoo revision 48b10fa](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7). Upstream directory READMEs cover all files in each directory, including the weights. The repository-wide licence alone was not used to infer permission.

| File | Function and terms | SHA-256 from pinned Git LFS pointer |
| --- | --- | --- |
| face_detection_yunet_2023mar.onnx | [YuNet](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet), [MIT](../models/YuNet-LICENSE.txt), 232,589 bytes | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| face_recognition_sface_2021dec.onnx | [SFace](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface), [Apache 2.0](../models/SFace-LICENSE.txt), 38,696,353 bytes | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` |

The explicit setup command `python scripts/fetch_models.py` downloads missing or invalid files to temporary paths, checks SHA-256 and replaces only verified copies. The app verifies both files before loading them and has no downloader. Portable builds include both models. To deploy offline, transfer the entire extracted distribution or provision the above files in models/ and install dependencies from a trusted wheelhouse.

A licence on weights does not certify the provenance of every training example, fairness across populations or suitability for a decision. No model is trained on the user's photos. The similarity cutoffs are product heuristics. They have not been calibrated against a representative user collection. Always check results visually.
