
#%%
################ ROAD NETWORK BASED METRICS ################
#%% load data
import geopandas as gpd
import pandas as pd

mapmatched_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/mapmatchedTraj_roadSegments_finalOSMID.parquet')
cloaked_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')
filled_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')

#%% all crs in 2193
mapmatched_gdf = mapmatched_gdf.to_crs(2193)
cloaked_gdf = cloaked_gdf.to_crs(2193)
filled_gdf = filled_gdf.to_crs(2193)

#%% look at the columns
print(mapmatched_gdf.columns)
print(cloaked_gdf.columns)
print(filled_gdf.columns) #missing hour

#%%
filled_gdf['hour'] = pd.to_datetime(filled_gdf['unix_timestamp'], unit='s', utc=True).dt.tz_convert('Pacific/Auckland').dt.hour

#%% look at speeds are speeds under 150?
print(mapmatched_gdf.speed_kmh.max())
print(cloaked_gdf.speed_kmh.max())
print(filled_gdf.filled_speed_kmh.max())
filled_gdf['speed_kmh'] = filled_gdf['filled_speed_kmh'].copy()
print(filled_gdf.speed_kmh.max())

#%% adding speed classifications
# classify time of day
def classify_hour(h):
    if h >= 20 or h <= 6:
        return 'Nighttime'
    elif 7 <= h <= 9:
        return 'Morning Peak'
    elif 10 <= h <= 16:
        return 'Flat Peak'
    elif 17 <= h <= 19:
        return 'Evening Peak'

mapmatched_gdf['time_period'] = mapmatched_gdf['hour'].apply(classify_hour)
cloaked_gdf['time_period'] = cloaked_gdf['hour'].apply(classify_hour)
filled_gdf['time_period'] = filled_gdf['hour'].apply(classify_hour)



#%%(v) Changes in ROAD NETWORK COVERAGE - by road segment

#%% count trajectory points per road segment
n_edge_mapmatched_osm = (
    mapmatched_gdf["osmid_final"]
    .value_counts()
    .rename("n_mapmatched")
    .reset_index()
    .rename(columns={"osmid_final": "osm_id"})
)

n_edge_cloaked_osm = (
    cloaked_gdf["osmid_final"]
    .value_counts()
    .rename("n_cloaked")
    .reset_index()
    .rename(columns={"osmid_final": "osm_id"})
)

n_edge_filled_osm = (
    filled_gdf["osmid_final"]
    .value_counts()
    .rename("n_filled")
    .reset_index()
    .rename(columns={"osmid_final": "osm_id"})
)

#%% merge the counts to one df to calculate some stats for the full sample
print(len(n_edge_mapmatched_osm))   # 68,520 - all osmids with raw trajectory points 
print(len(n_edge_cloaked_osm))      # 68,130 - osmids with trajectory points after cloaking
n_trajPts_edge = n_edge_mapmatched_osm.merge(n_edge_cloaked_osm, on='osm_id', how='outer')
print(len(n_trajPts_edge))          # 68,520
print(len(n_edge_filled_osm))       # 71,279 - osmids with traj points after filling in cloaking gaps
n_trajPts_edge = n_trajPts_edge.merge(n_edge_filled_osm, on='osm_id', how='outer')
print(len(n_trajPts_edge))          # 71,633 - some edges might not have been in filled after cloaking
# must fill na with 0
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
n_trajPts_edge[cols] = n_trajPts_edge[cols].fillna(0)
n_trajPts_edge.head()


#%% calculate change number of points on road segments, including statistical significance
# get % change relative to n_mapmatched
n_trajPts_edge["pct_change_n_cloaked"] = ((n_trajPts_edge["n_cloaked"] - n_trajPts_edge["n_mapmatched"]) / n_trajPts_edge["n_mapmatched"] * 100).round(1)
n_trajPts_edge["pct_change_n_filled"]  = ((n_trajPts_edge["n_filled"]  - n_trajPts_edge["n_mapmatched"]) / n_trajPts_edge["n_mapmatched"] * 100).round(1)
n_trajPts_edge.head()

#%%
print(n_trajPts_edge["pct_change_n_cloaked"].median())
print(n_trajPts_edge["pct_change_n_filled"].median())

print(n_trajPts_edge["pct_change_n_cloaked"].std())
print(n_trajPts_edge["pct_change_n_filled"].std())

print(n_trajPts_edge["pct_change_n_cloaked"].max())
print(n_trajPts_edge["pct_change_n_filled"].max())

print(n_trajPts_edge["pct_change_n_cloaked"].min())
print(n_trajPts_edge["pct_change_n_filled"].min())

#%%
n_trajPts_edge.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/countsOnEdges.parquet')

#%% have this change in number of points on road segment as boxplot?
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

cols = [
    "pct_change_n_cloaked",
    "pct_change_n_filled"
]

