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

#%% SPEED ON ROAD SEGMENT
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