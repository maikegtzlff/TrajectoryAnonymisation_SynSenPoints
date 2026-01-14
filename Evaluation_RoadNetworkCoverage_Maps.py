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
#%%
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




#%% SPEED ON ROAD SEGMENT - by point level data
# how do I want to look at speed on segment?
mm_speed_stats = mapmatched_gdf.groupby("osmid_final")["speed_kmh"].agg(
    mm_median_speed_kmh="median",
    mm_mean_speed_kmh="mean",
    mm_max_speed_kmh="max",
    mm_std_speed_kmh="std",
    mm_85th_percentile=lambda x: np.percentile(x, 85),
    n_mapmatched="count"
).reset_index()


c_speed_stats = cloaked_gdf.groupby("osmid_final")["speed_kmh"].agg(
    c_median_speed_kmh="median",
    c_mean_speed_kmh="mean",
    c_max_speed_kmh="max",
    c_85th_percentile=lambda x: np.percentile(x, 85),
    c_std_speed_kmh="std",
    n_cloaked="count"
).reset_index()


filled_gdf['speed_kmh'] = filled_gdf['filled_speed_kmh'].copy()
f_speed_stats = filled_gdf.groupby("osmid_final")["speed_kmh"].agg(
    f_median_speed_kmh="median",
    f_mean_speed_kmh="mean",
    f_max_speed_kmh="max",
    f_85th_percentile=lambda x: np.percentile(x, 85),
    f_std_speed_kmh="std",
    n_filled="count"
).reset_index()


speed_stats = mm_speed_stats.merge(c_speed_stats, on='osmid_final', how='left') # left because we only want osmids that had speed originally
speed_stats = speed_stats.merge(f_speed_stats, on='osmid_final', how='left')
speed_stats.head()



#%% std for all mapmatched data
print('std of speed by point in km/h: ', round(mapmatched_gdf.speed_kmh.std(),2))
print('mean of median road segment speed: ', round(mm_speed_stats.mm_median_speed_kmh.mean(),2))
print('median of median road segment speed: ', round(mm_speed_stats.mm_median_speed_kmh.median(),2))
print('max of median road segment speed: ', round(mm_speed_stats.mm_median_speed_kmh.max(),2))
print('percentiles of map-macthed speeds')
import numpy as np
mm_speed_stats_medianspeedosmid_percentile = mm_speed_stats["mm_median_speed_kmh"].quantile([0.50, 0.75, 0.90])
print(mm_speed_stats_medianspeedosmid_percentile)







print('\ncloaked')
print('median of median road segment speed: ', round(c_speed_stats.c_median_speed_kmh.median(),2))
print('max of median road segment speed: ', round(c_speed_stats.c_median_speed_kmh.max(),2))

print('\nfilled')
print('median of median road segment speed: ', round(f_speed_stats.f_median_speed_kmh.median(),2))
print('max of median road segment speed: ', round(f_speed_stats.f_median_speed_kmh.max(),2))


#%%
#%% only look at data within the Auckland isthimus - for maps
#%% add counts to road geometry
#osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
# isthmus only for maps - clipped in Qgis
osm_roads_akl = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype("int64")
osm_roads_akl.to_crs(2193, inplace=True) 

speed_stats.rename(columns={"osmid_final": "osm_id"}, inplace=True)
all_roads_akl_speeds = osm_roads_akl.merge(speed_stats, on='osm_id', how="left")
all_roads_akl_speeds.head() 
# median, max and 85th percentile in relation to maxspeed + 3
# speeding incident classified as True or False

#%% speeding incidents = 3km/h over speed limit
import numpy as np

# List of columns to compare to maxspeed
cols_to_check = ["mm_median_speed_kmh", "mm_max_speed_kmh", "mm_85th_percentile"]

# Loop over each column and create a new boolean column
for col in cols_to_check:
    new_col_name = col.replace("mm_", "").replace("_kmh", "") + "_over_max_mm"
    all_roads_akl_speeds[new_col_name] = np.where(
        all_roads_akl_speeds[col] >= all_roads_akl_speeds["maxspeed"] + 3,
        True,
        False
    )

all_roads_akl_speeds.head()

#%%
# List of columns to compare to maxspeed
cols_to_check = ["c_median_speed_kmh", "c_max_speed_kmh", "c_85th_percentile"]

# Loop over each column and create a new boolean column
for col in cols_to_check:
    new_col_name = col.replace("c_", "").replace("_kmh", "") + "_over_max_c"
    all_roads_akl_speeds[new_col_name] = np.where(
        all_roads_akl_speeds[col] >= all_roads_akl_speeds["maxspeed"] + 3,
        True,
        False
    )

cols_to_check = ["f_median_speed_kmh", "f_max_speed_kmh", "f_85th_percentile"]

# Loop over each column and create a new boolean column
for col in cols_to_check:
    new_col_name = col.replace("f_", "").replace("_kmh", "") + "_over_max_f"
    all_roads_akl_speeds[new_col_name] = np.where(
        all_roads_akl_speeds[col] >= all_roads_akl_speeds["maxspeed"] + 3,
        True,
        False
    )

all_roads_akl_speeds.head()

#%% look at change in speeding incidents
import numpy as np

# Define conditions
conditions = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (all_roads_akl_speeds["85th_percentile_over_max_mm"] == True) & (all_roads_akl_speeds["85th_percentile_over_max_c"] == True),  # speeding before and after
    (all_roads_akl_speeds["85th_percentile_over_max_c"] == True) & (all_roads_akl_speeds["85th_percentile_over_max_mm"] == False),
    (all_roads_akl_speeds["85th_percentile_over_max_c"] == False) & (all_roads_akl_speeds["85th_percentile_over_max_mm"] == True)
]

# Define corresponding choices
choices = [
    "no change",
    "false positive",
    "false negative"
]

# Create new column
all_roads_akl_speeds["incident_change_85th_cloaked"] = np.select(conditions, choices, default="other")




#%% map this quickly in qgis
all_roads_akl_speeds.to_parquet(r"E:\paper2\Figures\RoadNetworkCoverage\speeding_incidents/speedingIncidents_mm.parquet")