df_long = (
    n_trajPts_edge[cols]
    .replace([float("inf"), -float("inf")], pd.NA)
    .dropna()
    .melt(var_name="metric", value_name="pct_change")
)

# nicer labels
df_long["metric"] = df_long["metric"].map({
    "pct_change_n_cloaked": "Cloaked",
    "pct_change_n_filled": "Filled"
})

sns.set_theme(style="whitegrid")

plt.figure(figsize=(6, 5))
sns.boxplot(
    data=df_long,
    x="metric",
    y="pct_change",
    showfliers=False,   # important if you have huge outliers
    width=0.5
)

plt.ylabel("Percentage change")
plt.xlabel("")
plt.title("Distribution of % change in trajectory points per edge")

plt.tight_layout()
plt.show()
#%%
summary = df_long.groupby("metric")["pct_change"].agg(
    min="min",
    Q1=lambda x: x.quantile(0.25),
    median="median",
    Q3=lambda x: x.quantile(0.75),
    max="max"
)
summary["IQR"] = summary["Q3"] - summary["Q1"]
print(summary)

#%% look at proportion of roads that are covered by trajectories
# all roads in Auckland, or only roads that had raw trajectories before 
# is there a threshold number of points for us to consider a road segment as having data

# had data before vs had no data after
# had data before: n_trajPts_edge.n_mapmatched != 0
# had no data before: n_trajPts_edge.n_mapmatched == 0

# edges with data before
df_had_data = n_trajPts_edge[n_trajPts_edge["n_mapmatched"] != 0].copy()

# edges with no data before (extra edges)
df_no_data = n_trajPts_edge[n_trajPts_edge["n_mapmatched"] == 0].copy()

# Quick counts
print("Rows with data before:", len(df_had_data))
print("Rows with no data before (extra edges):", len(df_no_data))

# columns to check
cols = ["n_cloaked", "n_filled"]

for col in cols:
    zero_count = (df_had_data[col] == 0).sum()
    total_count = len(df_had_data)
    pct_zero = zero_count / total_count * 100
    print(f"{col}: {zero_count} rows with 0, {pct_zero:.2f}% of df_had_data")





#%% add counts to road geometry
#osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
# isthmus only for maps - clipped in Qgis
osm_roads_akl = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype("int64")
osm_roads_akl.to_crs(2193, inplace=True) 
osm_roads_akl.head()

#%%
all_roads_akl_n = osm_roads_akl.merge(n_trajPts_edge, on='osm_id', how="left")
# na is not 0 counts, it is no data
#t_roads_akl_n = osm_roads_akl.merge(n_trajPts_edge, on='osm_id', how="right")



#%% look at length of roads covered instead?
# calculate length for each segment and sum it up
t_roads_akl_n['length_m'] = t_roads_akl_n.geometry.length

# then calculate length of road segments with data
cols = ["n_mapmatched", "n_cloaked", "n_filled"]

# Initialize dictionary to store sums
length_sums = {}

for col in cols:
    # Sum 'length_m' only for rows where the column is not 0
    length_sums[col] = t_roads_akl_n.loc[t_roads_akl_n[col] != 0, "length_m"].sum()

# Convert to Series for nicer display
length_sums = pd.Series(length_sums)
length_sums_km = length_sums / 1000
print(length_sums_km)

# % change
baseline = length_sums_km["n_mapmatched"]
pct_change = (length_sums_km - baseline) / baseline * 100
print(pct_change)


#%%
gdf = all_roads_akl_n.copy()

#%% map 1: counts per road segment for each trajectory release version
# %%
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

# Columns and titles
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = ["Map-matched", "Cloaked", "Filled"]

n_bins = 5
cmap = plt.get_cmap("Reds")
nan_color = "#eeeeee"   # light grey for NaN
zero_color = "#999999"  # darker grey for zero

# Quantile bins for all non-zero, non-NaN values
all_values = pd.concat([gdf[col].astype(float) for col in cols])
bins = np.quantile(all_values.replace(0, np.nan).dropna(), np.linspace(0, 1, n_bins+1))

