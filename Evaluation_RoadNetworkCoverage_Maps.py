#%% load data
import geopandas as gpd
import pandas as pd

mapmatched_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/mapmatchedTraj_roadSegments_finalOSMID.parquet')
cloaked_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')
filled_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')
filled_gdf['hour'] = pd.to_datetime(filled_gdf['unix_timestamp'], unit='s', utc=True).dt.tz_convert('Pacific/Auckland').dt.hour
filled_gdf['speed_kmh'] = filled_gdf['filled_speed_kmh'].copy()

# all crs in 2193
mapmatched_gdf = mapmatched_gdf.to_crs(2193)
cloaked_gdf = cloaked_gdf.to_crs(2193)
filled_gdf = filled_gdf.to_crs(2193)

#%% run some statistics on overall speed, not by segment


# look at 15th, 50th and 85th percentile and STD

#%% look at 10mph pace
import numpy as np

def speed_pace(speeds, pace_width=15, step=0.5, min_speed=None):
    """
    Calculate the speed pace (e.g. 15 km/h pace) for a 1D array of speeds.

    Parameters
    ----------
    speeds : array-like
        One speed per vehicle (or per trip–segment), in km/h.
    pace_width : float, default 15
        Width of the pace window in km/h.
    step : float, default 0.5
        Step size for sliding the window (km/h).
    min_speed : float or None, default None
        Optional lower cutoff to exclude very low speeds (e.g. stops).

    Returns
    -------
    pace_lo : float
        Lower bound of the pace (km/h).
    pace_hi : float
        Upper bound of the pace (km/h).
    pct_in_pace : float
        Percentage of observations within the pace.
    """

    speeds = np.asarray(speeds, dtype=float)
    speeds = speeds[~np.isnan(speeds)]

    if min_speed is not None:
        speeds = speeds[speeds >= min_speed]

    if len(speeds) == 0:
        return np.nan, np.nan, np.nan

    best_lo, best_hi, best_count = np.nan, np.nan, 0

    lo_vals = np.arange(
        speeds.min(),
        speeds.max() - pace_width + step,
        step
    )

    for lo in lo_vals:
        hi = lo + pace_width
        count = ((speeds >= lo) & (speeds <= hi)).sum()
        if count > best_count:
            best_lo, best_hi, best_count = lo, hi, count

    pct_in_pace = best_count / len(speeds) * 100

    return round(best_lo,2), round(best_hi,2), round(pct_in_pace,2)

#%% 10mph pace for map-macthed
speed_pace(mapmatched_gdf.speed_kmh.to_numpy())# (np.float64(0.0), np.float64(15.0), np.float64(61.393757266508885))

# (mapmatched_gdf["speed_kmh"] <= 1).mean() 
# np.float64(0.4661465866004885)

#%% for map-macthed over 5kmh
speed_pace(mapmatched_gdf.speed_kmh.to_numpy(), min_speed=5)
# (np.float64(5.0000264566959505),  np.float64(20.00002645669595),  np.float64(21.534583358114507))

#%%

#%%
trip_segment_speed = (
    mapmatched_gdf
    .groupby(["tid_subid", "osmid_final"], as_index=False)
    .agg(
        rep_speed_kmh=("speed_kmh", "median"),
        n_points=("speed_kmh", "size")
    )
)

#%%
trip_segment_speed.head()
#%%
print(speed_pace(trip_segment_speed.rep_speed_kmh.to_numpy()))
print(speed_pace(trip_segment_speed.rep_speed_kmh.to_numpy(), min_speed=5))





#%%
round(((trip_segment_speed["rep_speed_kmh"] <= 1).mean())*100,2)
#round(((mapmatched_gdf["speed_kmh"] <= 1).mean())*100,2)


#%%
import numpy as np

#speeds = trip_segment_speed_mm["rep_speed_kmh"]
#speeds = mapmatched_gdf["speed_kmh"]

