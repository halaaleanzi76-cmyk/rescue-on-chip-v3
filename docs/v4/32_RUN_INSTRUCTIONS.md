# 32 — Run instructions (local demonstration, no internet required)

Research Use Only.

## Start
```
cd C:\Users\huawei\Downloads\rescue-on-chip-v3
git switch v4/rescue-on-chip-v4
.\start.ps1
```
Open http://localhost:5173 — the V4 dashboard is the home page. No login is needed for the dashboard.
The previous platform tools are under **Research Workspace** (`/workspace`).

## Demonstration
1. Press **Case 1** (SYNTHETIC, normal) → GREEN.
2. Press **Case 2** (SYNTHETIC, impairment) → GRAY "Perfusion impairment suspected — mechanism indeterminate". Press **SIMULATE TREATMENT**.
3. Press **Case 3** (SYNTHETIC, low quality) → GRAY with the abstention reasons.
4. Press **Case 4** (SYNTHETIC, with synthetic independent evidence) → the mechanism layer uses the evidence fields.
5. **Upload DSA** → choose `docs/v4/demo_inputs/case1_SYNTHETIC.dcm` (or any DICOM, compressed or not, or a PNG sequence). Tick *Already subtracted* for subtracted DSA exports.
6. Language button switches English / Arabic.

## Offline backup
Everything runs on localhost. If the laptop has no internet, the dashboard, all four cases, upload and simulation still work. Backup screenshots: `docs/v4/screenshots/`.

## Stop
```
.\stop.ps1
```
