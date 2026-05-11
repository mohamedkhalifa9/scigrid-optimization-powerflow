# scigrid-optimization-powerflow

PyPSA workflow on **SciGrid-DE**: rolling linear OPF, plots (dispatch, loading, LMPs, curtailment), then **AC power flow** after `fix_optimal_dispatch`. Follows the official example with inline comments; maps use `geomap=False` (no Cartopy).

**Reference:** [SciGRID LOPF then PF](https://docs.pypsa.org/latest/examples/scigrid-lopf-then-pf/)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

First run downloads the SciGrid example network (~tens of MB) into PyPSA’s cache.

## Scripts

| File | Purpose |
|------|--------|
| `scigrid.py` | Full pipeline + figures (`scigrid_*.png`). Full day can take several minutes. |
| `toy_network.py` | Small 3-bus congestion / LMP example. |

## Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit: SciGrid LOPF + AC PF workflow"
git remote add origin https://github.com/mohamedkhalifa9/scigrid-optimization-powerflow.git
git branch -M main
git push -u origin main
```