#speeds = cloaked_gdf["speed_kmh"]
#print((cloaked_gdf["speed_kmh"] <= 1).mean())

#speeds = filled_gdf["speed_kmh"]

speeds = trip_segment_speed["rep_speed_kmh"]
speeds = speeds[speeds>=5]

agg_stats = {
    "15th_percentile": round(np.percentile(speeds, 15),2),
    "median_speed_kmh": round(np.median(speeds),2),
    "85th_percentile": round(np.percentile(speeds, 85),2),
    "max_speed_kmh": round(speeds.max(),2),
    "mean_speed_kmh": round(speeds.mean(),2),
    "std_speed_kmh": round(speeds.std(),2),
    "n": len(speeds)
}

agg_stats

#%%
print(speed_pace(filled_gdf.speed_kmh.to_numpy()))
print(speed_pace(filled_gdf.speed_kmh.to_numpy(), min_speed=5))








##########################################################################
#%% look at one representative speed per trip and road segment instead (for 10mph pace)
import pandas as pd

def agg_with_prefix(df, prefix):
    return (
        df.groupby(["tid_subid", "osmid_final"], as_index=False)
          .agg(
              rep_speed_kmh=("speed_kmh", "median"),
              n_points=("speed_kmh", "size")
          )
          .rename(columns={
              "rep_speed_kmh": f"{prefix}_rep_speed_kmh",
              "n_points": f"{prefix}_n_points"
          })
    )

mapmatched_gdf_agg = agg_with_prefix(mapmatched_gdf, "mm")
cloaked_gdf_agg = agg_with_prefix(cloaked_gdf, "c")
filled_gdf_agg = agg_with_prefix(filled_gdf, "f")

from functools import reduce

# Merge all three on ["tid_subid", "osmid_final"]
dfs_to_merge = [mapmatched_gdf_agg, cloaked_gdf_agg, filled_gdf_agg]

speed_tid_onEdge = reduce(lambda left, right: pd.merge(left, right, on=["tid_subid", "osmid_final"], how="outer"), dfs_to_merge)
speed_tid_onEdge.head()

#%% are there nan speeds? - yes
print(speed_tid_onEdge.mm_rep_speed_kmh.isna().any())
print(speed_tid_onEdge.c_rep_speed_kmh.isna().any())
print(speed_tid_onEdge.f_rep_speed_kmh.isna().any())

#%% export these speeds
speed_tid_onEdge.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge.parquet')



#%% 
import pandas as pd
speed_tid_onEdge = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge.parquet')

#%% make a figure to represent speed averages
print(round(speed_tid_onEdge.mm_rep_speed_kmh.mean(),2))
print(round(speed_tid_onEdge.c_rep_speed_kmh.mean(),2))
print(round(speed_tid_onEdge.f_rep_speed_kmh.mean(),2))

#%% 
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# Calculate statistics
stats = pd.DataFrame({
    "Median": [
        speed_tid_onEdge["mm_rep_speed_kmh"].median(),
        speed_tid_onEdge["c_rep_speed_kmh"].median(),
        speed_tid_onEdge["f_rep_speed_kmh"].median()
    ],
    "85th Percentile": [
        np.nanpercentile(speed_tid_onEdge["mm_rep_speed_kmh"], 85),
        np.nanpercentile(speed_tid_onEdge["c_rep_speed_kmh"], 85),
        np.nanpercentile(speed_tid_onEdge["f_rep_speed_kmh"], 85)
    ],
    "Std Dev": [
        speed_tid_onEdge["mm_rep_speed_kmh"].std(),
        speed_tid_onEdge["c_rep_speed_kmh"].std(),
        speed_tid_onEdge["f_rep_speed_kmh"].std()
    ]
}, index=["Map-matched", "Cloaked", "Filled"])


# apply ggplot style
plt.style.use('ggplot')

# order bars
bar_order = ["Map-matched", "Cloaked", "Filled"]
colors = ['#6baed6', '#3182bd', '#08519c']


fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)

