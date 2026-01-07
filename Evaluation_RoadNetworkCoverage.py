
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


#%% add counts to road geometry
osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
osm_roads_akl.to_crs(2193, inplace=True) 
osm_roads_akl.head()
#%%
osm_roads_akl['osm_id'] = osm_roads_akl['osm_id'].astype(int)
n_edge_mapmatched_osm_geom = osm_roads_akl.merge(n_edge_mapmatched_osm, on='osm_id', how='left') # left because we want all roads in Auckland
n_edge_cloaked_osm_geom = n_edge_mapmatched_osm_geom.merge(n_edge_cloaked_osm, on='osm_id', how='left')
n_edge_filled_osm_geom = n_edge_cloaked_osm_geom.merge(n_edge_filled_osm, on='osm_id', how='left')

n_edge_filled_osm_geom.head()

#%%
#%%
print(n_edge_filled_osm_geom["n_mapmatched"].min())
print(n_edge_filled_osm_geom["n_cloaked"].min())
print(n_edge_filled_osm_geom["n_filled"].min()) # all 1

print(n_edge_filled_osm_geom["n_mapmatched"].isna().any()) # otherwise na
print(n_edge_filled_osm_geom["n_cloaked"].isna().any())
print(n_edge_filled_osm_geom["n_filled"].isna().any())


# fill na with 0
n_edge_filled_osm_geom['n_mapmatched'] = n_edge_filled_osm_geom['n_mapmatched'].fillna(0)
n_edge_filled_osm_geom['n_cloaked'] = n_edge_filled_osm_geom['n_cloaked'].fillna(0)
n_edge_filled_osm_geom['n_filled'] = n_edge_filled_osm_geom['n_filled'].fillna(0)


#%% calculate change in number of trajectory points per segment
# get % change relative to n_mapmatched
n_edge_filled_osm_geom["pct_change_cloaked"] = ((n_edge_filled_osm_geom["n_cloaked"] - n_edge_filled_osm_geom["n_mapmatched"]) / n_edge_filled_osm_geom["n_mapmatched"] * 100).round(1)
n_edge_filled_osm_geom["pct_change_filled"]  = ((n_edge_filled_osm_geom["n_filled"]  - n_edge_filled_osm_geom["n_mapmatched"]) / n_edge_filled_osm_geom["n_mapmatched"] * 100).round(1)
n_edge_filled_osm_geom.head()
#%%
n_edge_filled_osm_geom.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/countsOnEdges.parquet')




#%% CLIP DATA TO CENTRAL AUCKLAND FOR MAPS
#akl_central = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Auckland_inner_city_boundary\Auckland_inner_city_boundary.shp')
#print(akl_central.crs)
#print(n_edge_filled_osm_geom.crs)

# actually, clip data in QGIS
import geopandas as gpd
n_edge_filled_osm_geom = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\countsOnEdges_centralAkl.gpkg')
print(n_edge_filled_osm_geom.crs)
# fill na with 0
n_edge_filled_osm_geom['n_mapmatched'] = n_edge_filled_osm_geom['n_mapmatched'].fillna(0)
n_edge_filled_osm_geom['n_cloaked'] = n_edge_filled_osm_geom['n_cloaked'].fillna(0)
n_edge_filled_osm_geom['n_filled'] = n_edge_filled_osm_geom['n_filled'].fillna(0)


#%% map 1: counts per road segment for each trajectory release version
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.colors as mcolors

cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = ["Map-matched", "Cloaked", "Filled"]

fig, axes = plt.subplots(1, 3, figsize=(15, 6), constrained_layout=True)

for ax, col, title in zip(axes, cols, titles):
    data = n_edge_filled_osm_geom.copy()
    
    zeros = data[col] == 0
    nonzeros = data[col] > 0

    # plot non-zero values with log scale
    if nonzeros.any():
        norm = mpl.colors.LogNorm(vmin=data.loc[nonzeros, col].min(),
                                  vmax=data.loc[nonzeros, col].max())
        data.loc[nonzeros].plot(column=col, ax=ax, cmap="Reds", norm=norm, linewidth=0.6)

    # plot zeros in grey on top
    if zeros.any():
        data.loc[zeros].plot(color="lightgrey", ax=ax, linewidth=0.6)

    ax.set_title(title)
    ax.axis("off")

