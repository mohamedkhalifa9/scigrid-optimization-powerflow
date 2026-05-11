import matplotlib.pyplot as plt
import pypsa
n = pypsa.Network()
n.snapshots=["now"]
# Add three buses in a triangular layout
n.add("Bus", "left", x=0, y=2)  # Top-left
n.add("Bus", "right", x=2, y=2)  # Top-right
n.add("Bus", "bottom", x=1, y=0);  # Bottom (load)
# Add a load of 100 MW at Bus2
n.add("Load", "Load3", bus="bottom", p_set=100);
# Add generators
n.add("Generator", "Gen1", bus="left", p_nom=100, marginal_cost=10)
n.add("Generator", "Gen2", bus="right", p_nom=100, marginal_cost=20)
n.add("Generator", "Gen3", bus="bottom", p_nom=100, marginal_cost=100);
# Add three lines
n.add("Line", "Line12", bus0="left", bus1="right", x=1, s_nom=100)
n.add("Line", "Line23", bus0="right", bus1="bottom", x=1, s_nom=100)
n.add("Line", "Line13", bus0="left", bus1="bottom", x=1, s_nom=10);
n.optimize()
print(f"Objective value: {n.objective} €","\n")
print(n.generators_t.p,"\n")
print(n.lines_t.p0,"\n")
print(n.buses_t.marginal_price,"\n")
print(n)
n.add("Load", "Load1", bus="left", p_set=3);
n.optimize()
print(f"Objective value: {n.objective} €","\n")
print(n.generators_t.p,"\n")
print(n.lines_t.p0,"\n")
print(n.buses_t.marginal_price,"\n")
print(n)

bus_size = (
    n.statistics.supply(groupby="bus", components=["Generator", "Load"])
    .groupby("bus")
    .sum()
)
line_flows = n.lines_t.p0.iloc[0]
bus_color = n.buses_t.marginal_price.iloc[0]
line_loading = n.lines_t.p0.iloc[0] / n.lines.s_nom
# geomap=False: toy x,y layout is not lat/lon; avoids Cartopy warnings
n.plot.map(
    geomap=False,
    bus_size=bus_size / 8000,
    line_width=line_flows / 5,
    line_flow=line_flows / 30,
    bus_color=bus_color,
    line_color=line_loading,
);

plt.show()