xlabels = ["Median speed (km/h)", "85th Percentile (km/h)", "Std Dev (km/h)"]

for i, col in enumerate(stats.columns):
    axes[i].barh(bar_order, stats.loc[bar_order, col], color=colors, edgecolor='black')  # black edges like ggplot
    #axes[i].set_title(col, fontsize=18, fontweight='bold')
    axes[i].set_xlabel(xlabels[i], fontsize=16)  
    axes[i].tick_params(axis='y', labelsize=16)
    axes[i].tick_params(axis='x', labelsize=12)
    axes[i].invert_yaxis()  # Map-matched at top
    
    # Value labels
    for j, value in enumerate(stats.loc[bar_order, col]):
        #axes[i].text(value + 0.1, j, f"{value:.2f}", va='center', fontsize=16)
        axes[i].text(value - 0.5, j, f"{value:.2f}", va='center', ha='right', color='white', fontsize=16, fontweight='bold')

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Median_tidSpeedOnEdge_stats.png", dpi=300, bbox_inches='tight')
plt.show()



#%% now look at scaterplots: 85th percentile of median tid speed on each edge
# i.e., one scatter point per osm edge id with the 85th percentile on that edge

#%% SPEED ON ROAD SEGMENT
import numpy as np
import pandas as pd

# List of columns to aggregate
speed_cols = ["mm_rep_speed_kmh", "c_rep_speed_kmh", "f_rep_speed_kmh"]

# Safe percentile function
def safe_percentile(x, q):
    x = x.dropna()
    return np.percentile(x, q) if len(x) > 0 else np.nan

# Build aggregation dictionary dynamically
agg_dict = {}
for col in speed_cols:
    agg_dict[col] = [
        ("median", "median"),
        ("p15", lambda x: safe_percentile(x, 15)),
        ("p85", lambda x: safe_percentile(x, 85)),
        ("mean", "mean"),
        ("std", "std"),
        ("n", "count")
    ]

# Perform groupby and aggregation
speed_stats = speed_tid_onEdge.groupby("osmid_final").agg(agg_dict)

# Flatten multi-level columns
speed_stats.columns = [f"{col}_{stat}" for col, stat in speed_stats.columns]

# Reset index for a clean dataframe
speed_stats = speed_stats.reset_index()
speed_stats.head()

#%% fill na std with 0
std_cols = [col for col in speed_stats.columns if col.endswith('_std')]
speed_stats[std_cols] = speed_stats[std_cols].fillna(0)

#%% but mot when n is 0
n_cols = [col for col in speed_stats.columns if col.endswith('_n')]
import numpy as np

for std_col in std_cols:
    prefix = std_col.replace('_std', '')
    n_col = f"{prefix}_n"
    
    if n_col in speed_stats.columns:
        speed_stats.loc[speed_stats[n_col] == 0, std_col] = np.nan



#%% export these aggregate statistics per osmid - based on median tid speed on osmid
speed_stats.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge_AggregatedToEdge.parquet')
#%%
import pandas as pd
speed_stats = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge_AggregatedToEdge.parquet')
speed_stats.head()

#%%
speed_stats.columns

#%% make scatterplot
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import pearsonr

def scatter_with_regression(ax, x, y, color='blue', xlabel='', ylabel='', title=''):
    # Drop NaNs for safety
    mask = np.isfinite(x) & np.isfinite(y)
    x_clean = x[mask]
    y_clean = y[mask]

    ax.scatter(x_clean, y_clean, alpha=0.6, color=color)

    if len(x_clean) > 1:
        # Linear regression
        m, b = np.polyfit(x_clean, y_clean, 1)
        ax.plot(x_clean, m*x_clean + b, color='black')

        # Pearson correlation
        r, _ = pearsonr(x_clean, y_clean)
        # Display equation and r on plot
        ax.text(0.05, 0.95,
                f'y = {m:.2f}x + {b:.2f}\nr = {r:.2f}',
                transform=ax.transAxes,
                fontsize=10,
                verticalalignment='top',
                bbox=dict(facecolor='white', alpha=0.5, edgecolor='none'))

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)