# colorbar for non-zero values only
sm = mpl.cm.ScalarMappable(norm=norm, cmap="Reds")
sm.set_array([])
cbar = fig.colorbar(sm, ax=axes, orientation="vertical", fraction=0.03, pad=0.02)
cbar.set_label("Road segments: trajectory count (log)")

# optional: add a legend for zeros
import matplotlib.patches as mpatches
zero_patch = mpatches.Patch(color='lightgrey', label='0 trajectories')
axes[0].legend(handles=[zero_patch], loc='lower left')

#%% look at numbers instead
# hat is min, median etc number of points
import numpy as np
import pandas as pd

df = n_edge_filled_osm_geom[["n_mapmatched", "n_cloaked", "n_filled"]].copy()

# replace zeros with np.nan (numeric NaN) so describe ignores them
df_nozero = df.replace(0, np.nan)

# numeric describe excluding zeros
summary_nozero = df_nozero.describe()

# add explicit median (same as 50% but clearer)
summary_nozero.loc["median_nozero"] = df_nozero.median()

# add count of zeros
zeros_count = (df == 0).sum()
summary_nozero.loc["n_zeros"] = zeros_count

summary_nozero



#%% map 2: % change in counts per road segment for each trajectory release version 
print(n_edge_filled_osm_geom.pct_change_cloaked.min())
print(n_edge_filled_osm_geom.pct_change_filled.min())

print(n_edge_filled_osm_geom.pct_change_cloaked.max())
print(n_edge_filled_osm_geom.pct_change_filled.max())

#%%
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib as mpl

# ----------------------------
# Settings
# ----------------------------
cols = ["pct_change_cloaked", "pct_change_filled"]
titles = ["Cloaked (% change)", "Filled (% change)"]
k = 5  # number of quantile classes on EACH SIDE of 0

# ----------------------------
# Prepare data (shared bins)
# ----------------------------
vals = pd.concat([
    n_edge_filled_osm_geom["pct_change_cloaked"],
    n_edge_filled_osm_geom["pct_change_filled"]
]).dropna()

# optional but recommended: cap extreme outliers
vals = vals.clip(-100, 100)

# split into negative and positive
neg = vals[vals < 0]
pos = vals[vals > 0]

# quantiles on each side
q_neg = np.quantile(neg, np.linspace(0, 1, k + 1)) if len(neg) else np.array([0])
q_pos = np.quantile(pos, np.linspace(0, 1, k + 1)) if len(pos) else np.array([0])

# build boundaries with 0 as an explicit break
boundaries = np.unique(np.concatenate([q_neg, [0], q_pos]))

if len(boundaries) < 3:
    raise ValueError("Not enough variation to build quantile bins")

# ----------------------------
# Colormap & normalization
# ----------------------------
cmap = plt.cm.RdBu_r  # diverging
norm = mpl.colors.BoundaryNorm(boundaries, cmap.N)

# ----------------------------
# Plot
# ----------------------------
fig, axes = plt.subplots(
    1, 2,
    figsize=(15, 6),
    constrained_layout=True
)

for ax, col, title in zip(axes, cols, titles):
    n_edge_filled_osm_geom.plot(
        column=col,
        ax=ax,
        cmap=cmap,
        norm=norm,
        linewidth=0.6
    )
    ax.set_title(title)
    ax.axis("off")

# ----------------------------
# Shared colorbar
# ----------------------------
sm = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
sm.set_array([])

cbar = fig.colorbar(
    sm,
    ax=axes,
    fraction=0.03,
    pad=0.02
)

cbar.set_label("% change vs map-matched")

plt.show()








#%% out of all the road segments in auckland, how many have a trajectory point on it?
import pandas as pd

# percentage of road segments with points on them
cols = ["n_mapmatched", "n_cloaked", "n_filled"]

# Non-zero counts
non_zero_counts = (n_edge_filled_osm_geom[cols] != 0).sum()

# Total rows
total_rows = len(n_edge_filled_osm_geom)

# Percentage of non-zero
non_zero_percent = non_zero_counts / total_rows * 100

# Combine into a DataFrame
summary = pd.DataFrame({
    "count": non_zero_counts,
    "edge with trajectory data": non_zero_percent
})

print(summary)