# Figure
fig = plt.figure(figsize=(18,6))
gs = fig.add_gridspec(1,4,width_ratios=[1,1,1,0.05], wspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = fig.add_subplot(gs[0,i])
    values = gdf[col].astype(float)
    
    # Initialize color series as NaN
    color_series = pd.Series(nan_color, index=gdf.index)
    
    # Zeros
    mask_zero = (values == 0)
    color_series.loc[mask_zero] = zero_color
    
    # Valid positive values
    mask_valid = values.notna() & (values != 0)
    binned = pd.cut(values[mask_valid], bins=bins, include_lowest=True)
    colors_list = [cmap(j / n_bins) for j in range(n_bins)]
    color_series.loc[mask_valid] = [colors_list[code] for code in binned.cat.codes]
    
    # Plot
    gdf.plot(color=color_series, edgecolor='black', linewidth=0.3, ax=ax)
    ax.set_title(title)
    ax.set_axis_off()

# Custom legend for zeros, NaNs, and positive bins
# Use same cmap + bins for positive values
handles = [Patch(facecolor=nan_color, edgecolor='black', label='No data'),
           Patch(facecolor=zero_color, edgecolor='black', label='Zero')]
# Add Reds bins
for j in range(n_bins):
    label = f"{int(round(bins[j]))} - {int(round(bins[j+1]))}"
    handles.append(Patch(facecolor=colors_list[j], edgecolor='black', label=label))

# Add legend (colorbar replacement)
ax_legend = fig.add_subplot(gs[0,3])
ax_legend.axis('off')
ax_legend.legend(handles=handles, loc='center', title="Points on road", frameon=False)

plt.show()

#%% jenks
# %%
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

# Columns and titles
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = ["Map-matched", "Cloaked", "Filled"]

n_bins = 5
cmap = plt.get_cmap("Reds")
nan_color = "#eeeeee"   # light grey for NaN
zero_color = "#999999"  # darker grey for zero

# ------------------------------------------------------------------
# JENKS BREAKS (shared across all maps, excluding 0 and NaN)
# ------------------------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[(all_values > 0) & all_values.notna()]

jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
bins = np.concatenate(([valid.min()], jenks.bins))

# Colors for bins
colors_list = [cmap(j / n_bins) for j in range(n_bins)]

# ------------------------------------------------------------------
# FIGURE
# ------------------------------------------------------------------
fig = plt.figure(figsize=(18, 6))
gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 0.05], wspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = fig.add_subplot(gs[0, i])
    values = gdf[col].astype(float)

    # Default all NaN
    color_series = pd.Series(nan_color, index=gdf.index)

    # Zeros
    mask_zero = values == 0
    color_series.loc[mask_zero] = zero_color

    # Positive values → Jenks bins
    mask_valid = values > 0
    bin_ids = np.digitize(values[mask_valid], bins, right=True) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)

    color_series.loc[mask_valid] = [colors_list[i] for i in bin_ids]

    # Plot
    gdf.plot(
        color=color_series,
        edgecolor='black',
        linewidth=0.3,
        ax=ax
    )
    ax.set_title(title)
    ax.set_axis_off()

# ------------------------------------------------------------------
# LEGEND (zeros, NaNs, Jenks classes)
# ------------------------------------------------------------------
handles = [
    Patch(facecolor=nan_color, edgecolor='black', label='No data'),
    Patch(facecolor=zero_color, edgecolor='black', label='Zero')
]

for i in range(n_bins):
    label = f"{int(bins[i])} – {int(bins[i+1])}"
    handles.append(Patch(facecolor=colors_list[i], edgecolor='black', label=label))

ax_legend = fig.add_subplot(gs[0, 3])
ax_legend.axis('off')
ax_legend.legend(
    handles=handles,
    loc='center',
    title="Points on road",
    frameon=False
)

plt.show()

#%% jenks - legend at bottom
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

# --------------------------------------------------
# SETTINGS
# --------------------------------------------------
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = ["Map-matched", "Cloaked", "Filled"]

n_bins = 5
cmap = plt.get_cmap("Reds")

nan_color  = "#eeeeee"   # light grey for NaN
zero_color = "#999999"   # darker grey for zero

# --------------------------------------------------
# COMPUTE SHARED JENKS BREAKS (exclude 0 and NaN)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])

valid = all_values[(all_values > 0) & all_values.notna()]

jenks = mapclassify.NaturalBreaks(valid, k=n_bins)

# Exact class edges used everywhere
bins = np.concatenate(([valid.min()], jenks.bins))

# Colors for bins
colors = [cmap(i / n_bins) for i in range(n_bins)]

# --------------------------------------------------
# FIGURE LAYOUT (maps close together)
# --------------------------------------------------
fig, axes = plt.subplots(
    1, 3,
    figsize=(18, 6),
    gridspec_kw={"wspace": 0.02}
)

# --------------------------------------------------
# PLOT MAPS
# --------------------------------------------------
for ax, col, title in zip(axes, cols, titles):
    values = gdf[col].astype(float)

    # Default: NaN
    color_series = pd.Series(nan_color, index=gdf.index)

    # Zero
    mask_zero = values == 0
    color_series.loc[mask_zero] = zero_color

    # Positive values → Jenks
    mask_valid = values > 0
    bin_ids = np.digitize(values[mask_valid], bins, right=True) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)

    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]

    # Plot
    gdf.plot(
        color=color_series,
        edgecolor="black",
        linewidth=0.3,
        ax=ax
    )

    ax.set_title(title)
    ax.set_axis_off()