# Create figure with 2 subplots
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# MM vs C
scatter_with_regression(
    axes[0],
    speed_stats['mm_rep_speed_kmh_p85'].values, # independent on x
    speed_stats['c_rep_speed_kmh_p85'].values, # dependedn on y
    color='#3182bd', # same colour as in bar plot
    xlabel='Map-matched 85th percentile speed (km/h)',
    ylabel='Cloaked 85th percentile speed (km/h)',
)

# MM vs F
scatter_with_regression(
    axes[1],
    speed_stats['mm_rep_speed_kmh_p85'].values,
    speed_stats['f_rep_speed_kmh_p85'].values,
    color='#08519c',
    xlabel='Map-matched 85th percentile speed (km/h)',
    ylabel='Filled 85th percentile speed (km/h)',
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/85th_Median_tidSpeedOnEdge_stats_scatter.png", dpi=300, bbox_inches='tight')
plt.show()

#%% same for median speed
# Create figure with 2 subplots
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# MM vs C
scatter_with_regression(
    axes[0],
    speed_stats['mm_rep_speed_kmh_median'].values, # independent on x
    speed_stats['c_rep_speed_kmh_median'].values, # dependedn on y
    color='#3182bd', # same colour as in bar plot
    xlabel='Map-matched median speed (km/h)',
    ylabel='Cloaked median speed (km/h)',
)

# MM vs F
scatter_with_regression(
    axes[1],
    speed_stats['mm_rep_speed_kmh_median'].values,
    speed_stats['c_rep_speed_kmh_median'].values,
    color='#08519c',
    xlabel='Map-matched median speed (km/h)',
    ylabel='Filled median speed (km/h)',
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Median_Median_tidSpeedOnEdge_stats_scatter.png", dpi=300, bbox_inches='tight')
plt.show()







#%% want some stats on all road segments before clipping down 
# add maxspeed data
nz_roads = gpd.read_file(r'd:\paper2\Data\extraData\Geofabrik\new-zealand-latest-free.shp\gis_osm_roads_free_1.shp')

# only keep columns of interes: osm_id and maxspeed
nz_roads = nz_roads[["osm_id", "maxspeed"]].copy()
nz_roads["osmid_final"] = nz_roads.pop("osm_id").astype("int64")
print(nz_roads.dtypes)
nz_roads.head()

#%% add max speed to speed stats
speed_stats = speed_stats.merge(nz_roads, on="osmid_final", how='left')
speed_stats


#%% Classify speeding incidents
#%% speeding incidents = 3km/h over speed limit
import numpy as np

cols_to_check = {
    "mm_rep_speed_kmh_median": "mm_median",
    "mm_rep_speed_kmh_p85": "mm_p85",
    "c_rep_speed_kmh_median": "c_median",
    "c_rep_speed_kmh_p85": "c_p85",
    "f_rep_speed_kmh_median": "f_median",
    "f_rep_speed_kmh_p85": "f_p85",
}

for col, label in cols_to_check.items():
    new_col_name = f"{label}_over_maxspeed"
    speed_stats[new_col_name] = speed_stats[col] >= speed_stats["maxspeed"] + 3


speed_stats.head()

#%% look at road segments with speeding incidents
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

cols = [
    "mm_median_over_maxspeed",
    "mm_p85_over_maxspeed",
    "c_median_over_maxspeed",
    "c_p85_over_maxspeed",
    "f_median_over_maxspeed",
    "f_p85_over_maxspeed",
]

# Proportion of True
prop = speed_stats[cols].mean()

df = prop.reset_index()
df.columns = ["metric", "value"]

# Parse method + statistic
df["method"] = df["metric"].str.extract(r"^(mm|c|f)")
df["stat"] = df["metric"].str.extract(r"(median|p85)")

method_map = {
    "mm": "Map-matched",
    "c": "Cloaked",
    "f": "Filled"
}

df["method"] = df["method"].map(method_map)

#%%bar_order = ["Map-matched", "Cloaked", "Filled"]
colors = ['#6baed6', '#3182bd', '#08519c']

stats = ["median", "p85"]
x = np.arange(len(stats))
width = 0.25

plt.figure(figsize=(8, 5))

for i, method in enumerate(bar_order):
    vals = (
        df[df["method"] == method]
        .set_index("stat")
        .loc[stats, "value"]
    )
    bars = plt.bar(
        x + i * width,
        vals,
        width,
        label=method,
        color=colors[i]
    )
    
    # Add labels
    for bar in bars:
        height = bar.get_height()
        plt.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{height:.0%}",
            ha="center",
            va="bottom",
            fontsize=9
        )

plt.xticks(x + width, ["Median speed (km/h)", "85th percentile speed (km/h)"])
plt.ylabel("Proportion of road segments over speed limit")
plt.legend(title="Trajectory release")
plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Average_Median_tidSpeedOnEdge_SpeedingIncident.png", dpi=300, bbox_inches='tight')

plt.show()


#%% look at change in speeding incidents

# Define corresponding choices
choices = ["no change", "false positive", "false negative"]

# Define conditions
conditions_cloaked_median = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_median_over_maxspeed"] == True) & (speed_stats["c_median_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["c_median_over_maxspeed"] == True) & (speed_stats["mm_median_over_maxspeed"] == False),
    (speed_stats["c_median_over_maxspeed"] == False) & (speed_stats["mm_median_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_cloaked"] = np.select(conditions_cloaked_median, choices, default="other")


# Define conditions
conditions_filled_median = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_median_over_maxspeed"] == True) & (speed_stats["f_median_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["f_median_over_maxspeed"] == True) & (speed_stats["mm_median_over_maxspeed"] == False),
    (speed_stats["f_median_over_maxspeed"] == False) & (speed_stats["mm_median_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_filled"] = np.select(conditions_filled_median, choices, default="other")



# Define conditions
conditions_cloaked_85 = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_p85_over_maxspeed"] == True) & (speed_stats["c_median_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["c_p85_over_maxspeed"] == True) & (speed_stats["c_p85_over_maxspeed"] == False),
    (speed_stats["c_p85_over_maxspeed"] == False) & (speed_stats["c_p85_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_cloaked"] = np.select(conditions_cloaked_85, choices, default="other")


# Define conditions
conditions_filled_85 = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_p85_over_maxspeed"] == True) & (speed_stats["f_p85_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["f_p85_over_maxspeed"] == True) & (speed_stats["mm_p85_over_maxspeed"] == False),
    (speed_stats["f_p85_over_maxspeed"] == False) & (speed_stats["mm_p85_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_filled"] = np.select(conditions_filled_85, choices, default="other")

speed_stats.head()









#%% calcualte difference in speed on road segment
import numpy as np

# Define the sets of columns to process
column_groups = [
    ("mm_rep_speed_kmh_median", "c_rep_speed_kmh_median", "f_rep_speed_kmh_median"),
    ("mm_rep_speed_kmh_p15", "c_rep_speed_kmh_p15", "f_rep_speed_kmh_p15"),
    ("mm_rep_speed_kmh_p85", "c_rep_speed_kmh_p85", "f_rep_speed_kmh_p85"),
    ("mm_rep_speed_kmh_std", "c_rep_speed_kmh_std", "f_rep_speed_kmh_std")
]

for mm_col, c_col, f_col in column_groups:
    # Absolute difference (km/h)
    speed_stats[f"diff_{mm_col}_to_c_kmh"] = speed_stats[c_col] - speed_stats[mm_col]
    speed_stats[f"diff_{mm_col}_to_f_kmh"] = speed_stats[f_col] - speed_stats[mm_col]

    # Percentage difference
    speed_stats[f"diff_{mm_col}_to_c_pct"] = (speed_stats[c_col] - speed_stats[mm_col]) / speed_stats[mm_col] * 100
    speed_stats[f"diff_{mm_col}_to_f_pct"] = (speed_stats[f_col] - speed_stats[mm_col]) / speed_stats[mm_col] * 100

    # Mapping for visualization: handle mm=0 & inf
    speed_stats[f"diff_{mm_col}_to_c_pct_mapping"] = np.where(
        (speed_stats[mm_col] == 0) & (speed_stats[f"diff_{mm_col}_to_c_kmh"] == 0),
        0,  # special case: mm=0 and no change → 0%
        np.where(
            np.isinf(speed_stats[f"diff_{mm_col}_to_c_pct"]),
            999,  # inf → 999
            speed_stats[f"diff_{mm_col}_to_c_pct"]
        )
    )

    speed_stats[f"diff_{mm_col}_to_f_pct_mapping"] = np.where(
        (speed_stats[mm_col] == 0) & (speed_stats[f"diff_{mm_col}_to_f_kmh"] == 0),
        0,  # special case: mm=0 and no change → 0%
        np.where(
            np.isinf(speed_stats[f"diff_{mm_col}_to_f_pct"]),
            999,  # inf → 999
            speed_stats[f"diff_{mm_col}_to_f_pct"]
        )
    )


# check if cleaning worked - worked
#print(np.isinf(speed_stats["diff_mm_to_f_pct_mapping"]).any())
#speed_stats[(speed_stats["mm_rep_speed_kmh_median"] == 0) & (speed_stats["diff_mm_to_f_kmh"] == 0)]

# should be able to map these based on classifications in notes
# must add geometries first

speed_stats.head()

#%% EXPORT THIS DF
speed_stats.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/FINAL_speed_stats_basedOnTidMedianOnEdge.parquet')
#%%
import geopandas as gpd
import pandas as pd
speed_stats = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/FINAL_speed_stats_basedOnTidMedianOnEdge.parquet')

#%% look at speed data on different map scales:
# 
#%% only look at data within the Auckland isthimus - for maps
# add counts to road geometry
# (1)
# (2) osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
# (3) isthmus only for maps - clipped in Qgis
osm_roads_isthmus = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_isthmus["osm_id"] = osm_roads_isthmus["osm_id"].astype("int64")
osm_roads_isthmus.to_crs(2193, inplace=True) 

speed_stats.rename(columns={"osmid_final": "osm_id"}, inplace=True)
all_roads_isthmus_speeds = osm_roads_isthmus.merge(speed_stats, on='osm_id', how="left")
all_roads_isthmus_speeds.head() 


#%% Mapping speeds and speeding incidents
all_roads_isthmus_speeds.columns

#%% first map: CHANGE IN SPEED ON ROAD SEGMENTS in PER CENT

# map on the left: map-matched median speed 
# map in the middle: cloaked vs map-matched
# map on the right: filled vs map-matched

# (a) change in median speed
#mm_rep_speed_kmh_median
#diff_mm_rep_speed_kmh_median_to_c_pct_mapping
#diff_mm_rep_speed_kmh_median_to_f_pct_mapping

import pandas as pd
import numpy as np

import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec


# prep mm_rep_speed_kmh_median
speed_bins = [0, 5, 20, 30, 50, 70, 80, 110, float("inf")]
speed_labels = [
    "0 to 5",
    ">5 to 20",
    ">20 to 30",
    ">30 to 50",
    ">50 to 70",
    ">70 to 80",
    ">80 to 110",
    ">110"
]

all_roads_isthmus_speeds["speed_class"] = pd.cut(
    all_roads_isthmus_speeds["mm_rep_speed_kmh_median"],
    bins=speed_bins,
    labels=speed_labels,
    include_lowest=True
)

# colour ramp
n_classes = len(speed_labels)
viridis = mpl.cm.get_cmap("viridis", n_classes)

speed_colors = {
    label: viridis(i)
    for i, label in enumerate(speed_labels)
}



# plotting
fig = plt.figure(figsize=(18, 14))

gs = GridSpec(
    2, 4,               # 2 rows, 4 columns
    height_ratios=[2.2, 1.5],
    wspace=0.05,
    hspace=0.15
)

ax_top = fig.add_subplot(gs[0, :3]) # top map spans first 3 columns
ax_bl1 = fig.add_subplot(gs[1, :2]) # bottom left map spans first 2 columns
ax_bl2 = fig.add_subplot(gs[1, 2:]) # bottom right map spans last 2 columns 

# -------------------
# TOP MAP: speed map
# -------------------

# Base layer
all_roads_isthmus_speeds.plot(
    ax=ax_top,
    color="lightgrey",
    linewidth=0.3,
    alpha=1,
    zorder=1
)

# Speed layer
for label, color in speed_colors.items():
    subset = all_roads_isthmus_speeds[
        all_roads_isthmus_speeds["speed_class"] == label
    ]
    subset.plot(
        ax=ax_top,
        color=color,
        linewidth=1.4,
        zorder=2
    )

# Legend
base_patch = mpatches.Patch(
    color="lightgrey",
    label="no data"
)

speed_patches = [
    mpatches.Patch(color=speed_colors[label], label=label)
    for label in speed_colors.keys()
]

legend = ax_top.legend(
    handles=[base_patch] + speed_patches,
    title="Median speed (km/h)",
    loc="center right",
    bbox_to_anchor=(1.15, 0.5),
    fontsize=16,          # legend item text
    title_fontsize=18     # legend title
)

ax_top.set_title("Median map-matched speed", fontsize=16)
ax_top.set_axis_off()

# -------------------
# Annotate legend: arrows + annotations for selected bins
# -------------------

highlight_labels = [">20 to 30", ">30 to 50", ">50 to 70", ">110"]
callout_text = {
    ">20 to 30": "90% chance of survival at 30km/h",
    ">30 to 50": "20% chance of survival at 50km/h",
    ">50 to 70": "0% chance of survival at 60km/h",
    ">110": "over the legal speed limit"
}

# Force a draw so we can compute legend positions
fig.canvas.draw()

legend_texts = legend.get_texts()

for text in legend_texts:
    label = text.get_text()
    if label in highlight_labels:
        # Get bounding box of the text in display coordinates
        bbox = text.get_window_extent(renderer=fig.canvas.get_renderer())
        # Convert to figure coordinates
        bbox_fig = bbox.transformed(fig.transFigure.inverted())

        # Add arrow + annotation (no rectangle)
        ax_top.annotate(
            callout_text[label],
            xy=(bbox_fig.x1, bbox_fig.y0 + bbox_fig.height / 2),
            xytext=(bbox_fig.x1 + 0.04, bbox_fig.y0 + bbox_fig.height / 2),
            xycoords=fig.transFigure,
            textcoords=fig.transFigure,
            fontsize=16,
            ha="left",
            va="center",
            arrowprops=dict(arrowstyle="->", lw=1),
            zorder=100
        )


# -------------------
# BOTTOM MAPS: 
# -------------------

# Bottom left: baseline + new layer
all_roads_isthmus_speeds.plot(
    ax=ax_bl1,
    color="lightgrey",
    linewidth=0.3,
    alpha=1,
    zorder=1
)

# NEW LAYER: plot on top of baseline
import pandas as pd
import geopandas as gpd

# Column to classify:
col = "diff_mm_rep_speed_kmh_median_to_c_pct_mapping"
# Define bins
bins = [-np.inf, -10, -5, 0, 0.00001, 5.00001, 10, np.inf]
labels = ["-10 and greater", "-10 to <-5", "-5 to <0", "no change", ">0 to 5", ">5 to 10", ">10 and greater"]

# Assign colors to labels (your palette)
#colors = ["#8c510a", "#d8b365", "#f6e8c3", "#f5f5f5", "#c7eae5", "#5ab4ac", "#01665e"]
colors = ["#8c510a", "#d8b365", "#f6e8c3", "red", "#c7eae5", "#5ab4ac", "#01665e"]

# Create a new column for the classification
all_roads_isthmus_speeds["diff_mm_rep_speed_kmh_median_to_c_pct_mapping_class"] = pd.cut(all_roads_isthmus_speeds[col], bins=bins, labels=labels, include_lowest=True)
# pd.cut default is right+True --> right edge is included, left egde excldued

#plot new layer
for label, color in zip(labels, colors):
    subset = all_roads_isthmus_speeds[all_roads_isthmus_speeds["diff_mm_rep_speed_kmh_median_to_c_pct_mapping_class"] == label]
    subset.plot(
        ax=ax_bl1,
        color=color,
        linewidth=1.5,
        alpha=0.8,
        zorder=2
    )

ax_bl1.set_axis_off()
ax_bl1.set_title("After cloaking", fontsize=12)






# Bottom right: change after filling cloaking gaps
all_roads_isthmus_speeds.plot(
    ax=ax_bl2,
    color="lightgrey",
    linewidth=0.3,
    alpha=1
)

# Column to classify:
col = "diff_mm_rep_speed_kmh_median_to_f_pct_mapping"
# same bins and colors as before
# Create a new column for the classification
all_roads_isthmus_speeds["diff_mm_rep_speed_kmh_median_to_f_pct_mapping_class"] = pd.cut(all_roads_isthmus_speeds[col], bins=bins, labels=labels, include_lowest=True)

#plot new layer
for label, color in zip(labels, colors):
    subset = all_roads_isthmus_speeds[all_roads_isthmus_speeds["diff_mm_rep_speed_kmh_median_to_f_pct_mapping_class"] == label]
    subset.plot(
        ax=ax_bl2,
        color=color,
        linewidth=1.5,
        alpha=0.8,
        zorder=2
    )

ax_bl2.set_axis_off()
ax_bl2.set_title("After filling cloaking gaps", fontsize=12)





# add legend for change
patches = [mpatches.Patch(color=c, label=l) for c, l in zip(colors, labels)]
fig.legend(
    handles=patches,
    title="Change (%) in speed compared to map-matched trajectories",
    loc="lower center",      # bottom center of figure
    ncol=7,                  # number of columns in the legend (one per color)
    fontsize=12,             # legend text
    title_fontsize=14,
    bbox_to_anchor=(0.5, 0.02),  # adjust vertical position under figure
    frameon=False             # optional: remove box
)

#fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/MedianSpeed_Changes.png", dpi=300,bbox_inches="tight")

plt.show()




#%% (b) change in 85th percentile speed
#mm_rep_speed_kmh_p85
#diff_mm_rep_speed_kmh_p85_to_c_pct_mapping
#diff_mm_rep_speed_kmh_p85_to_f_pct_mapping

from Functions_evaluation_maps import plot_speedchange_maps
#import importlib
#importlib.reload(plot_speedchange_maps)

plot_speedchange_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_p85",
    bl_col="diff_mm_rep_speed_kmh_p85_to_c_pct_mapping",
    br_col="diff_mm_rep_speed_kmh_p85_to_f_pct_mapping",
    statspeed = "85th percentile"#,
    #bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    #save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    #no_change_color="red"
)




#%% (c) change in 15th percentile speed
#mm_rep_speed_kmh_p15
#diff_mm_rep_speed_kmh_p15_to_c_pct_mapping
#diff_mm_rep_speed_kmh_p15_to_f_pct_mapping

plot_speedchange_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_p15",
    bl_col="diff_mm_rep_speed_kmh_p15_to_c_pct_mapping",
    br_col="diff_mm_rep_speed_kmh_p15_to_f_pct_mapping",
    statspeed = "15th percentile",
    #bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    #save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    no_change_color="red"
)


#%% then, find road segments within 1km walking distance from schools







