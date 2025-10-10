#%%
import geopandas as gpd
success_gdf_final = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final/shortestpath_osmways_output_final.parquet")
# get osm way id covered by shortest path
wayids = success_gdf_final.id.unique()

#%% now get geometries of these - full geometries not the ones covered by shortest path
roads_path = r"D:\paper2\Data\extraData\Geofabrik\new-zealand-latest-free.shp\gis_osm_roads_free_1.shp"
roads_gdf = gpd.read_file(roads_path)

print(roads_gdf.crs)
roads_gdf.head()

#%% find matching geometries
print(roads_gdf['osm_id'].dtype)
wayids.dtype
#%%
print(len(roads_gdf)) # 740,797  
roads_gdf['osm_id'] = roads_gdf['osm_id'].astype('int64')
ways_geom = roads_gdf[roads_gdf['osm_id'].isin(wayids)]
print(len(wayids)) # # 14,273
print(len(ways_geom)) # 14,273
ways_geom 

#%% instead of length look at unique osm_id
print(roads_gdf['osm_id'].nunique()) # 740,797 , same as length, ie each osmid only has one geometry in this gdf
print(len(wayids)) # 14,273

#%%
ways_geom.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/roadsOnShortestPath.parquet")

#%% find trajectory points on these roads
from pathlib import Path