# --------------------------------------------------
# LEGEND (shared, correct, no decimals)
# --------------------------------------------------
handles = [
    Patch(facecolor=nan_color, edgecolor="black", label="No data"),
    Patch(facecolor=zero_color, edgecolor="black", label="Zero")
]

for i in range(n_bins):
    lo = int(round(bins[i]))
    hi = int(round(bins[i + 1]))
    handles.append(
        Patch(
            facecolor=colors[i],
            edgecolor="black",
            label=f"{lo} – {hi}"
        )
    )

fig.legend(
    handles=handles,
    loc="lower center",
    ncol=n_bins + 2,
    title="Points on road",
    frameon=False,
    bbox_to_anchor=(0.5, -0.02)
)

plt.tight_layout()
plt.show()






#%% (vi) CHANGES IN SPEED ON ROAD NETWORK
# get median speed per road segment
import geopandas as gpd
import pandas as pd

mapmatched_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/mapmatchedTraj_roadSegments_finalOSMID.parquet')
cloaked_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')
filled_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')


#%% calculate median speed by road segment
mm_speed_stats = mapmatched_gdf.groupby("osmid_final")["speed_kmh"].agg(
    mm_median_speed_kmh="median",
    mm_mean_speed_kmh="mean",
    mm_max_speed_kmh="max",
    mm_std_speed_kmh="std",
    n_mapmatched="count"
).reset_index()


c_speed_stats = cloaked_gdf.groupby("osmid_final")["speed_kmh"].agg(
    c_median_speed_kmh="median",
    c_mean_speed_kmh="mean",
    c_max_speed_kmh="max",
    c_std_speed_kmh="std",
    n_cloaked="count"
).reset_index()


filled_gdf['speed_kmh'] = filled_gdf['filled_speed_kmh'].copy()
f_speed_stats = filled_gdf.groupby("osmid_final")["speed_kmh"].agg(
    f_median_speed_kmh="median",
    f_mean_speed_kmh="mean",
    f_max_speed_kmh="max",
    f_std_speed_kmh="std",
    n_filled="count"
).reset_index()


speed_stats = mm_speed_stats.merge(c_speed_stats, on='osmid_final', how='left') # left because we only want osmids that had speed originally
speed_stats = speed_stats.merge(f_speed_stats, on='osmid_final', how='left')
speed_stats.head()


#%% debugging
o = mapmatched_gdf[mapmatched_gdf['osmid_final'] == 1361659981]
print(o['speed_kmh'].median()) # median speed is 0
print(o['speed_kmh'].unique()) # all speed are 0 in km/h

# look at speed in m/s
print(o['speed'].median()) # also 0
print(o['speed'].unique()) # 



#%% 
speed_stats_raw = speed_stats.copy()

#%% prep data
print(len(speed_stats))
# drop median speeds of 0
speed_stats = speed_stats[speed_stats["mm_median_speed_kmh"] > 0].copy()
print(len(speed_stats))

# must have at least two observations contributing to median speed
speed_stats = speed_stats[speed_stats["n_mapmatched"] > 2].copy()

print(len(speed_stats))



#%% calculate changes in median speed based on std on that segemnt.
import numpy as np

# raw differences (optional but often useful)
speed_stats["diff_c_mm"] = speed_stats["c_median_speed_kmh"] - speed_stats["mm_median_speed_kmh"]
speed_stats["diff_f_mm"] = speed_stats["f_median_speed_kmh"] - speed_stats["mm_median_speed_kmh"]

# standardised differences (multiples of mm std)

# but how does na std impact speed change calculations
speed_stats["change_std_c_mm"] = speed_stats["diff_c_mm"] / speed_stats["mm_std_speed_kmh"]
speed_stats["change_std_z_f_mm"] = speed_stats["diff_f_mm"] / speed_stats["mm_std_speed_kmh"]

print(speed_stats["change_std_c_mm"].min())     # -7
print(speed_stats["change_std_z_f_mm"].min())   # -8
print(speed_stats["change_std_c_mm"].max())     # 18
print(speed_stats["change_std_z_f_mm"].max())   # 174
# all inf - if std is 0
speed_stats.head()


#%% must add geometry
speed_stats = speed_stats.rename(columns={"osmid_final": "osm_id"})
#osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype(int)

speed_stats_geom = osm_roads_akl.merge(speed_stats, on='osm_id', how='right') # only keeping osmids with speed info
# if left, streets with no speeds would be na
speed_stats_geom.head()


#%%
print(speed_stats_geom.change_std_c_mm.min()) # negative
print(speed_stats_geom.change_std_z_f_mm.min())
print(speed_stats_geom.change_std_c_mm.isna().any()) # True
print(speed_stats_geom.change_std_z_f_mm.isna().any())

