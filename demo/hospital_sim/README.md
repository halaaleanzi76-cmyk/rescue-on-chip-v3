# Live hospital demo (simulation environment, Research Use Only)

A simulated C-arm sends a finished DSA run with DICOM C-STORE to a real open-source hospital archive (Orthanc),
which forwards it automatically to the Rescue-on-Chip node. The node runs the unchanged platform API and shows the
result on the physician screen. No file is uploaded by hand.

```
cathlab.py (CATHLAB_01) --C-STORE--> Orthanc (HOSPITAL_PACS :4243, web :8043) --auto-route--> rescue_node.py (RESCUE_NODE :11112)
                                                                                                 └── POST /api/v4/analyze (platform :8000)
live screen: http://127.0.0.1:8100
```

## Run
1. Install Orthanc once (default folder `C:\Program Files\Orthanc Server`).
2. `.venv\Scripts\python.exe demo\hospital_sim\make_studies.py --real 0065_T0` (the real run needs the local AmTICIS archive; omit `--real` for synthetic only).
3. `.venv\Scripts\python.exe demo\hospital_sim\run_demo.py` (starts the platform if needed, Orthanc on its own ports, the node, and opens the screen).
4. Click a case. Close other heavy programs first: the analysis needs about 1–2 GB of free memory.

## Cases
| Button | Data | Expected screen |
| --- | --- | --- |
| حالة ١ | synthetic | green: no substantial perfusion abnormality |
| حالة ٢ | synthetic | red: perfusion impairment suspected, left territory |
| حالة ٣ | synthetic (truncated + motion) | amber: repeat the acquisition, with reasons |
| حالة ٤ | real AmTICIS injection, frontal + lateral runs, unmodified, credited (CC BY-NC-ND 4.0; never committed) | V7 two-view reperfusion grade (cross-validated AUROC 0.77), per-view scores |

Wording follows the evidence: V4 (bilateral asymmetry) is validated on synthetic data; V6 and V7 grade reperfusion extent
(mTICI), not no-reflow.