folder = Path(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\tid_traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess")
# make a list of all .parquet files in that folder (and subfolders if needed)
files = sorted(folder.glob("*.parquet"))

#%%
import geopandas as gpd
import pandas as pd
from pathlib import Path

out_file = Path(r"D:\paper2\Data\merged_all.parquet")
first = True

from shapely import wkb
dfs = []
for f in files:
    df = pd.read_parquet(f)
    dfs.append(df)

big = pd.concat(dfs, ignore_index=True)
big['geometry'] = big['geometry'].apply(wkb.loads)
gdf = gpd.GeoDataFrame(big, geometry='geometry', crs=4326)


#%% must buffer trajectory points
gdf.to_crs(2193, inplace=True) # buffering in m
ways_geom.to_crs(2193, inplace=True) # must be the same crs for intersect
print(gdf.crs)
print(ways_geom.crs)

#gdf['buffer2m'] = gdf.geometry.buffer(2)
#gdf.set_geometry("buffer2m", inplace=True)


#%%
#import geopandas as gpd
#matches = gpd.sjoin(
#    gdf,
#    ways_geom,
#    how="left",          
#    predicate="intersects" 
#)

#%%
#matches.osm_id.unique() # some nan -->  spatial join  did not work

#%%
#print("no match", matches.osm_id.isna().sum())
#print("match", matches.osm_id.notna().sum())




# %% trz nearest edge instead
#gdf.set_geometry('geometry', inplace=True)
#print(gdf.geometry)

# PROBLEM WHEN USING ways_geom: each point is assigned a line in this gdf, 
# no matter how far away 
# and cant tell whether there is a closer road to the point because those roads have been removed from the df
# so apply join to the full road netwok, 
# then select onlzy those points on a road that represents a shortest path

roads_gdf.to_crs(2193, inplace=True) # must be the same crs for intersect

#nearestw = gpd.sjoin_nearest(gdf, ways_geom[['osm_id', 'geometry']], how='left')
nearestw = gpd.sjoin_nearest(gdf, roads_gdf[['osm_id', 'geometry']], how='left')


#%% now filter for points on shortest paths
nearestw['osm_id'] = nearestw['osm_id'].astype('int64')
nearestw_shortestpath = nearestw[nearestw['osm_id'].isin(wayids)]
print(nearestw_shortestpath)

#%%
len(nearestw_shortestpath) # 5,053,616

#%%
print(nearestw_shortestpath.osm_id.isna().sum())
print(nearestw_shortestpath.osm_id.notna().sum()) # now all have been assigned an osmid
#%%
nearestw_shortestpath.osm_id.nunique()


#%%
nearestw_shortestpath.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath.parquet")



#%% HERE IF IT CRASHES

#%%
import geopandas as gpd
nearestw_shortestpath = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath.parquet")
nearestw_shortestpath.head() # not cloaked yet, includes sensitive/unmachted points

#%% look at geometry and is_matched, is there a 'final" column?
nearestw_shortestpath.columns
# final_is_matched
#%%
nearestw_shortestpath.dtypes # final_is_matched is bool
#%% can caclualte speed per osmid based on this
# exclude unmatched points?
# include sensitive points!
print(len(nearestw_shortestpath)) #5,053,616
nearestw_shortestpath = nearestw_shortestpath[nearestw_shortestpath["final_is_matched"]==True] # len 4064523 
# doesn't align with my notes, but is what we are working with now
print(len(nearestw_shortestpath)) # 4,064,523 when set to final_is_matched

#%% look at match geometry
nearestw_shortestpath.match_geometry.isna().any() #np.False_, good

#%% 
nearestw_shortestpath.crs #2193

#%%
nearestw_shortestpath.geometry # this is not the match geometry, change to match geometry!

#%%
from shapely import wkb
nearestw_shortestpath["match_geometry"] = nearestw_shortestpath["match_geometry"].apply(wkb.loads)
nearestw_shortestpath = nearestw_shortestpath.set_geometry("match_geometry")
print(nearestw_shortestpath.crs)
nearestw_shortestpath.geometry




#%%
# must sort by timestamp
nearestw_shortestpath = nearestw_shortestpath.sort_values(by=["tid", "datetime_loc_tz"])
# only keep relevant columns to save ram
nearestw_shortestpath = nearestw_shortestpath[['uid', 'tid', 'point_id', 'cloaking', 'datetime_loc_tz', 'match_geometry', 'osm_id' ]]
nearestw_shortestpath.dtypes

#%%
nearestw_shortestpath = nearestw_shortestpath.rename(columns={'match_geometry': 'geometry'})
nearestw_shortestpath = nearestw_shortestpath.set_geometry('geometry')
print(nearestw_shortestpath.crs)
nearestw_shortestpath.geometry

#%% must set crs
nearestw_shortestpath.set_crs(4326, inplace=True)
#%%
nearestw_shortestpath.to_crs(2193, inplace=True)
print(nearestw_shortestpath.crs)

#%% tids are not meaningful anymore, as they only store trajectory points on shortest path
# create a tid specifically for speed calculation, calculate speed per osmid
nearestw_shortestpath['tid_osmid'] = nearestw_shortestpath['tid'] + '_' + nearestw_shortestpath['osm_id'].astype('str')
print(nearestw_shortestpath['tid_osmid'].nunique()) # 1,040,475
nearestw_shortestpath.head()

#%% calculate speed per trajetory to save RAM
import geopandas as gpd, gc, os
from movingpandas import Trajectory
from tqdm import tqdm

import warnings
from movingpandas.trajectory import TimeZoneWarning

warnings.filterwarnings("ignore", category=TimeZoneWarning)


out_dir = "D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed_tid_osmid"
os.makedirs(out_dir, exist_ok=True)

for tid, sub in tqdm(nearestw_shortestpath.groupby("tid_osmid"), total=nearestw_shortestpath["tid_osmid"].nunique()):
    try:
        if len(sub) < 2: continue
        traj = Trajectory(sub, traj_id=tid, t="datetime_loc_tz")
        traj.add_speed(overwrite=True)
        traj.to_point_gdf().to_parquet(f"{out_dir}/{tid}.parquet")
    except Exception as e:
        print(f"Skip {tid}: {e}")


# startet 4:35pm 9th Oct
# looked at speed calculations in QGIS, seem off
# point have the same geometry, speed is close to 0 often... but not always. some are 9m/s so 30km/h an hour
# how does map-matching affect speed calculation?
# 12% at 4:45pm


#%% load speed data
import geopandas as gpd
import pandas as pd
from glob import glob
import os
from tqdm import tqdm


# Find all parquet files
parquet_files = glob(os.path.join(out_dir, "*.parquet"))
print(f"Found {len(parquet_files)} Parquet files")

# Read and concatenate with progress bar
gdf_list = []
for f in tqdm(parquet_files, desc="Loading parquet files"):
    gdf_list.append(gpd.read_parquet(f))

# Combine into one GeoDataFrame
nearestw_shortestpath_speed = gpd.GeoDataFrame(pd.concat(gdf_list, ignore_index=True))

# Optional: set geometry column explicitly
nearestw_shortestpath_speed = nearestw_shortestpath_speed.set_geometry("geometry")

# Check result
print(nearestw_shortestpath_speed.info())
print(nearestw_shortestpath_speed.head())

# reading files takes quite some time, store them all as one once loaded....
# 69% after 2 hours 20 minutes

#%% export as one to save loading time
nearestw_shortestpath_speed.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath_speed.parquet")

#%% 
nearestw_shortestpath_speed = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath_speed.parquet")

#%% aggregate speed stats by osmid: min, max, mean, median, std
# this is the speed lookup table to base the speed of synthetic trajectories on
nearestw_shortestpath_speed.head() # speed on all shortest path segments

#%% missing datetime column, join to get datetime back
# get timestamp info from point_id column
nearestw_shortestpath_speed["timestamp_unix"] = nearestw_shortestpath_speed["point_id"].str.split("_").str[-1].astype(int)
nearestw_shortestpath_speed["datetime"] = pd.to_datetime(nearestw_shortestpath_speed["timestamp_unix"], unit='s', utc=True)
nearestw_shortestpath_speed["datetime_akl"] = nearestw_shortestpath_speed["datetime"].dt.tz_convert("Pacific/Auckland")

nearestw_shortestpath_speed.head()


#%% look at median speed across shortest paths
# how many points have 0 speeds?
import numpy as np

# Count near-zero and zero speeds
zero_speed = (nearestw_shortestpath_speed["speed"] == 0).sum()
near_zero_speed = (nearestw_shortestpath_speed["speed"].abs() < 0.1).sum()

# Count speeds over 5 km/h
over_5kmh = (nearestw_shortestpath_speed["speed"] > 5 / 3.6).sum()

# Optionally get totals and percentages
total = len(nearestw_shortestpath_speed)
print(f"Total points: {total:,}")
print(f"Zero speed: {zero_speed:,} ({zero_speed / total:.2%})")
print(f"Near zero (<0.1 m/s): {near_zero_speed:,} ({near_zero_speed / total:.2%})")
print(f"Over 5 km/h: {over_5kmh:,} ({over_5kmh / total:.2%})")


#%% look at median speed across shortest paths, ignoring 0 speeds
import pandas as pd

nearestw_shortestpath_speed["speed_kmh"] = nearestw_shortestpath_speed["speed"] * 3.6

# (1) all points
stats_all = nearestw_shortestpath_speed["speed_kmh"].agg(["median", "mean", "min", "max", "std"])

# (2) ignoring zero speeds
stats_nonzero = nearestw_shortestpath_speed.loc[nearestw_shortestpath_speed["speed"] > 0, "speed_kmh"].agg(["median", "mean", "min", "max", "std"])

# (3) only speeds > 5 km/h
stats_over5 = nearestw_shortestpath_speed.loc[nearestw_shortestpath_speed["speed_kmh"] > 5, "speed_kmh"].agg(["median", "mean", "min", "max", "std"])

# (4) speeds between 5 and 150 km/h
stats_between = nearestw_shortestpath_speed.loc[(nearestw_shortestpath_speed["speed_kmh"] > 5) & (nearestw_shortestpath_speed["speed_kmh"] <= 150), "speed_kmh"].agg(["median", "mean", "min", "max", "std"])


# combine into one table
counts = pd.Series({
    "All speeds": len(nearestw_shortestpath_speed),
    "Non-zero": (nearestw_shortestpath_speed["speed"] > 0).sum(),
    ">5 km/h": (nearestw_shortestpath_speed["speed_kmh"] > 5).sum(),
    "5–150 km/h": ((nearestw_shortestpath_speed["speed_kmh"] > 5) & (nearestw_shortestpath_speed["speed_kmh"] <= 150)).sum()
}, name="count")

summary = pd.concat([summary, counts.to_frame().T]).round(2)
print(summary)
#%%
nearestw_shortestpath_speed.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath_speed_kmh.parquet")

#%% only look at speeds between 5 anf 150km/h
nearestw_shortestpath_speed_5to150kmh = nearestw_shortestpath_speed[(nearestw_shortestpath_speed["speed_kmh"] >= 5) & (nearestw_shortestpath_speed["speed_kmh"] <= 150)]
nearestw_shortestpath_speed_5to150kmh = nearestw_shortestpath_speed_5to150kmh.reset_index(drop=True)
nearestw_shortestpath_speed_5to150kmh.head()
#%%
print(len(nearestw_shortestpath_speed_5to150kmh))
nearestw_shortestpath_speed_5to150kmh.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath_speed_kmh_5to150kmh.parquet")

#%% Median speed on road network segment lookup based on 
# * time of day and
nearestw_shortestpath_speed_5to150kmh["hour"] = nearestw_shortestpath_speed_5to150kmh["datetime_akl"].dt.hour

# and seadon?
def get_season(dt):
    month = dt.month
    if month in [12, 1, 2]:
        return "summer"
    elif month in [3, 4, 5]:
        return "autumn"
    elif month in [6, 7, 8]:
        return "winter"
    else:
        return "spring"


nearestw_shortestpath_speed_5to150kmh["season"] = nearestw_shortestpath_speed_5to150kmh["datetime_akl"].apply(get_season)
nearestw_shortestpath_speed_5to150kmh.head()


#%% ** (1) the individual user, 
import pandas as pd

# Group by season, user, and OSM ID
grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["season", "uid", "osm_id", "hour"])["speed_kmh"]