#%% look at length of roads covered instead?
# calculate length for each segment and sum it up
n_edge_filled_osm_geom['length_m'] = n_edge_filled_osm_geom.geometry.length

#%% then calculate length of road segments with data
cols = ["n_mapmatched", "n_cloaked", "n_filled"]

# Initialize dictionary to store sums
length_sums = {}

for col in cols:
    # Sum 'length_m' only for rows where the column is not 0
    length_sums[col] = n_edge_filled_osm_geom.loc[n_edge_filled_osm_geom[col] != 0, "length_m"].sum()

# Convert to Series for nicer display
length_sums = pd.Series(length_sums)
print(length_sums)

length_sums_km = length_sums / 1000
print(length_sums_km)

#%% get %
# Total length of all records
total_length_km = n_edge_filled_osm_geom["length_m"].sum() / 1000  # convert to km

# Percentage of total length for each column
length_percent = (length_sums_km / total_length_km) * 100

# Round nicely
length_percent = length_percent.round(2)
print(length_percent)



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


speed_stats = mm_speed_stats.merge(c_speed_stats, on='osmid_final', how='left')
speed_stats = speed_stats.merge(f_speed_stats, on='osmid_final', how='left')
speed_stats.head()

#%% calculate changes in median speed compared to mapmatched
speed_stats["pct_change_median_cloaked"] = ((speed_stats["c_median_speed_kmh"] - speed_stats["mm_median_speed_kmh"]) / speed_stats["mm_median_speed_kmh"] * 100).round(1)
speed_stats["pct_change_median_filled"]  = ((speed_stats["f_median_speed_kmh"]  - speed_stats["mm_median_speed_kmh"]) / speed_stats["mm_median_speed_kmh"] * 100).round(1)
speed_stats.head()

#%% must add geometry
osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')

#%%
speed_stats = speed_stats.rename(columns={"osmid_final": "osm_id"})
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype(int)

speed_stats_geom = osm_roads_akl.merge(speed_stats, on='osm_id', how='left')
# streets with no speeds are na
speed_stats_geom.head()
#%%
speed_stats_geom.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/speed_stats_edges.parquet')


#%% clip to auckland central in qgis
import geopandas as gpd
speed_stats_aklCentral = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\final\speed_stats_edges_aklCentral.gpkg')
speed_stats_aklCentral = speed_stats_aklCentral.to_crs(2193)

#%% map median speed and change in median speed
#%% not quantile
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

cols = ["mm_median_speed_kmh", "c_median_speed_kmh", "f_median_speed_kmh"]
titles = ["Map-matched", "Cloaked", "Filled"]

# NZ-inspired speed bins
speed_bins = [0, 5, 20, 40, 60, 80, 150]  
cmap = plt.cm.Reds
norm = mcolors.BoundaryNorm(speed_bins, cmap.N)

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(18, 6))

for ax, col, title in zip(axes, cols, titles):
  
    # Map speed to color; NA -> light grey
    def speed_to_color(x):
        if pd.isna(x):
            return "lightgrey"
        else:
            return cmap(norm(x))
    
    gdf = speed_stats_aklCentral.copy()  # copy per loop
    gdf["color"] = gdf[col].apply(speed_to_color)
    gdf["edgecolor"] = gdf.apply(lambda row: "grey" if pd.isna(row[col]) else row["color"], axis=1)
    
    gdf.plot(
        color=gdf["color"],
        edgecolor=gdf["edgecolor"],
        linewidth=1,
        ax=ax,
        rasterized=True
    )
    
    ax.set_title(title)
    ax.axis("off")

# --- Create vertical colorbar outside the maps ---
cbar_ax = fig.add_axes([0.94, 0.15, 0.02, 0.7])  # [left, bottom, width, height]
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])
cbar = fig.colorbar(sm, cax=cbar_ax, orientation="vertical")
cbar.set_ticks(speed_bins)
cbar.set_ticklabels([f"{b} km/h" for b in speed_bins])
cbar.set_label("Speed (km/h)")

# Adjust layout so maps do not get squished
plt.tight_layout(rect=[0, 0, 0.92, 1])  # leave space on the right for colorbar
plt.show()


#%% std in quantiles
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

cols = ["mm_std_speed_kmh", "c_std_speed_kmh", "f_std_speed_kmh"]
titles = ["Map-matched", "Cloaked", "Filled"]
n_bins = 7  # number of quantiles