#%% how can change be na?



#%%
gdf = speed_stats_geom.copy()
#%% map median speed and change in median speed
#%% map median speed and change in median speed (zeros treated normally)
#%% map median speed and change in median speed (zeros normal)
#%% map median speed and change in median speed (black background)
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

cols = ["change_std_c_mm", "change_std_z_f_mm"]
titles = ["Cloaked", "Filled"]

n_bins = 5
cmap = plt.get_cmap("Reds")
nan_color  = "#222222"   # dark grey for NaN on black background

# --------------------------------------------------
# COMPUTE SHARED JENKS BREAKS (exclude NaN)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[all_values.notna()]

# Use Jenks if enough unique values, else linspace
if valid.nunique() > n_bins:
    jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
    bins = jenks.bins
else:
    bins = np.linspace(valid.min(), valid.max(), n_bins + 1)[1:]  # upper edges only

# Colors for bins (make them brighter on black)
colors = [cmap(0.3 + 0.7 * i / n_bins) for i in range(n_bins)]

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='black')

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('black')  # black background
    values = gdf[col].astype(float)
    color_series = pd.Series(nan_color, index=gdf.index)

    mask_valid = values.notna()
    bin_ids = np.digitize(values[mask_valid], bins, right=False) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)
    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]

    gdf.plot(color=color_series, edgecolor="white", linewidth=0.3, ax=ax)  # white edges for contrast
    ax.set_title(title, color='white')
    ax.set_axis_off()

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="white", label="No data")]
lower_edges = np.concatenate(([valid.min()], bins[:-1]))

for i in range(n_bins):
    lo = int(round(lower_edges[i]))
    hi = int(round(bins[i]))
    handles.append(Patch(facecolor=colors[i], edgecolor="white", label=f"{lo} – {hi}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='white')

plt.tight_layout()
plt.show()

#%% more collurs
#%% map median speed and change in median speed (white background, color + line width by bin)
# %%
#%% map median speed and change in median speed with counts per bin
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

cols = ["change_std_c_mm", "change_std_z_f_mm"]
titles = ["Cloaked", "Filled"]

n_bins = 5
palette = plt.get_cmap("tab10")  # same colors for both maps
nan_color  = "#cccccc"   # light grey for NaN

min_linewidth = 0.3
max_linewidth = 2.0

# --------------------------------------------------
# COMPUTE BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[all_values.notna()]

if valid.nunique() > n_bins:
    jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
    bins = jenks.bins
else:
    bins = np.linspace(valid.min(), valid.max(), n_bins + 1)[1:]  # upper edges only

# Colors for bins
colors = [palette(i % 10) for i in range(n_bins)]
linewidths = np.linspace(min_linewidth, max_linewidth, n_bins)

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

# Store counts per bin
bin_counts = {col: np.zeros(n_bins, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)
    
    # Default color and line width for NaN
    color_series = pd.Series(nan_color, index=gdf.index)
    linewidth_series = pd.Series(min_linewidth, index=gdf.index)

    mask_valid = values.notna()
    bin_ids = np.digitize(values[mask_valid], bins, right=False) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)
    
    # Assign colors and line widths
    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]
    linewidth_series.loc[mask_valid] = [linewidths[i] for i in bin_ids]
    
    # Count observations per bin
    for i in range(n_bins):
        bin_counts[col][i] = (bin_ids == i).sum()

    # Plot
    gdf.plot(color=color_series, edgecolor=color_series, linewidth=linewidth_series, ax=ax)
    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins):
        lo = int(round(bins[i-1])) if i > 0 else int(round(gdf[col].min()))
        hi = int(round(bins[i]))
        print(f"  Bin {i+1} ({lo} – {hi}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
lower_edges = np.concatenate(([gdf[cols].min().min()], bins[:-1]))

for i in range(n_bins):
    lo = int(round(lower_edges[i]))
    hi = int(round(bins[i]))
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo} – {hi}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()


#%% 99th percentile of filled only
#%% map median speed and change in median speed (filter 99th percentile)
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

cols = ["change_std_c_mm", "change_std_z_f_mm"]
titles = ["Cloaked", "Filled"]

n_bins = 5
palette = plt.get_cmap("tab10")  # same colors for both maps
nan_color  = "#cccccc"   # light grey for NaN

min_linewidth = 0.3
max_linewidth = 2.0

# --------------------------------------------------
# FILTER DATA TO 99TH PERCENTILE OF change_std_z_f_mm
# --------------------------------------------------
cutoff = gdf["change_std_z_f_mm"].quantile(0.99)
gdf_filtered = gdf.copy()
gdf_filtered[cols] = gdf_filtered[cols].clip(upper=cutoff)  # cap values at 99th percentile

# --------------------------------------------------
# COMPUTE BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf_filtered[col].astype(float) for col in cols])
valid = all_values[all_values.notna()]

