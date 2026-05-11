"""
SciGrid-DE workflow from PyPSA docs (LOPF + optional AC power flow), step by step.

Based on: https://docs.pypsa.org/latest/examples/scigrid-lopf-then-pf/

We use geomap=False (bus x/y only) so Cartopy is not required.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

# -----------------------------------------------------------------------------
# Optional: shorten time range for a quicker test (uncomment).
# Full example = first day, hourly (24 snapshots). Each rolling window solves a LP.
# -----------------------------------------------------------------------------
# n = pypsa.examples.scigrid_de()
# n.snapshots = n.snapshots[:8]

# -----------------------------------------------------------------------------
# 1) Load the example network
#    SciGrid-style German model: buses, lines, transformers, gens, loads, storage.
# -----------------------------------------------------------------------------
n = pypsa.examples.scigrid_de()

# -----------------------------------------------------------------------------
# 2) Exploratory plots BEFORE optimization — only static inputs (e.g. p_set, p_nom)
# -----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(12, 10))

# Sum scheduled load (MW) at each bus for the first hour; reindex so every bus appears.
load_distribution = (
    n.loads_t.p_set.loc[n.snapshots[0]]
    .groupby(n.loads.bus)
    .sum()
    .reindex(n.buses.index, fill_value=0)
)

n.plot(
    ax=ax,
    geomap=False,
    bus_size=load_distribution / 30_000,
    line_width=0.05,
    title="Load distribution (p_set, first snapshot; before OPF)",
)
plt.tight_layout()
plt.savefig("scigrid_load.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_load.png")
plt.show()

# Nameplate capacity by fuel/technology (MW) — “how much could this fleet generate?”
print("Installed capacity by carrier [MW]:\n")
print(n.generators.groupby("carrier")["p_nom"].sum().round(1))
print("\nStorage units by carrier [MW]:\n")
print(n.storage_units.groupby("carrier")["p_nom"].sum().round(1))

# Six map panels: geographic spread of capacity for major techs (still static p_nom).
techs = ["Gas", "Brown Coal", "Hard Coal", "Wind Offshore", "Wind Onshore", "Solar"]
n_cols = 3
n_rows = (len(techs) + n_cols - 1) // n_cols
size = 6
fig, axes = plt.subplots(
    nrows=n_rows,
    ncols=n_cols,
    figsize=(size * n_cols, size * n_rows),
)
axes = np.atleast_1d(axes).ravel()

for i, tech in enumerate(techs):
    ax = axes[i]
    gens = n.generators[n.generators.carrier == tech]
    gen_distribution = (
        gens.groupby("bus").sum()["p_nom"].reindex(n.buses.index, fill_value=0)
    )
    n.plot(
        ax=ax,
        geomap=False,
        bus_size=gen_distribution / 20_000,
        line_width=0.05,
    )
    ax.set_title(tech)

for j in range(len(techs), len(axes)):
    axes[j].set_visible(False)

fig.tight_layout()
plt.savefig("scigrid_by_carrier.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_by_carrier.png")
plt.show()

# -----------------------------------------------------------------------------
# 3) Rolling-horizon LINEAR optimal power flow (LOPF)
#
#    - s_max_pu scales the thermal limit used in the LP (here 0.7 → max 70% of s_nom).
#      Docs: rough headroom for security / reactive — not a full N-1 SCOPF.
#    - A few lines get larger s_nom so the day remains feasible.
#    - optimize_with_rolling_horizon: solve in blocks of `horizon` snapshots, chain
#      storage state between blocks (overlap=0 means no shared hours between LP windows).
# -----------------------------------------------------------------------------
contingency_factor = 0.7
n.lines.s_max_pu = contingency_factor

# Relax specific corridors if the case would otherwise be infeasible (from official example).
n.lines.loc[["316", "527", "602"], "s_nom"] = 1715

n.optimize.optimize_with_rolling_horizon(horizon=4, overlap=0)

# -----------------------------------------------------------------------------
# 4) Dispatch time series after LOPF — who actually produces when?
#
#    generators_t.p = optimised active power per generator per hour.
#    Group by carrier and plot stacked “area” = merit-order + grid outcome over the day.
# -----------------------------------------------------------------------------
p_by_carrier = n.generators_t.p.T.groupby(n.generators.carrier).sum().T
# Drop carriers whose peak output is tiny so the legend stays readable.
to_drop = p_by_carrier.max()[p_by_carrier.max() < 1700].index
p_by_carrier.drop(to_drop, axis=1, inplace=True)

colors = {
    "Brown Coal": "brown",
    "Hard Coal": "k",
    "Nuclear": "r",
    "Run of River": "green",
    "Wind Onshore": "blue",
    "Solar": "yellow",
    "Wind Offshore": "cyan",
    "Waste": "orange",
    "Gas": "orange",
}
cols = [
    "Nuclear",
    "Run of River",
    "Brown Coal",
    "Hard Coal",
    "Gas",
    "Wind Offshore",
    "Wind Onshore",
    "Solar",
]
p_by_carrier = p_by_carrier[[c for c in cols if c in p_by_carrier.columns]]

fig, ax = plt.subplots()
c = [colors[col] for col in p_by_carrier.columns]
p_by_carrier.div(1e3).plot(kind="area", ax=ax, lw=0, color=c, alpha=0.7)
ax.legend(ncol=3, loc="upper left", bbox_to_anchor=(0, 1.02, 1, 0.2), frameon=False)
ax.set_ylabel("GW")
ax.set_xlabel("")
ax.set_title("Dispatch by carrier after LOPF")
plt.tight_layout()
plt.savefig("scigrid_dispatch_by_carrier.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_dispatch_by_carrier.png")
plt.show()

# -----------------------------------------------------------------------------
# 5) Storage — pumped hydro power and state of charge over the day
# -----------------------------------------------------------------------------
fig, ax = plt.subplots()

p_storage = n.storage_units_t.p.sum(axis=1)
state_of_charge = n.storage_units_t.state_of_charge.sum(axis=1)
p_storage.plot(label="Pumped hydro dispatch (MW)", ax=ax)
state_of_charge.plot(label="State of charge (MWh)", ax=ax)

ax.axhline(0, color="k", lw=0.5, ls="--")
ax.legend()
ax.set_ylabel("MW / MWh")
ax.set_xlabel("")
ax.set_title("Storage after LOPF")
plt.tight_layout()
plt.savefig("scigrid_storage.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_storage.png")
plt.show()

# -----------------------------------------------------------------------------
# 6) Line loading from the LINEAR model at one chosen hour
#
#    lines_t.p0 = active power at bus0 end; compare to s_nom nominal MVA rating.
#    With s_max_pu=0.7 the LP kept |loading| <= 0.7 (see describe max ~0.7).
# -----------------------------------------------------------------------------
now = n.snapshots[4]  # e.g. 03:00 or 04:00 depending on indexing — same idea as docs
loading_linear = n.lines_t.p0.loc[now] / n.lines.s_nom
print("\nLine loading (linear OPF) stats at", now)
print(loading_linear.describe())

fig, ax = plt.subplots(figsize=(12, 10))
n.plot(
    ax=ax,
    geomap=False,
    line_color=loading_linear.abs(),
    line_cmap="viridis",
    title=f"Line loading |p0|/s_nom (linear OPF) at {now}",
    bus_size=1e-3,
    line_width=0.05,
)
plt.tight_layout()
plt.savefig("scigrid_line_loading_linear.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_line_loading_linear.png")
plt.show()

# -----------------------------------------------------------------------------
# 7) Locational marginal prices (LMP) at the same hour — shadow prices of bus balance
# -----------------------------------------------------------------------------
print("\nBus LMP (€/MWh) at", now)
print(n.buses_t.marginal_price.loc[now].describe())

fig, ax = plt.subplots(figsize=(12, 10))
# Hexbin: smooth regional view of prices on bus coordinates
hb = ax.hexbin(
    n.buses.x,
    n.buses.y,
    gridsize=20,
    C=n.buses_t.marginal_price.loc[now],
    cmap="viridis",
    zorder=-1,
)
n.plot(ax=ax, geomap=False, line_width=0.05, bus_size=0)
plt.colorbar(hb, ax=ax, label="Locational marginal price (€/MWh)")
ax.set_title(f"LMP at {now}")
plt.tight_layout()
plt.savefig("scigrid_lmp_hexbin.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_lmp_hexbin.png")
plt.show()

# -----------------------------------------------------------------------------
# 8) Curtailment example (Wind Onshore)
#
#    available = p_max_pu * p_nom  (time-varying max feasible output)
#    dispatched = optimised output from LOPF
#    curtailed ≈ max(0, available - dispatched)  (wind “thrown away” due to grid/cost)
# -----------------------------------------------------------------------------
carrier = "Wind Onshore"
capacity = n.generators.groupby("carrier").sum().at[carrier, "p_nom"]
p_available = n.generators_t.p_max_pu.multiply(n.generators["p_nom"])
p_available_by_carrier = p_available.T.groupby(n.generators.carrier).sum().T
# Per carrier: "room" minus what LOPF actually dispatched (aligned by index & columns).
p_curtailed_by_carrier = p_available_by_carrier.sub(p_by_carrier, fill_value=0)

p_df = pd.DataFrame(
    {
        f"{carrier} available": p_available_by_carrier[carrier],
        f"{carrier} dispatched": p_by_carrier[carrier],
        f"{carrier} curtailed": p_curtailed_by_carrier[carrier],
    }
)
p_df[f"{carrier} capacity"] = capacity
p_df.loc[p_df[f"{carrier} curtailed"] < 0, f"{carrier} curtailed"] = 0

fig, ax = plt.subplots()
p_df[[f"{carrier} dispatched", f"{carrier} curtailed"]].plot(
    kind="area", ax=ax, lw=0
)
p_df[[f"{carrier} available", f"{carrier} capacity"]].plot(ax=ax)
ax.set_xlabel("")
ax.set_ylabel("Power [MW]")
ax.set_ylim([0, 40_000])
ax.set_title("Wind Onshore: available vs dispatched vs curtailed")
ax.legend()
plt.tight_layout()
plt.savefig("scigrid_curtailment_wind.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_curtailment_wind.png")
plt.show()

# -----------------------------------------------------------------------------
# 9) NON-LINEAR (AC) power flow — after LOPF
#
#    Idea: LOPF chose P dispatch with LINEAR network equations. AC pf() recomputes
#    voltages, angles, reactive flows for the SAME scheduled P (roughly), using full
#    AC Newton–Raphson.
#
#    fix_optimal_dispatch(): freeze optimised P (and related) as setpoints for pf().
#    control='PV': fix P and |V| at most generators (we don't have Q schedules).
#    A few PQ buses: fix P and Q — needed so the Jacobian is not singular.
# -----------------------------------------------------------------------------
n.optimize.fix_optimal_dispatch()

# Nearly all generators behave as PV in PyPSA AC PF: P fixed, voltage magnitude fixed.
n.generators.control = "PV"

# Pick generators at one bus to be PQ (P and Q fixed) — example uses bus "492".
f = n.generators[n.generators.bus == "492"]
n.generators.loc[f.index, "control"] = "PQ"

# Run AC power flow for all snapshots in the network (full first day).
info = n.pf()

# If any snapshot failed to converge, we'd see True here.
print("\nAny AC PF failed to converge?", bool((~info.converged).any().any()))

# Compare line loading AFTER AC PF — can differ from linear OPF; 0.7 cap was LP-only.
loading_ac = n.lines_t.p0.loc[now] / n.lines.s_nom
print("\nLine loading (after AC pf) stats at", now)
print(loading_ac.describe())

# Voltage angle difference across each line (degrees) — AC physics check.
ang0 = n.buses_t.v_ang.loc[now].reindex(n.lines.bus0).values
ang1 = n.buses_t.v_ang.loc[now].reindex(n.lines.bus1).values
delta_deg = (ang0 - ang1) * 180 / np.pi
print("\nVoltage angle difference across lines (deg) at", now)
print(pd.Series(delta_deg, index=n.lines.index).describe())

# Reactive power injection at buses after AC PF (positive / negative coloring).
fig, ax = plt.subplots(figsize=(12, 10))
q = n.buses_t.q.loc[now]
bus_color = q.map(lambda x: "b" if x < 0 else "r")
n.plot(
    bus_size=q.abs() / 1e4,
    ax=ax,
    geomap=False,
    bus_color=bus_color,
    line_width=0.05,
    title="Reactive power at buses after AC PF\n(blue=Q<0, red=Q>0)",
)
plt.tight_layout()
plt.savefig("scigrid_reactive_pf.png", dpi=150, bbox_inches="tight")
print("Saved scigrid_reactive_pf.png")
plt.show()

print("\nDone. Outputs: scigrid_*.png in this directory.")