# Aggregate statistics
speed_stats = grouped.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats = speed_stats.round(2)

print(speed_stats['count'].median())
print(speed_stats.head())


#%% ** (2) all users, 
# Group by season, user, and OSM ID
#grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["season", "osm_id", "hour"])["speed_kmh"]
grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["osm_id", "hour"])["speed_kmh"]

# Aggregate statistics
speed_stats = grouped.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats = speed_stats.round(2)

print(speed_stats['count'].median())
print(speed_stats.head())
#%% are all osmids covered this way
success_gdf_final = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final/shortestpath_osmways_output_final.parquet")
# get osm way id covered by shortest path
wayids = success_gdf_final.id.unique()

speed_stats["osm_id"].isin(wayids).all() # true, all osmid have at least one speed record - but for each season and hour combination?
#%%
def check_all_osm_ids(group):
    # Returns True if all osm_ids in the list are in this group
    return set(wayids).issubset(set(group["osm_id"]))

#speed_stats.groupby(["season", "hour"]).apply(check_all_osm_ids).reset_index(name="all_osm_ids_present")
# all false, i.e., no group has speeds for every combination
speed_stats.groupby(["hour"]).apply(check_all_osm_ids).reset_index(name="all_osm_ids_present") # still false

#%% how about when not lloking at the season?


#%% * traffic statistics, 
#%% * speed limits




#%% look for backup speed data in osm info and TomTom