if valid.nunique() > n_bins:
    jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
    bins = jenks.bins
else:
    bins = np.linspace(valid.min(), valid.max(), n_bins + 1)[1:]  # upper edges only

# Colors for bins
colors = [palette(i % 10) for i in range(n_bins)]
linewidths = np.linspace(min_linewidth, max_linewidth, n_bins)

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

# Store counts per bin
bin_counts = {col: np.zeros(n_bins, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf_filtered[col].astype(float)
    
    # Default color and line width for NaN
    color_series = pd.Series(nan_color, index=gdf_filtered.index)
    linewidth_series = pd.Series(min_linewidth, index=gdf_filtered.index)

    mask_valid = values.notna()
    bin_ids = np.digitize(values[mask_valid], bins, right=False) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)
    
    # Assign colors and line widths
    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]
    linewidth_series.loc[mask_valid] = [linewidths[i] for i in bin_ids]
    
    # Count observations per bin
    for i in range(n_bins):
        bin_counts[col][i] = (bin_ids == i).sum()

    # Plot
    gdf_filtered.plot(color=color_series, edgecolor=color_series, linewidth=linewidth_series, ax=ax)
    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}' (capped at 99th percentile of change_std_z_f_mm):")
    for i in range(n_bins):
        lo = int(round(bins[i-1])) if i > 0 else int(round(values.min()))
        hi = int(round(bins[i]))
        print(f"  Bin {i+1} ({lo} – {hi}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
lower_edges = np.concatenate(([values.min()], bins[:-1]))

for i in range(n_bins):
    lo = int(round(lower_edges[i]))
    hi = int(round(bins[i]))
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo} – {hi}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()


#%% do the same, but based on the overall std?
mm_speed_median = mapmatched_gdf["speed_kmh"].median()
mm_speed_std = mapmatched_gdf["speed_kmh"].std()

print(mm_speed_median)
mm_speed_std


#%%
#%% calculate changes in median speed based on std on that segemnt.
import numpy as np

# raw differences (optional but often useful)
speed_stats_raw["diff_c_mm"] = speed_stats_raw["c_median_speed_kmh"] - speed_stats_raw["mm_median_speed_kmh"]
speed_stats_raw["diff_f_mm"] = speed_stats_raw["f_median_speed_kmh"] - speed_stats_raw["mm_median_speed_kmh"]

# standardised differences (multiples of mm std)

# but how does na std impact speed change calculations
speed_stats_raw["change_std_c_mm_allStd"] = speed_stats_raw["diff_c_mm"] / mm_speed_std
speed_stats_raw["change_std_f_mm_allStd"] = speed_stats_raw["diff_f_mm"] / mm_speed_std

print(speed_stats_raw["change_std_c_mm_allStd"].min())  # -4
print(speed_stats_raw["change_std_f_mm_allStd"].min())  # -4
print(speed_stats_raw["change_std_c_mm_allStd"].max())  # 3
print(speed_stats_raw["change_std_f_mm_allStd"].max())  # 4

#%%
speed_stats_raw = speed_stats_raw.rename(columns={"osmid_final": "osm_id"})
speed_stats_geom_raw = osm_roads_akl.merge(speed_stats_raw, on='osm_id', how='right') # only keeping osmids with speed info
gdf = speed_stats_geom_raw.copy()
#%% map these
cols = ["change_std_c_mm_allStd", "change_std_f_mm_allStd"]
titles = ["Cloaked", "Filled"]

n_bins = 5
palette = plt.get_cmap("tab10")  # same colors for both maps
nan_color  = "#cccccc"   # light grey for NaN

min_linewidth = 0.3
max_linewidth = 2.0

# --------------------------------------------------
# COMPUTE BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[all_values.notna()]

if valid.nunique() > n_bins:
    jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
    bins = jenks.bins
else:
    bins = np.linspace(valid.min(), valid.max(), n_bins + 1)[1:]  # upper edges only

# Colors for bins
colors = [palette(i % 10) for i in range(n_bins)]
linewidths = np.linspace(min_linewidth, max_linewidth, n_bins)

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

# Store counts per bin
bin_counts = {col: np.zeros(n_bins, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)
    
    # Default color and line width for NaN
    color_series = pd.Series(nan_color, index=gdf.index)
    linewidth_series = pd.Series(min_linewidth, index=gdf.index)

    mask_valid = values.notna()
    bin_ids = np.digitize(values[mask_valid], bins, right=False) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)
    
    # Assign colors and line widths
    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]
    linewidth_series.loc[mask_valid] = [linewidths[i] for i in bin_ids]
    
    # Count observations per bin
    for i in range(n_bins):
        bin_counts[col][i] = (bin_ids == i).sum()

    # Plot
    gdf.plot(color=color_series, edgecolor=color_series, linewidth=linewidth_series, ax=ax)
    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins):
        lo = int(round(bins[i-1])) if i > 0 else int(round(gdf[col].min()))
        hi = int(round(bins[i]))
        print(f"  Bin {i+1} ({lo} – {hi}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
lower_edges = np.concatenate(([gdf[cols].min().min()], bins[:-1]))

for i in range(n_bins):
    lo = int(round(lower_edges[i]))
    hi = int(round(bins[i]))
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo} – {hi}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()

