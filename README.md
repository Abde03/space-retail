<div align="center">

<a href="https://retail.abde.live/"><img src="docs/images/banner.png" alt="Space Retail: what shoppers do in front of your shelves. retail.abde.live" width="100%"></a>

<br>

[![Website](https://img.shields.io/badge/Website-retail.abde.live-0f62fe?style=flat-square)](https://retail.abde.live/)
[![Try it live](https://img.shields.io/badge/Try_it-live-0f62fe?style=flat-square)](https://retail.abde.live/#live)
[![Tests](https://github.com/Abde03/space-retail/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Abde03/space-retail/actions/workflows/tests.yml)
[![License AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-161616?style=flat-square)](LICENSE)

![Python 3.11](https://img.shields.io/badge/Python-3.11-393939?style=flat-square&logo=python&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-ByteTrack-393939?style=flat-square)
![Streamlit](https://img.shields.io/badge/Streamlit-393939?style=flat-square&logo=streamlit&logoColor=white)
![React](https://img.shields.io/badge/React-393939?style=flat-square&logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-393939?style=flat-square&logo=typescript&logoColor=white)
![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-Web-393939?style=flat-square&logo=onnx&logoColor=white)

**[See the demo](https://retail.abde.live/#demo)** · **[Try it with a video](https://retail.abde.live/#live)** · **[Install](#installation)** · **[Accuracy and limits](#accuracy-and-limits)**

**English** · [Français](README.fr.md)

</div>

## What it shows

One fixed camera is enough. The tool follows each person, counts visits and stops in front of each shelf, then points out the shelves that differ from the others.

<div align="center">
<img src="docs/images/parcours.gif" alt="Shoppers' paths drawn in blue on the store video" width="100%">
<br><sub>Each person's last 12 seconds of walking. Computer-generated store by NVIDIA.</sub>
</div>

<br>

<table>
<tr>
<td width="50%"><img src="docs/images/shelves.jpg" alt="Four floor zones, one in front of each shelf"></td>
<td width="50%"><img src="docs/images/chaleur.jpg" alt="Blue heatmap over the picture of the store"></td>
</tr>
<tr>
<td valign="top"><b>Shelves</b><br>Visits, and stops of at least 3 s, in front of each shelf.</td>
<td valign="top"><b>Heatmap</b><br>Where shoppers spend the most time.</td>
</tr>
<tr>
<td width="50%"><img src="docs/images/your-zone.jpg" alt="A blue zone with four handles, drawn by the visitor"></td>
<td width="50%"><img src="web/public/media/app-dashboard.jpg" alt="Streamlit dashboard with paths, stop rate and heatmap"></td>
</tr>
<tr>
<td valign="top"><b>Your zone</b><br>Draw a zone on the picture: the figures update at once.</td>
<td valign="top"><b>Full app</b><br>The Streamlit dashboard, for whole videos, in English or French.</td>
</tr>
</table>

## Try it without installing anything

On **[retail.abde.live](https://retail.abde.live/)**, in English or French:

- **The demo** shows the results of two public videos, already analysed.
- **The live version** analyses a sample or the first 30 seconds of your own video. The tool proposes the shelves; you accept, correct or refuse each one.
- **Your video stays on your computer.** Everything is computed in the browser.

<div align="center">
<a href="https://retail.abde.live/#demo"><img src="docs/images/demo-en.png" alt="Advice view of the demo: shelf 4 is named as a cold spot" width="100%"></a>
</div>

> [!NOTE]
> The live version needs a computer. On a phone, the site sends visitors to the demo.

## Installation

Python 3.11, no graphics card needed. Allow about 2 GB for the packages and 350 MB for the models, downloaded at the first analysis. The commands are for Windows PowerShell.

```powershell
git clone https://github.com/Abde03/space-retail.git
```

```powershell
cd space-retail
```

```powershell
py -3.11 -m venv $HOME\.venvs\space-retail
```

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m streamlit run app.py
```

The dashboard opens on a **simulated store**, so you can explore everything without a video or a model. That data is invented, and labelled as such. The app opens in English; French is at the top of the sidebar.

<details>
<summary><b>Turn on automatic shelf proposals</b> (optional)</summary>

<br>

Download `best.pt` (20.5 MB) from [cheesecz/shelf-segmentation](https://huggingface.co/cheesecz/shelf-segmentation) and save it as `models/shelf-seg.pt`. A `.pt` file can contain code: the app checks its fingerprint and refuses any other file.

</details>

<details>
<summary><b>Why is the environment outside the project?</b></summary>

<br>

In a deep folder, PyTorch goes over the maximum path length on Windows.

</details>

## How to use it

1. Open **New analysis** and choose a video.
2. **Check the shelves it found, one by one**: accept, refuse, rename, change the type, adjust the width or draw a better zone. The analysis does not start while a section is waiting for an answer. You can then add your own zones, on the **floor in front of the shelf**.
3. Optionally, add a **Staff** zone, for example behind the checkout, so that employees are not counted as shoppers.
4. Start the analysis. The result is saved in `data/sessions` and opens in the dashboard.
5. Changed something in the shop? Film again with the same camera, reuse the same zones, and open **Before and after**. For each shelf, it says whether visits and stops really changed, or whether the difference is too small to be sure.

## How it works

**Video** → **proposed shelves** → **your approval** → **detection** → **tracking** → **visits and stops** → **advice**

| Step | Technology | File |
|---|---|---|
| Zone proposals, optional | YOLO11s-seg trained on shelves | `space_retail/shelves.py` |
| Person detection | YOLO11n | `space_retail/pipeline.py` |
| Tracking | ByteTrack, plus clothing colour | `space_retail/tracking.py` |
| Joining broken paths | Clothing colour, position, time gap | `space_retail/stitch.py` |
| Reaching arms and shoppers bending down, during stops | YOLO11n-pose | `space_retail/reach.py` |
| Detailed actions, optional | VideoMAE (Something-Something V2) | `space_retail/actions.py` |
| Visits, stops, paths, funnel | pandas | `space_retail/analytics.py` |
| Profile of each shelf and advice | Explicit rules, backed by figures | `space_retail/insights.py` |
| Before and after | Difference between two shares, with a margin of error | `space_retail/compare.py` |
| Interface | Streamlit, Plotly | `app.py`, `space_retail/charts.py` |

A **stop** is a presence of at least 3 s at a shelf (adjustable). Each step of the funnel is a subset of the one before. A path that spends at least half its time in a **staff** zone is left out of every figure.

## Accuracy and limits

Measured once on 3 minutes of a computer-generated supermarket whose exact positions are known, at 960 pixels:

| | Truth | Simple tracking (ByteTrack) | Space Retail |
|---|:---:|:---:|:---:|
| Paths | 32 | 82 | **42** |
| Stop at a shelf | 81% | 43% | **57%** |
| Identity accuracy (IDF1) | 100% | 37% | **63%** |
| Matching shelf profiles | – | 1 of 4 | **3 of 4** |

The comparison was checked on simulated stores: with nothing changed, 3 of 59 comparisons raised a false alarm. With two real changes and about 90 shoppers each time, it found them in 26 and 21 of 30 tries.

> [!IMPORTANT]
> Totals are **paths, not unique shoppers**: someone lost from view can be counted twice. Proposed shelves must be checked, and the advice gives leads, not proven causes.

Every measurement, the method and the detailed limits are in [docs/measurements.md](docs/measurements.md).

## Development

<details>
<summary><b>Website</b></summary>

<br>

The `web/` folder holds the site (Vite, React, TypeScript). It needs no Python server.

```powershell
npm --prefix web install
```

```powershell
npm --prefix web run dev
```

- **Contact details shown:** `web/src/config.ts`. An empty field stays hidden.
- **Publish on Vercel:** import this repository and keep the proposed settings; `vercel.json` does the rest. Elsewhere, `npm --prefix web run build` creates `web/dist`, which any static file host can serve.
- **Update the demo:** `scripts/export_web.py` reads the analyses in `data/sessions`. Never add a video of real shoppers: people the detector misses are not blurred.
- **Models for the live version:** `scripts/export_models.py` converts both models into `web/public/models` (needs `pip install onnx`).
- **Same tracking:** `web/src/live` mirrors `tracking.py`, `stitch.py` and `shelves.py`. After a change, run `scripts/export_live_test.py` and `scripts/export_live_shelves.py`, then the tests: from the same detections, the browser must follow the same people as Python. It analyses at 640 pixels when the computer is too slow for 960, and then sees distant people less well.
- **Same figures:** `npm --prefix web test` checks that the browser version gives the figures of `analytics.py` on both clips.

</details>

<details>
<summary><b>Tests</b></summary>

<br>

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m pytest -q
```

```powershell
npm --prefix web test
```

Check with the real models, on a clip made from a photo:

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe scripts\check_models.py
```

</details>

## Privacy

Processing is local. In the annotated video, the top of each detected figure is blurred (at least 40% of its height, more if an arm is raised, and up to the whole figure if the bottom of the picture cuts the person off); a person who is not detected is not blurred. Check the video before sharing it. The original video is kept, unblurred, in `data/uploads`. Filming shoppers falls under the GDPR: notice, legal basis and retention period must be settled before any real use.

## Licenses and credits

The code in this repository is under the [AGPL-3.0](LICENSE) license. The demo videos keep their own licenses, listed in [docs/measurements.md](docs/measurements.md) and at the bottom of the site.

The shelf model is published as MIT by its author, but it derives from YOLO11, and so from Ultralytics. Ultralytics YOLO is under AGPL-3.0, and the VideoMAE weights are for non-commercial use. For a paying client, plan for an Ultralytics license and other weights for the actions.

**Pictures on this page:** computer-generated scene from [PhysicalAI-SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces) by NVIDIA, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license, brightened, with paths and zones added.

<div align="center">
<br>

Made by **[Abde](https://abde.live)** · [retail.abde.live](https://retail.abde.live/)

</div>
