# Live hospital demo (simulation environment, Research Use Only)

A simulated cath-lab C-arm stores a finished DSA study in a real open-source hospital archive (Orthanc). The
«سيرفر المستشفى» page is the PACS console: an auto-routing rule (on by default) makes Orthanc send every complete
angiography study to the Rescue-on-Chip platform with DICOM C-STORE, and each study also has a manual
"Send to Rescue-on-Chip" button. The platform's own API is the DICOM receiver (RESCUE_NODE:11112); the study appears
in the real dashboard under "Received from hospital PACS" and opens automatically. No file is uploaded by hand.

```
cathlab.py (CATHLAB_01) --C-STORE--> Orthanc (HOSPITAL_PACS :4243, web :8043)
   --C-STORE (auto rule or manual button on the hospital server page :8100)--> platform API (RESCUE_NODE :11112)
   --> same analysis as an upload (V4 + V6, V7 when both views) --> dashboard http://localhost:5173
```

## Run
One click (Windows, project root): **Start-Hospital-Demo.bat** (platform + PACS + hospital server page), **Start-Platform.bat** (platform only), **Stop-All.bat** (stops everything).

Or by hand:
1. Install Orthanc once (default folder `C:\Program Files\Orthanc Server`).
2. `.venv\Scripts\python.exe demo\hospital_sim\make_studies.py --real 0065_T0` (the real run needs the local AmTICIS archive; omit `--real` for synthetic only).
3. `.venv\Scripts\python.exe demo\hospital_sim\run_demo.py` (starts the platform if needed, Orthanc on its own ports with an empty archive, the hospital server page, and opens the platform and the hospital server page). Add `--keep-archive` to keep earlier studies.
4. On the hospital server page, click a case under «غرفة القسطرة». Close other heavy programs first: the analysis needs about 1–2 GB of free memory.

## Cases
| Button | Data | Expected screen |
| --- | --- | --- |
| حالة ١ | synthetic | green: no substantial perfusion abnormality |
| حالة ٢ | synthetic | red: perfusion impairment suspected, left territory |
| حالة ٣ | synthetic (truncated + motion) | amber: repeat the acquisition, with reasons |
| حالة ٤ | real AmTICIS injection, frontal + lateral runs, unmodified, credited (CC BY-NC-ND 4.0; never committed) | V7 two-view reperfusion grade (cross-validated AUROC 0.77), per-view scores |

Wording follows the evidence: V4 (bilateral asymmetry) is validated on synthetic data; V6 and V7 grade reperfusion extent
(mTICI), not no-reflow.