#%% using quantiles
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

cols = ["change_std_c_mm_allStd", "change_std_f_mm_allStd"]
titles = ["Cloaked", "Filled"]

n_bins = 5
palette = plt.get_cmap("tab10")
nan_color = "#cccccc"

# --------------------------------------------------
# COMPUTE QUANTILE BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[all_values.notna()]

if valid.nunique() > n_bins:
    bins = pd.qcut(valid, q=n_bins, retbins=True, duplicates='drop')[1]
else:
    bins = np.linspace(valid.min(), valid.max(), n_bins + 1)

# Actual number of bins (may be < n_bins if duplicates dropped)
n_bins_actual = len(bins) - 1

# Colors
colors = [palette(i % 10) for i in range(n_bins_actual)]

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

bin_counts = {col: np.zeros(n_bins_actual, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)
    
    color_series = pd.Series(nan_color, index=gdf.index)
    mask_valid = values.notna()
    
    # Digitize into actual bins
    bin_ids = np.digitize(values[mask_valid], bins[1:], right=True)
    bin_ids = np.clip(bin_ids, 0, n_bins_actual - 1)
    
    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]

    for i in range(n_bins_actual):
        bin_counts[col][i] = (bin_ids == i).sum()

    gdf.plot(color=color_series, edgecolor="black", ax=ax)
    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins_actual):
        lo = bins[i]
        hi = bins[i + 1]
        print(f"  Bin {i+1} ({lo:.2f} – {hi:.2f}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
for i in range(n_bins_actual):
    lo = bins[i]
    hi = bins[i + 1]
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo:.2f} – {hi:.2f}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins_actual + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()

#%% equal intervals
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

cols = ["change_std_c_mm_allStd", "change_std_f_mm_allStd"]
titles = ["Cloaked", "Filled"]

n_bins = 5
palette = plt.get_cmap("tab10")
nan_color = "#cccccc"

# --------------------------------------------------
# COMPUTE EVEN BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[all_values.notna()]

# Equal-width bins
bins = np.linspace(valid.min(), valid.max(), n_bins + 1)
n_bins_actual = len(bins) - 1  # may differ if duplicates dropped

# Colors
colors = [palette(i % 10) for i in range(n_bins_actual)]

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

bin_counts = {col: np.zeros(n_bins_actual, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)
    
    color_series = pd.Series(nan_color, index=gdf.index)
    mask_valid = values.notna()
    
    # Digitize into actual bins (equal-width)
    bin_ids = np.digitize(values[mask_valid], bins[1:], right=True)
    bin_ids = np.clip(bin_ids, 0, n_bins_actual - 1)
    
    color_series.loc[mask_valid] = [colors[i] for i in bin_ids]

    for i in range(n_bins_actual):
        bin_counts[col][i] = (bin_ids == i).sum()

    gdf.plot(color=color_series, edgecolor="black", ax=ax)
    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins_actual):
        lo = bins[i]
        hi = bins[i + 1]
        print(f"  Bin {i+1} ({lo:.2f} – {hi:.2f}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
for i in range(n_bins_actual):
    lo = bins[i]
    hi = bins[i + 1]
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo:.2f} – {hi:.2f}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins_actual + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()

#%% std 
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

cols = ["change_std_c_mm_allStd", "change_std_f_mm_allStd"]
titles = ["Cloaked", "Filled"]

n_bins = 5  # Number of bins (mean ± 2σ gives 5 bins)
palette = plt.get_cmap("tab10")  # Colors for bins
nan_color = "#cccccc"  # Color for NaN

# --------------------------------------------------
# COMPUTE STANDARD DEVIATION BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values.dropna()

mean = valid.mean()
std = valid.std()

# Bins: mean ± 2σ for 5 bins
bins = [mean - 2*std, mean - std, mean, mean + std, mean + 2*std]

# Colors for bins
colors = [palette(i % 10) for i in range(n_bins)]

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