# Compute quantile bins across all columns
all_values = pd.concat([speed_stats_aklCentral[col] for col in cols])
bins = np.quantile(all_values.dropna(), np.linspace(0, 1, n_bins + 1))

# Discrete colormap
cmap = plt.cm.Reds
discrete_cmap = mcolors.ListedColormap(cmap(np.linspace(0, 1, n_bins)))
norm = mcolors.BoundaryNorm(bins, discrete_cmap.N)

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(18, 6))

for ax, col, title in zip(axes, cols, titles):
    
    # Map std speed to discrete color
    def std_to_color(x):
        if pd.isna(x):
            return "lightgrey"
        else:
            return discrete_cmap(norm(x))
    
    speed_stats_aklCentral["color"] = speed_stats_aklCentral[col].apply(std_to_color)
    speed_stats_aklCentral["edgecolor"] = speed_stats_aklCentral.apply(lambda row: "grey" if pd.isna(row[col]) else row["color"], axis=1)
    
    speed_stats_aklCentral.plot(
        color=speed_stats_aklCentral["color"],
        edgecolor=speed_stats_aklCentral["edgecolor"],
        linewidth=1,
        ax=ax,
        rasterized=True
    )
    
    ax.set_title(title)
    ax.axis("off")

# Create vertical colorbar **outside** the subplots
cbar_ax = fig.add_axes([0.93, 0.15, 0.02, 0.7])  # [left, bottom, width, height] in figure coords
sm = plt.cm.ScalarMappable(cmap=discrete_cmap, norm=norm)
sm.set_array([])
cbar = fig.colorbar(sm, cax=cbar_ax, orientation="vertical")

# Show bin ranges on colorbar
bin_labels = [f"{bins[i]:.1f}-{bins[i+1]:.1f}" for i in range(len(bins)-1)]
cbar.set_ticks((bins[:-1] + bins[1:]) / 2)  # center ticks
cbar.set_ticklabels(bin_labels)
cbar.set_label("Std of speed (km/h)")

plt.tight_layout(rect=[0, 0, 0.92, 1])  # leave space for colorbar on the right
plt.show()





#%% max speeds
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

cols = ["mm_max_speed_kmh", "c_max_speed_kmh", "f_max_speed_kmh"]
titles = ["Map-matched", "Cloaked", "Filled"]

# NZ-inspired speed bins
speed_bins = [0, 5, 20, 40, 60, 80, 150]  
cmap = plt.cm.Reds
norm = mcolors.BoundaryNorm(speed_bins, cmap.N)

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(18, 6))

for ax, col, title in zip(axes, cols, titles):
  
    # Map speed to color; NA -> light grey
    def speed_to_color(x):
        if pd.isna(x):
            return "lightgrey"
        else:
            return cmap(norm(x))
    
    gdf = speed_stats_aklCentral.copy()  # copy per loop
    gdf["color"] = gdf[col].apply(speed_to_color)
    gdf["edgecolor"] = gdf.apply(lambda row: "grey" if pd.isna(row[col]) else row["color"], axis=1)
    
    gdf.plot(
        color=gdf["color"],
        edgecolor=gdf["edgecolor"],
        linewidth=1,
        ax=ax,
        rasterized=True
    )
    
    ax.set_title(title)
    ax.axis("off")

# --- Create vertical colorbar outside the maps ---
cbar_ax = fig.add_axes([0.94, 0.15, 0.02, 0.7])  # [left, bottom, width, height]
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])
cbar = fig.colorbar(sm, cax=cbar_ax, orientation="vertical")
cbar.set_ticks(speed_bins)
cbar.set_ticklabels([f"{b} km/h" for b in speed_bins])
cbar.set_label("Speed (km/h)")

# Adjust layout so maps do not get squished
plt.tight_layout(rect=[0, 0, 0.92, 1])  # leave space on the right for colorbar
plt.show()




#%% changes in median speed
pd.set_option("display.max_columns", None)

speed_stats_aklCentral[
    speed_stats_aklCentral["pct_change_median_cloaked"].isna() |
    speed_stats_aklCentral["pct_change_median_filled"].isna()
]

#%%
print(speed_stats_aklCentral["pct_change_median_cloaked"].max())
print(speed_stats_aklCentral["pct_change_median_filled"].max())
# inf, cannot plot inf

