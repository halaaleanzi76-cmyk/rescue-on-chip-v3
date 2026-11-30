# Search log: measured datasets for engine validation (B, agreement with independent measurements)

Search period: late November 2026. Tools: web search (general, PubMed/PMC, arXiv, MDPI), Europe PMC REST, NCBI E-utilities, arXiv PDF and the built-in browser for pages that block scripts. No CAPTCHA or bot check was bypassed. Pages that refused automated access were either opened normally in the browser or recorded as "not retrieved".
This complements `SOURCES.json` (the earlier clinical and BBB-chip sources, all background-only).

## Accepted (used for quantitative comparison)
| ID | Study | DOI / URL | License / redistribution | What data | Engine |
|---|---|---|---|---|---|
| S1 | Poiseuille JLM (1846), glass capillaries, distilled water, 10 °C, as transcribed in Sutera & Skalak (1993) | Primary: Mém. Savants Étrangers IX:433–544 (public domain). Transcription: doi:10.1146/annurev.fl.25.010193.000245; PDF copy at https://web.iitd.ac.in/~pmvs/courses/mcl702/poiseuille.pdf | 1846 data are public domain. The 1993 review is © Annual Reviews, so only the cited numbers are stored and the PDF is not redistributed | Raw: tube A (3 pressure/efflux runs + geometry). Aggregate: K'' at 10 °C. Derived: K''(T) fit | `simulation.engine.flow_ul_min` (+ vascular single segment) |
| S2 | Büker O, Stolt K, Batista E, Maldonado R. Metrology 2026, 6(4):90 | doi:10.3390/metrology6040090, https://www.mdpi.com/2673-8244/6/4/90 | MDPI open access (normally CC BY 4.0; the license line was not machine-read). Raw data "available on request". Only the table numbers are stored, with citation | Tables 3–4: reference flow vs Δp for a rigid 50×50 µm × 40 mm TOPAS channel. Table 5: GUM budget | `flow_ul_min` and the vascular single segment |

## Rejected or not usable (with reasons)
| Candidate | Why not used |
|---|---|
| Guermonprez, Michelin, Baroud 2015, "Flow distribution in parallel microfluidic networks…", Biomicrofluidics (2015), doi:10.1063/1.4932305 (PMC4600080). Ladder network, 10 branches, branch flows measured | **In scope for the vascular solver** (rigid-network resistance model vs measured branch flows). But the full text could not be retrieved: the PMC page returned a bot-check to automated fetch, and the publisher (AIP) does not allow full-text download through the NCBI or Europe PMC APIs ("publisher does not allow downloading"). The values also appear to be figure-only. **Not used. Best next candidate:** obtain the PDF manually (the user's library access) and the authors' data. |
| Case, Liu, Kiss, Angilella, Motter 2019, "Braess's paradox and programmable behaviour in microfluidic networks", Nature 574:647 (arXiv:2005.13567) | Out of model scope. The networks are deliberately **nonlinear** (inertial obstacle arrays, Re up to ~10²) and made of PDMS. The engines are linear Poiseuille. |
| "Experimental investigation and computational modeling of hydrodynamics in bifurcating microchannels", Biomed. Microdevices, doi:10.1007/s10544-007-9143-6 (PMC2580727) | Possibly in scope (flow split + resistance). Not retrieved within this session; the abstract reports measured resistance 25–30 % above Navier–Stokes. **Not used**, and no numbers are taken from it. |
| Akbari, Sinton, Bahrami 2009, J. Fluids Eng. (rectangular microchannel Δp) | PDMS channels; the paper notes that channel deformation makes Δp non-linear in Q, which is outside the rigid-wall scope. |
| Kohl et al. 2005 and Brutin & Tadrist (microtube Δp vs Re) | Paywalled. No tabulated raw values obtained. |
| "Characterization of fluid dynamic behaviour and channel wall effects in microtube" (Int J Heat Fluid Flow 2005) | Paywalled. Only the abstract was seen. |
| Fused-silica microtubes 2.5–10 µm (Acta Mech Sin 2015) | Reports non-Poiseuille behaviour at small radii (electroviscous/size effects). The engine does not model these, and the data were not retrieved. |
| BBB-chip permeability studies (e.g. PMC12508954 in `SOURCES.json`) | **Circular for validation.** Published permeability values are themselves computed by fitting a well-mixed two-compartment model. The engine takes permeability as an **input**, so reproducing a receiver curve from a reported Papp only re-derives the authors' own reduction. Raw receiver time courses with independent geometry and flow were not found in open data. |
| Microfluidic washout / step-response studies (PLOS ONE 2008 gene-induction switch; stopped-flow dead-time papers; flow-injection plugs) | No study found with an open, tabulated outflow concentration vs time **and** an independently known dead volume and flow. The published dead times are defined through the same Q/V relation (circular), or are diffusion- or membrane-limited. |

## Explicit statements required by the task
* **Network flow distribution (vascular solver, multi-branch):** no in-scope dataset with usable measured values was obtained. The vascular solver is compared with real data only in its single-segment form (S1 and S2).
* **Dead-volume washout (`simulate()` washout):** no in-scope dataset with usable measured values found.
* **Two-compartment permeability tracer:** no non-circular validation dataset found, so not validated against measurements.
* **Prescribed pressure transients:** these are user-prescribed exponential relaxations, not predictions, so a validation is not meaningful without the user's own controller measurements.