# Store counts per bin
bin_counts = {col: np.zeros(n_bins, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)

    # Plot NaNs first
    gdf[values.isna()].plot(ax=ax, color=nan_color, edgecolor="black")

    # Plot each bin
    for i in range(n_bins):
        lo = bins[i]
        hi = bins[i + 1] if i + 1 < len(bins) else values.max() + 1
        mask = (values > lo) & (values <= hi)
        if mask.any():
            gdf.loc[mask].plot(ax=ax, color=colors[i], edgecolor="black")
        bin_counts[col][i] = mask.sum()

    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins):
        lo = bins[i]
        hi = bins[i + 1] if i + 1 < len(bins) else values.max()
        print(f"  Bin {i+1} ({lo:.2f} – {hi:.2f}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
for i in range(n_bins):
    lo = bins[i]
    hi = bins[i + 1] if i + 1 < len(bins) else values.max()
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo:.2f} – {hi:.2f}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (based on std)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()


#%% std
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

cols = ["diff_c_mm", "diff_f_mm"]
titles = ["Cloaked", "Filled"]

n_bins = 5  # Number of bins (mean ± 2σ gives 5 bins)
palette = plt.get_cmap("tab10")  # Colors for bins
nan_color = "#cccccc"  # Color for NaN

# --------------------------------------------------
# COMPUTE STANDARD DEVIATION BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values.dropna()

mean = valid.mean()
std = valid.std()

# Bins: mean ± 2σ for 5 bins
bins = [mean - 2*std, mean - std, mean, mean + std, mean + 2*std]

# Colors for bins
colors = [palette(i % 10) for i in range(n_bins)]

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

# Store counts per bin
bin_counts = {col: np.zeros(n_bins, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)

    # Plot NaNs first
    gdf[values.isna()].plot(ax=ax, color=nan_color, edgecolor="black")

    # Plot each bin
    for i in range(n_bins):
        lo = bins[i]
        hi = bins[i + 1] if i + 1 < len(bins) else values.max() + 1
        mask = (values > lo) & (values <= hi)
        if mask.any():
            gdf.loc[mask].plot(ax=ax, color=colors[i], edgecolor="black")
        bin_counts[col][i] = mask.sum()

    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins):
        lo = bins[i]
        hi = bins[i + 1] if i + 1 < len(bins) else values.max()
        print(f"  Bin {i+1} ({lo:.2f} – {hi:.2f}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
for i in range(n_bins):
    lo = bins[i]
    hi = bins[i + 1] if i + 1 < len(bins) else values.max()
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo:.2f} – {hi:.2f}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (km/h)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()



#%% based on median
n_bins = 5  # Number of bins (mean ± 2σ gives 5 bins)
palette = plt.get_cmap("tab10")  # Colors for bins
nan_color = "#cccccc"  # Color for NaN

# --------------------------------------------------
# COMPUTE STANDARD DEVIATION BINS (shared across both columns)
# --------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values.dropna()

median = valid.median()
std = valid.std()

# Bins: median ± 2σ for 5 bins
bins = [median - 2*std, median - std, median, median + std, median + 2*std]

# Colors for bins
colors = [palette(i % 10) for i in range(n_bins)]

# --------------------------------------------------
# FIGURE
# --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(18, 6), gridspec_kw={"wspace": 0.02}, facecolor='white')

# Store counts per bin
bin_counts = {col: np.zeros(n_bins, dtype=int) for col in cols}

for ax, col, title in zip(axes, cols, titles):
    ax.set_facecolor('white')
    values = gdf[col].astype(float)

    # Plot NaNs first
    gdf[values.isna()].plot(ax=ax, color=nan_color, edgecolor="black")

    # Plot each bin
    for i in range(n_bins):
        lo = bins[i]
        hi = bins[i + 1] if i + 1 < len(bins) else values.max() + 1
        mask = (values > lo) & (values <= hi)
        if mask.any():
            gdf.loc[mask].plot(ax=ax, color=colors[i], edgecolor="black")
        bin_counts[col][i] = mask.sum()

    ax.set_title(title, color='black')
    ax.set_axis_off()

# --------------------------------------------------
# PRINT COUNTS
# --------------------------------------------------
for col in cols:
    print(f"\nObservations per bin for '{col}':")
    for i in range(n_bins):
        lo = bins[i]
        hi = bins[i + 1] if i + 1 < len(bins) else values.max()
        print(f"  Bin {i+1} ({lo:.2f} – {hi:.2f}): {bin_counts[col][i]}")

# --------------------------------------------------
# LEGEND
# --------------------------------------------------
handles = [Patch(facecolor=nan_color, edgecolor="black", label="No data")]
for i in range(n_bins):
    lo = bins[i]
    hi = bins[i + 1] if i + 1 < len(bins) else values.max()
    handles.append(Patch(facecolor=colors[i], edgecolor="black", label=f"{lo:.2f} – {hi:.2f}"))

fig.legend(handles=handles, loc="lower center", ncol=n_bins + 1,
           title="Change in speed (km/h)", frameon=False, bbox_to_anchor=(0.5, -0.02), labelcolor='black')

plt.tight_layout()
plt.show()