print(speed_stats_aklCentral["pct_change_median_cloaked"].min())
print(speed_stats_aklCentral["pct_change_median_filled"].min())

#%%
speed_stats_aklCentral[['mm_median_speed_kmh', 'c_median_speed_kmh', 'f_median_speed_kmh']].head()
#%%
speed_stats_aklCentral[speed_stats_aklCentral["mm_median_speed_kmh"]== 0][['mm_median_speed_kmh', 'c_median_speed_kmh', 'f_median_speed_kmh']].head()
#%%
import numpy as np

speed_stats_aklCentral.loc[
    np.isinf(speed_stats_aklCentral["pct_change_median_cloaked"])
][['mm_median_speed_kmh', 'c_median_speed_kmh', 'f_median_speed_kmh']].head()

#%% look at a max increase
speed_stats_aklCentral.loc[speed_stats_aklCentral["pct_change_median_cloaked"] == max_cloaked][['mm_median_speed_kmh', 'c_median_speed_kmh', 'f_median_speed_kmh']].head()

#%%
import numpy as np

max_cloaked = np.nanmax(speed_stats_aklCentral["pct_change_median_cloaked"].replace([np.inf, -np.inf], np.nan))
max_filled = np.nanmax(speed_stats_aklCentral["pct_change_median_filled"].replace([np.inf, -np.inf], np.nan))

print(max_cloaked)
print(max_filled)


#%%
speed_stats_aklCentral[
    speed_stats_aklCentral[["pct_change_median_cloaked", "pct_change_median_filled"]]
    .isin([np.inf, -np.inf])
    .any(axis=1)
]

#%%
# replace zeros in the relevant columns with a tiny number
speed_stats_aklCentral[["mm_median_speed_kmh_not0"]] = speed_stats_aklCentral[["mm_median_speed_kmh"]].replace(0, 1e-9)

# now recompute pct_change or your calculations that led to Inf
speed_stats_aklCentral["pct_change_median_cloaked"] = ((speed_stats_aklCentral["c_median_speed_kmh"] - speed_stats_aklCentral["mm_median_speed_kmh"]) / speed_stats_aklCentral["mm_median_speed_kmh"] * 100).round(1)
speed_stats_aklCentral["pct_change_median_filled"]  = ((speed_stats_aklCentral["f_median_speed_kmh"]  - speed_stats_aklCentral["mm_median_speed_kmh"]) / speed_stats_aklCentral["mm_median_speed_kmh"] * 100).round(1)

print(speed_stats_aklCentral["pct_change_median_cloaked"].max())
print(speed_stats_aklCentral["pct_change_median_filled"].max())
# inf, cannot plot inf
speed_stats_aklCentral.head()





#%% what about change in maximum speed?
speed_stats_aklCentral["pct_change_max_cloaked"] = ((speed_stats_aklCentral["c_max_speed_kmh"] - speed_stats_aklCentral["mm_max_speed_kmh"]) / speed_stats_aklCentral["mm_max_speed_kmh"] * 100).round(1)
speed_stats_aklCentral["pct_change_max_filled"]  = ((speed_stats_aklCentral["f_max_speed_kmh"]  - speed_stats_aklCentral["mm_max_speed_kmh"]) / speed_stats_aklCentral["mm_max_speed_kmh"] * 100).round(1)

print(speed_stats_aklCentral["pct_change_max_cloaked"].max())
print(speed_stats_aklCentral["pct_change_max_cloaked"].max()) # also inf

#%% what about std
speed_stats_aklCentral["pct_change_std_cloaked"] = ((speed_stats_aklCentral["c_std_speed_kmh"] - speed_stats_aklCentral["mm_std_speed_kmh"]) / speed_stats_aklCentral["mm_std_speed_kmh"] * 100).round(1)
speed_stats_aklCentral["pct_change_std_filled"]  = ((speed_stats_aklCentral["f_std_speed_kmh"]  - speed_stats_aklCentral["mm_std_speed_kmh"]) / speed_stats_aklCentral["mm_std_speed_kmh"] * 100).round(1)

print(speed_stats_aklCentral["pct_change_std_cloaked"].max())
print(speed_stats_aklCentral["pct_change_std_filled"].max()) # also inf
