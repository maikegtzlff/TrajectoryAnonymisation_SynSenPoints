#%%
import geopandas as gpd
success_gdf_final = gpd.read_parquet(r"D:\paper2\Data\shortestpath_output/cloaked_od_shortestpaths_final.parquet")
# get osm way id covered by shortest path
wayids = success_gdf_final.id.unique() 

#%% now get geometries of these - full geometries not the ones covered by shortest path
#roads_path = r"D:\paper2\Data\extraData\Geofabrik\new-zealand-latest-free.shp\gis_osm_roads_free_1.shp"
#roads_gdf_georabrik = gpd.read_file(roads_path)

#print(roads_gdf_georabrik.crs)
#roads_gdf_georabrik.head()

#%% find matching geometries
#print(roads_gdf_georabrik['osm_id'].dtype)
#wayids.dtype

#%%
#print(len(roads_gdf_georabrik)) # 740,797  
#roads_gdf_georabrik['osm_id'] = roads_gdf_georabrik['osm_id'].astype('int64')
#ways_geom = roads_gdf_georabrik[roads_gdf_georabrik['osm_id'].isin(wayids)]
#print(len(wayids)) # 23,700 list of osm ids covering shortest paths
#print(len(ways_geom)) # 23,613 matching found geometries
#ways_geom 

#%% look at 'missing' roads
#ways_geom_ids = ways_geom["osm_id"].unique()
#ways_geom_ids

#%%
#print(len(wayids))
#print(len(ways_geom_ids))
#missingids = list(set(wayids) - set(ways_geom_ids))
#missingids
#%%
#print(pd.Series(wayids).nunique()) #23,700
#print(pd.Series(ways_geom_ids).nunique()) #23,613

#print(pd.Series(wayids).nunique() - pd.Series(ways_geom_ids).nunique())
#print(pd.Series(missingids).nunique()) # both 87
# 87 edges are part of the shortest path but not in the roads gdf from geofabrik


#%% look at those shortest path segments
#missing_osm_edges = success_gdf_final[success_gdf_final['id'].isin(missingids)]
#missing_osm_edges
#%%
#print(len(missing_osm_edges)) # 1537
#print(missing_osm_edges.id.nunique()) # 87 - so these edges are part of multiple shortest paths
#missing_osm_edges.head() # have u and v as well as edge id


#%% look at edges
from joblib import load
#G = load(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath\graph.joblib")

#nodes = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet")
edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")
edges.head()
# edges != roads gdf
#%% 
edges.columns # do have a maxspeed column! and id and u and v
# why work this the osm shapefile when we have the edges. 
# should not be any missing edges here
# the only "issue" is that ede_ids are not unique and i have not set unique edges_ids before running the shortest path
# so must disolve based on id first
# also makes more sense to calculate speeds on the full road

#%% dissolve based on edge id
# but check first: is the maxpseed always the same per unique edge id?
uniq_maxpeed = edges.groupby("id")["maxspeed"].nunique()
e_multi_speed = uniq_maxpeed[uniq_maxpeed > 1]
e_multi_speed # empty, ie all have only one maxspeed per edge id (or none)

#%%
pd.set_option('display.max_columns', None)
edges.head()
#%%  now dissolve based on id
edges_dissolved = edges.dissolve(
    by="id",
    aggfunc={
        "u": "first",
        "v": "last",
        "name": lambda x: list(x.unique()),
        "length": "sum",      
        "maxspeed": "first",  # checked that there is only one
        "oneway": lambda x: list(x.unique()),
        "surface": lambda x: list(x.unique())       
    }
).reset_index()

edges_dissolved

#%% export edges dissolved
edges_dissolved.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges_dissolved.parquet")

#%% now look for edges along shortest path
ways_geom = edges_dissolved[edges_dissolved['id'].isin(wayids)]
print(len(wayids)) # 23,700 list of osm ids covering shortest paths
print(len(ways_geom)) # 23,700 matching found geometries
print(ways_geom.id.nunique())
ways_geom.head() # geometries are multilinestrings...

#%%
print(edges.geom_type.value_counts())
print(ways_geom.geom_type.value_counts()) # dissolve results in MultiLineString, i.e.e, line segments were not touching

#%%
ways_geom.to_parquet(r"D:\paper2\Data\shortestpath_output/edgesdissolved_shortestpath_geom.parquet")


#%% find trajectory points on these roads to calculate speed
%%time
from pathlib import Path
import pandas as pd
import geopandas as gpd

folder = Path(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\tid_traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess")
# make a list of all .parquet files in that folder (and subfolders if needed)
files = sorted(folder.glob("*.parquet"))

#out_file = Path(r"D:\paper2\Data\shortestpath_output\tid_traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess.parquet")
first = True

from shapely import wkb
dfs = []
for f in files:
    df = pd.read_parquet(f)
    dfs.append(df)
#%%
any(df.match_geometry.notna().any() for df in dfs) # ok some dfs have a matched geometry
#%%
[i for i, df in enumerate(dfs) if df.match_geometry.notna().any()]
#%%
dfs[7].match_geometry
#%%
type(dfs[7].match_geometry.iloc[0])
#%%
from shapely import wkb
import pandas as pd
df = dfs[7].copy()
df["geom"] = df.match_geometry.apply(
    lambda x: wkb.loads(x) if isinstance(x, (bytes, bytearray)) and pd.notna(x) else None
)

df[['geom', 'match_geometry']]
# works, so applly to full df

#%% 18:09
traj_mm = pd.concat(dfs, ignore_index=True)
#traj_mm['match_geometry'] = traj_mm['match_geometry'].apply(wkb.loads) # shouldn't this be set to match_geometry?
traj_mm["geom"] = traj_mm.match_geometry.apply(
    lambda x: wkb.loads(x) if isinstance(x, (bytes, bytearray)) and pd.notna(x) else None
)
#%%
traj_mm.head()
#%%
traj_mm = gpd.GeoDataFrame(traj_mm, geometry='geom', crs=4326)

#traj_mm.to_parquet(out_file, index=False)
# 27.56GB RAM at 14:14 - loading in trajectories
# 32Gb at 14:25
# 34GB at 14:30
# dine before 15:15, says 38 minutes
# now ~73GB of ram

# ran out of RAM, had to restart and load data again
# 5:15pm
# wall time 30 minutes

#%% COMPARE GEOMETRY COLUMMS TO ENSURE GEOMETRY IS SET TO MAP-MACTHED POINTS
traj_mm[['geometry', 'geom', 'match_xy_tuple']]

#%% look at match distances
print(traj_mm.loc[traj_mm.match_distance != -9999, "match_distance"].min())
print(traj_mm.match_distance.median()) # 18 from the house to the road
print(traj_mm.match_distance.max())

#%%
import matplotlib.pyplot as plt

# Plot histogram
plt.figure(figsize=(10,6))
plt.hist(traj_mm['match_distance'], bins=50, color='skyblue', edgecolor='black')
plt.xlabel('Match Distance')
plt.ylabel('Frequency')
plt.title('Histogram of traj_mm.match_distance')
plt.grid(True)
plt.show()


#%% REMOVE POINTS THAT ARE NOT MAP-MATCHED
traj_mm[traj_mm['final_is_matched']==True][['final_is_matched', 'geom', 'match_xy_tuple']] # looks good
#%%
traj_mm = traj_mm[traj_mm['final_is_matched']==True].copy()

#%%
print(f"{traj_mm.memory_usage(deep=True).sum() / 1024**3:.2f} GB") # 27GB
#%% save as one parquet file
traj_mm.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched/traj_mm.parquet", index=False)


#%% trajectory points and edges must have the same crs
traj_mm.to_crs(2193, inplace=True) # buffering in m
ways_geom.to_crs(2193, inplace=True) # must be the same crs for intersect
print(traj_mm.crs)
print(ways_geom.crs)

#%% 
#%%
traj_mm.final_is_matched.unique() # includes False, should only be True
# 'match_roadname', 'match_distance' could also be of interes




#%% find nearest edge instead
#nearestw = gpd.sjoin_nearest(traj_mm, ways_geom[['osm_id', 'geometry']], how='left')
# PROBLEM WHEN USING ways_geom: each point is assigned a line in this gdf, 
# no matter how far away 
# and cant tell whether there is a closer road to the point because those roads have been removed from the df
# so apply join to the full road netwok, 
# then select onlzy those points on a road that represents a shortest path

edges_dissolved.to_crs(2193, inplace=True) # must be the same crs for intersect
#nearestw = gpd.sjoin_nearest(traj_mm, edges_dissolved[['id', 'geometry']], how='left') # only keeping information from these columns
nearestw = gpd.sjoin_nearest(traj_mm, edges_dissolved, how='left',  distance_col='dist_to_edge') # keep all columns from edges_dissolved and keep track of the (euclidean) distance between point and assigned edge
# could also limit the search radius
# nearestw = gpd.sjoin_nearest(traj_mm, edges_dissolved, how='left',  distance_col='dist_to_edge', max_distance=10) # distances are in CRS units




#%% look at geometry of nearestw - should be point
print(nearestw.geom_type.value_counts()) # 10,715,219 points

#%%
nearestw.head() # look for column names
# dist_to_edge
#%%
print(nearestw.dist_to_edge.min()) # close to 0
print(nearestw.dist_to_edge.median()) # 0.15m
print(nearestw.dist_to_edge.max()) # 23,249m --> too far for a mapmatched point 
# still 23,249m after removing unmatched points and setting geometry to map-matched geometry
# map-matched points should be witing 0-2m

#Sila: FILTER THE ONES OUT WITH OVER 100M


#%% how mny points are over 100m to the spatial join nearest edge?
large_dist_to_edge = nearestw[nearestw.dist_to_edge>100] # 91,384 out of 10,670,925 --> 0.8566%
large_dist_to_edge.to_parquet(r"D:\paper2\Data\shortestpath_issues/large_dist_to_edge.parquet")
# ANSWER: EDGES (AND NODES) D) NOT COVER ALL OF AUCKLAND

#%% look at OD/ cloaked regions - are any outside the coverage of my edges/nodes?




#%% ONLY INTERESTED ON POINT ON SHORTEST PATH - do they have more realistic distances?
nearestw_shortestpath = nearestw[nearestw['id'].isin(wayids)]
print(nearestw_shortestpath) #7,863,897 points on edges along the shortest path

#%% export these too
nearestw_shortestpath.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched/trajpointsOnShortestPath.parquet", index=False)

#%% look at max distance now
print(nearestw_shortestpath.dist_to_edge.min()) # close to 0
print(nearestw_shortestpath.dist_to_edge.median()) # 0.15
print(nearestw_shortestpath.dist_to_edge.max()) # 9km

nearestw_shortestpath[nearestw_shortestpath.dist_to_edge>100] # 3,383 points
#%% look at those in qgis, remove them from speed calculations
nearestw_shortestpath[nearestw_shortestpath.dist_to_edge>100].to_parquet(r"D:\paper2\Data\shortestpath_issues/large_dist_to_edge_shortestpath.parquet")

#%%
nearestw_shortestpath = nearestw_shortestpath[nearestw_shortestpath.dist_to_edge<100].copy()
nearestw_shortestpath.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched/trajpointsOnShortestPath_u100mDist.parquet", index=False)




#%% HERE IF IT CRASHES
#%%
import geopandas as gpd
nearestw_shortestpath = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched/trajpointsOnShortestPath_u100mDist.parquet")
nearestw_shortestpath.head() # not cloaked yet, includes sensitive/unmachted points

#%% look at geometry and is_matched, is there a 'final" column?
nearestw_shortestpath.columns
# final_is_matched
# GEOM IS OUR map-matched COLUMN
#%%
nearestw_shortestpath[['final_is_matched', 'geom']]
#%%
nearestw_shortestpath.geometry
#%%
nearestw_shortestpath['final_is_matched'].unique() # all True

#%% 

#%% can caclualte speed per osmid based on this
# exclude unmatched points?
# include sensitive points!
len(nearestw_shortestpath) # 7,860,514 points used for speed lookup

#%% we only want to simulate speeds over 5km/h --> movement not stops
# do not want speeds over 150mkh either, likely a miscalculation

#%% look at match geometry
print(nearestw_shortestpath.geom.isna().any()) #np.False_, good
print(nearestw_shortestpath.crs) #2193
nearestw_shortestpath.geometry # this is match geometry

#%%
# must sort by timestamp
#nearestw_shortestpath = nearestw_shortestpath.sort_values(by=["tid", "datetime_loc_tz"])
# only keep relevant columns to save ram
#nearestw_shortestpath = nearestw_shortestpath[['uid', 'tid', 'point_id', 'cloaking', 'datetime_loc_tz', 'geom', 'id' ]]
# nearestw_shortestpath.dtypes

#%%
# change geometry column name
nearestw_shortestpath = nearestw_shortestpath.rename(columns={"geometry": "raw_geometry"})
nearestw_shortestpath = nearestw_shortestpath.rename(columns={"geom": "geometry"})
nearestw_shortestpath = nearestw_shortestpath.set_geometry("geometry")
nearestw_shortestpath.crs = 2193

# must check geometry again
print(nearestw_shortestpath.crs)
nearestw_shortestpath.geometry


#%% tids are not meaningful anymore, as they only store trajectory points on shortest path
# create a tid specifically for speed calculation, calculate speed per osmid
nearestw_shortestpath['tid_osmid'] = nearestw_shortestpath['tid'] + '_edge_' + nearestw_shortestpath['id'].astype('str')
print(nearestw_shortestpath['tid_osmid'].nunique()) # 1,879,528
nearestw_shortestpath.head()

# expecting  1,879,528 files to be created, but some won't when the tid only has one trajecory point
# maybe it does make more sense to calculate speed over multiple edges?
# would also mean less processing load 
# and more speed data, as the chances of one normal tid having only one point are low
# only 18652 files to be processed
# much fatser, only 12  min

# this also keeps track of the cloaking column

#%% calculate speed per trajetory to save RAM
import geopandas as gpd, gc, os
from movingpandas import Trajectory
from tqdm import tqdm

import warnings
from movingpandas.trajectory import TimeZoneWarning

warnings.filterwarnings("ignore", category=TimeZoneWarning)


out_dir = r"E:\paper2\Data\shortestpath_output/speedOnTid_columns"

for tid, sub in tqdm(nearestw_shortestpath.groupby("tid"), total=nearestw_shortestpath["tid"].nunique()):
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

# started 3pm #rd Dec
# Skip 20191228_0d105d8c884c653542c76c25aee0bcf4dd040e7e_edge_52091590: single positional indexer is out-of-bounds

# crashed VM over night after changing ouput drive to one that is not full
# startet at 21:05, last file written at 21:38 on 3rd dec
# but VM time is off, says its 20:16 on Dec 3rd when its 9:16am on Dec 4th

# 12 mins based on tid and reduced columns
# 

#%% load speed data
import geopandas as gpd
import pandas as pd
from glob import glob
import os
from tqdm import tqdm

out_dir = r"E:\paper2\Data\shortestpath_output/speedOnTid_columns"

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

# 4thd Dec: much quicker (14 mins)

#%% export as one to save loading time
nearestw_shortestpath_speed.to_parquet(r"E:\paper2\Data\shortestpath_output/traj_osmid_shortestpath_speed_allColumns4Dec.parquet")

#%% 
nearestw_shortestpath_speed = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath_speed.parquet")

#%% aggregate speed stats by osmid: min, max, mean, median, std
# this is the speed lookup table to base the speed of synthetic trajectories on
pd.set_option("display.max_columns", None)
nearestw_shortestpath_speed.head() # speed on all shortest path segments

#%%
print(nearestw_shortestpath_speed.columns)
# tid
# id for edge id
# maxspeed for speed limit on edge
# speed for trajectory speed of point
# thee is a datetime column for Auckland timezone 
# there is an hour column

# last and firt point before a sensititbe locations are labeled
print(nearestw_shortestpath_speed.gap_label.unique())
# last is origin, first is destination
#gap_label_working
print(nearestw_shortestpath_speed.gap_label_working.unique()) # all either True or None

# no odid though
# how did I construct the odid?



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

#%% between 5 and 150km/h
between_5_150 = nearestw_shortestpath_speed[(nearestw_shortestpath_speed['speed'] >= 5/3.6) & (nearestw_shortestpath_speed['speed'] <= 150/3.6)].shape[0]
print(f"Between 5 and 150: {between_5_150:,} ({between_5_150 / total:.2%})")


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

table = pd.DataFrame({
    "all_points": stats_all,
    "nonzero": stats_nonzero,
    "over_5": stats_over5,
    "between_5_150": stats_between
})

print(table)

#%%
nearestw_shortestpath_speed.to_parquet(r"e:\paper2\Data\shortestpath_output\traj_osmid_shortestpath_speed_allColumns_speedkmh_4Dec.parquet")

#%% only look at speeds between 5 anf 150km/h
nearestw_shortestpath_speed_5to150kmh = nearestw_shortestpath_speed[(nearestw_shortestpath_speed["speed_kmh"] >= 5) & (nearestw_shortestpath_speed["speed_kmh"] <= 150)]
nearestw_shortestpath_speed_5to150kmh = nearestw_shortestpath_speed_5to150kmh.reset_index(drop=True)
nearestw_shortestpath_speed_5to150kmh.head()
#%%
print(len(nearestw_shortestpath_speed_5to150kmh))
nearestw_shortestpath_speed_5to150kmh.to_parquet(r"e:\paper2\Data\shortestpath_output\traj_osmid_shortestpath_speed_allColumns_speedkmh_5to150kmh_4Dec.parquet")

#%%
import geopandas as gpd
nearestw_shortestpath_speed_5to150kmh = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\speed/traj_osmid_shortestpath_speed_kmh_5to150kmh.parquet")
nearestw_shortestpath_speed_5to150kmh.head()

#%% Median speed on road network segment lookup based on 
# season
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


nearestw_shortestpath_speed_5to150kmh["season"] = nearestw_shortestpath_speed_5to150kmh["datetime"].apply(get_season)
nearestw_shortestpath_speed_5to150kmh.head()


#%% add time of day
import pandas as pd

#nearestw_shortestpath_speed_5to150kmh['hour'] = nearestw_shortestpath_speed_5to150kmh['datetime'].dt.hour

bins = [0, 7, 9, 12, 13, 16, 18, 20, 21, 24]
labels = [
    "0 to 7",
    "7 to 9",
    "9 to 12",
    "12 to 13",
    "13 to 16",
    "16 to 18",
    "18 to 20",
    "20 to 21",
    "21 to 24"
]

nearestw_shortestpath_speed_5to150kmh['hour_of_day'] = pd.cut(
    nearestw_shortestpath_speed_5to150kmh['hour'],
    bins=bins,
    labels=labels,
    right=False,   # include left edge, exclude right (so 7:00 → 07–09)
    include_lowest=True
)

nearestw_shortestpath_speed_5to150kmh.head()

#%%
nearestw_shortestpath_speed_5to150kmh.to_parquet(r"e:\paper2\Data\shortestpath_output\traj_osmid_shortestpath_speed_allColumns_speedkmh_5to150kmh_4Dec.parquet")


#%%
nearestw_shortestpath_speed_5to150kmh = pd.read_parquet(r"e:\paper2\Data\shortestpath_output\traj_osmid_shortestpath_speed_allColumns_speedkmh_5to150kmh_4Dec.parquet")
nearestw_shortestpath_speed_5to150kmh.head()





#%% ** get speed stats in meters per second
#%% (1) least detailed 
# start with the most generic stats aggegration, this will be the baseline - aka we have data for these edges if looking at the most generic version of our trajectory speeds
# all users, not taking season OR TIME into account
grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["id"])["speed"]
speed_stats_ns_nh = grouped.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats_ns_nh = speed_stats_ns_nh.round(2)

speed_stats_ns_nh = speed_stats_ns_nh.rename(columns={
    "min": "ns_nh_min_speed_ms",
    "median": "ns_nh_median_speed_ms",
    "mean": "ns_nh_mean_speed_ms",
    "max": "ns_nh_max_speed_ms",
    "std": "ns_nh_std_speed_ms", 
    "count": "count_nseason_nhour"
})

print(speed_stats_ns_nh['count_nseason_nhour'].median()) # on average, 53 speed observations per road segment contributing to the median speed calculation
print(speed_stats_ns_nh.head())

#%% add a season and time column
speed_stats_ns_nh['hour_of_day'] = "all" 
speed_stats_ns_nh['season'] = "all"
speed_stats_ns_nh.head()

#%% (2) 
# all users, not taking seaons into account but looking at time
grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["id", "hour_of_day"])["speed"]
speed_stats_ns = grouped.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats_ns = speed_stats_ns.round(2)

speed_stats_ns = speed_stats_ns.rename(columns={
    "min": "ns_min_speed_ms",
    "median": "ns_median_speed_ms",
    "mean": "ns_mean_speed_ms",
    "max": "ns_max_speed_ms",
    "std": "ns_std_speed_ms"
})

print(speed_stats_ns['count'].median())

speed_stats_ns['season'] = "all"
speed_stats_ns.head()


#%% (3)
#  all users, by season AND hour of day
grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["season", "id", "hour_of_day"])["speed"]
# Aggregate statistics
speed_stats = grouped.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats = speed_stats.round(2)

speed_stats = speed_stats.rename(columns={
    "min": "min_speed_ms",
    "median": "median_speed_ms",
    "mean": "mean_speed_ms",
    "max": "max_speed_ms",
    "std": "std_speed_ms"
})

print(speed_stats['count'].median())
print(speed_stats.head())


#%% (4) most detailed
# Group by season, user, and OSM ID
grouped_u = nearestw_shortestpath_speed_5to150kmh.groupby(["uid", "season", "id", "hour_of_day"])["speed"]
# Aggregate statistics
speed_stats_u = grouped_u.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats_u = speed_stats_u.round(2)

speed_stats_u = speed_stats_u.rename(columns={
    "min": "u_min_speed_ms",
    "median": "u_median_speed_ms",
    "mean": "u_mean_speed_ms",
    "max": "u_max_speed_ms",
    "std": "u_std_speed_ms",
    "count": "u_count"
})

print(speed_stats_u['u_count'].median())
print(speed_stats_u.head())




#%% look at counts, ignoring 0 counts
# my four dfs
# speed_stats_ns_nh
# speed_stats_ns
# speed_stats
# speed_stats_u

median_count_speed_stats_ns_nh = speed_stats_ns_nh.loc[speed_stats_ns_nh['count_nseason_nhour'] > 0, 'count_nseason_nhour'].median()
median_count_speed_stats_ns = speed_stats_ns.loc[speed_stats_ns['count'] > 0, 'count'].median()

median_count = speed_stats.loc[speed_stats['count'] > 0, 'count'].median()
median_count_u = speed_stats_u.loc[speed_stats_u['u_count'] > 0, 'u_count'].median()


print('median counts')
print('by user, season and hour', median_count_u) # 1
print('all users, by season and hour', median_count) # 3
print('all users, by hour not season', median_count_speed_stats_ns) # 3
print('all users, not by season or hour', median_count_speed_stats_ns_nh) # 3
#%% must rename one of the count columns
speed_stats_ns.rename(columns={'count': 'count_nseasons'}, inplace=True)
speed_stats.rename(columns={'count': 'count_seasons'}, inplace=True)


#%% GENERATING SYNTHETIC TRAJECTORIES
# osm speed limit info is the baseline for all speeds in the speed lookup
import geopandas as gpd
ways_geom_speed = gpd.read_parquet(r"D:\paper2\Data\shortestpath_output/edgesdissolved_shortestpath_geom.parquet") # disolved edges along the shortest path
ways_geom_speed.head() #length is the correct segment length, u and v are also the ones from the first and last edge when disolving


#%% ADD median speeds to speedlimits
print(len(ways_geom_speed)) # 23,700
print(ways_geom_speed.id.nunique()) #23,700
print('what is the proportion of no data for maxspeed?', ways_geom_speed["maxspeed"].isna().mean() * 100)
print(ways_geom_speed.columns)

# have median speed per user and for all users in the same table
# start merge based on least granular df, most detailed goes last
# (1) speed_stats_ns_nh
# (2) speed_stats_ns
# (3) speed_stats
# (4) speed_stats_u

print(len(speed_stats_ns_nh)) # 22,508 length of df
print(speed_stats_ns_nh.id.nunique()) # 22,508 unique road segments --> one row per segment
# these are the shortest path segments we have trajectory data for
print(speed_stats_ns_nh.columns)

# both have the id column, but there is more id's in ways_geom_speed than in speed_stats_ns_nh --> we do not have speeds for all edges needed for shortest path

#%% merge based on id, keep all data
maxspeed_speed_stats_ns_nh = ways_geom_speed.merge(speed_stats_ns_nh, on= 'id', how='outer')
print(len(maxspeed_speed_stats_ns_nh))  # 23,700, same as the bigger input ways_geom_speed
maxspeed_speed_stats_ns_nh.head()

#%% for all of these, add  hour of the day
# want one row of data, i.e., looking up one row and just jumpling along the columns until the final speed is found. Same row
# i.e., looking up speed by
# uid, season and time of day for shortest path, then go through the columns in order of hierachy 


# so join the df to the most detailed trajectory one. might be 
# not sure if the hour_of_day and season columns for "all" can remain...
maxspeed_speed_stats_ns_nh.rename(columns={'hour_of_day': 'hour_of_day_nh', 'season':'nseason'}, inplace=True)
maxspeed_speed_stats_ns_nh.head()




#%% add rest of trajectory speed stats
# (2) speed_stats_ns
#speed_stats_ns.head() # must rename season column
speed_stats_ns.rename(columns={'season':'nseason'}, inplace=True)
speed_stats_ns.head() 
# (3) speed_stats
# (4) speed_stats_u

#%%
#%% merge to previous df
maxspeed_speed_stats_ns_h = maxspeed_speed_stats_ns_nh.merge(speed_stats_ns, on= ['id', 'nseason'], how='outer')
print(len(maxspeed_speed_stats_ns_nh)) # 23.700 all edges once
print(len(maxspeed_speed_stats_ns_h)) # 203,764 because we have added teh hours_of_day breakdown
print(maxspeed_speed_stats_ns_h['id'].nunique()) # 23,700
#%%
pd.set_option("display.max_columns", None)
maxspeed_speed_stats_ns_h.head()

#%%
# (3) speed_stats
print(maxspeed_speed_stats_ns_h.columns.intersection(speed_stats.columns))
# must merge based on 'id', 'hour_of_day'
#%% count should not be in common, rename both
#print(maxspeed_speed_stats_ns_h.columns) 
# count_nseason_nhour
# count
maxspeed_speed_stats_ns_h.rename(columns={'count_nseason_nhour':'count_NSeason_NHour'}, inplace=True)
maxspeed_speed_stats_ns_h.rename(columns={'count':'count_nSeason_hour'}, inplace=True)
speed_stats.rename(columns={'count':'count_season_hour'}, inplace=True)
print(maxspeed_speed_stats_ns_h.columns.intersection(speed_stats.columns))

#%%
common_cols =list(maxspeed_speed_stats_ns_h.columns.intersection(speed_stats.columns))

maxspeed_speed_stats_seasons_h = maxspeed_speed_stats_ns_h.merge(speed_stats, on= common_cols, how='outer')
print(len(maxspeed_speed_stats_ns_nh)) # 23.700 all edges once
print(len(maxspeed_speed_stats_seasons_h)) # 811,480 (up from 203,764) because we have added the seasonal breakdown on top of the hours_of_day breakdown
print(maxspeed_speed_stats_seasons_h['id'].nunique()) # 23,700
maxspeed_speed_stats_seasons_h.head() 


#%% add speed by individuals
# (4) speed_stats_u
print(maxspeed_speed_stats_seasons_h.columns.intersection(speed_stats_u.columns))
#%%
maxspeed_speed_stats_seasons_h.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_ns_h.parquet')
speed_stats_u.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speed_stats_u.parquet')

#%%
#%%
import pandas as pd
maxspeed_speed_stats_seasons_h = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_ns_h.parquet')
speed_stats_u = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speed_stats_u.parquet')


#%% breaks the ram
# speed_stats_u is 78,597,936 long
common_cols =list(maxspeed_speed_stats_seasons_h.columns.intersection(speed_stats_u.columns))


maxspeed_speed_stats_seasons_h_u = maxspeed_speed_stats_seasons_h.merge(speed_stats_u, on= common_cols, how='outer')
#print(len(maxspeed_speed_stats_ns_nh)) # 23,700 all edges once
print(len(maxspeed_speed_stats_seasons_h_u)) # 78,599,128 --> exactly 1,192 more than speed_stats_u - these are the 1,192 edges we do not have trajectory speed data for, but they are in the OSM subset
print(maxspeed_speed_stats_seasons_h_u['id'].nunique()) # 23,700
maxspeed_speed_stats_seasons_h_u.head() 
#%%
maxspeed_speed_stats_seasons_h_u.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_seasons_h_u.parquet')




#%% look at TomTom stats first, to see how they can best be integrated
# should be able to add these later, based on id AND hour_of day
# which is why the 'all' hour of day and season must go








#%% get speed in m/s instead of kmh
#speed_stats_h_s['u_median_speed_ms'] = round(speed_stats_h_s['u_median_speed_kmh'] / 3.6, 2)
#speed_stats_h_s['median_speed_ms'] = round(speed_stats_h_s['median_speed_kmh'] / 3.6, 2)
#speed_stats_ns['ns_median_speed_ms'] = round(speed_stats_ns['ns_median_speed_kmh'] / 3.6, 2)
#%%

#%% must look at TomTom data

#%% are all osmids covered this way? - would be a good fact to list in the paper
# would need to go through the hierachy, but only based on 
# - all users, all seasons, any time of day <-- because only if these are not filled we will look at OMS or TomTom
# - osm with no max speed
# - and TomTom




#%% load tomTom data
# must link TomTom to OSM edges first!
import geopandas as gpd

TTnetwork = gpd.read_file(
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\network.shp"
)

TTnetwork.head()

#%% only interested on stats on the edges of the shortest path

#%% build synthetic traj based on this maxspeed_speed_stats_seasons_h_u PLUS TomTom
# HIERACHRY OF SPEED INFORMATION as follows

# (1) u_median_speed_ms
# (2) median_speed_ms
# (3) ns_median_speed_ms
# (4) ns_nh_median_speed_ms
# (5) TomTom same hour - but ignore season as no seasonal data --> how to I join TomTom this way? simply on id and on hour_of_day?
# (6) 'maxspeed'

#%% final speed column based on median speed availability
# aim: identify road segments that need substitute speed information, either TomTom or OSM
import pandas as pd
maxspeed_speed_stats_seasons_h_u = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_seasons_h_u.parquet')

#%% fill new column based on non-null values from columns of hierachy
cols = [
    "u_median_speed_ms",
    "median_speed_ms",
    "ns_median_speed_ms",
    "ns_nh_median_speed_ms"
]

# final speed from trajectories
maxspeed_speed_stats_seasons_h_u["median_speed_traj_final"] = (
    maxspeed_speed_stats_seasons_h_u[cols].bfill(axis=1).iloc[:, 0]
)

# source column: which column gave the value
src = maxspeed_speed_stats_seasons_h_u[cols].notna().idxmax(axis=1)

# rows where all values are NaN → set source to NaN
all_nan_mask = maxspeed_speed_stats_seasons_h_u[cols].isna().all(axis=1)
src[all_nan_mask] = pd.NA

maxspeed_speed_stats_seasons_h_u["final_median_speed_source"] = src



#%%
maxspeed_speed_stats_seasons_h_u["final_median_speed_source"].value_counts(dropna=False)


#%% uses too much ram
#maxspeed_speed_stats_seasons_h_u.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_seasons_h_u_source.parquet')



#%% look at the edges with no speed data from trajectories
edges_noSpeed = maxspeed_speed_stats_seasons_h_u[maxspeed_speed_stats_seasons_h_u["final_median_speed_source"].isna()]
print(len(edges_noSpeed))
print(edges_noSpeed.id.nunique()) # 1192

#%% assign these to the TomTom network to get more counts
import geopandas as gpd
from shapely import wkb

# example: convert a bytes column to geometry
edges_noSpeed["geometry_parsed"] = edges_noSpeed["geometry"].apply(
    lambda x: wkb.loads(x) if isinstance(x, (bytes, bytearray)) else None
)

# create GeoDataFrame
edges_noSpeed = gpd.GeoDataFrame(edges_noSpeed, geometry="geometry_parsed", crs="EPSG:4326")


#%%
#edges_noSpeed.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/edges_noSpeed.parquet')
#edges_noSpeed.to_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\edges_noSpeed.gpkg", layer="edges_noSpeed", driver="GPKG")

edges_noSpeed.to_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\edges_noSpeed.shp")



#%% open TomTom data
import geopandas as gpd
TomTom_missingedges = gpd.read_file(r'e:\paper2\Data\TomTom_osmid_shortestpathwnospeed.gpkg')
TomTom_missingedges.head()
#%% now add data to the TomTom network
import pandas as pd 

files = [
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\akl_0_7_00-8_00_0.dbf",
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\akl_0_8_00-9_00_1.dbf",
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\akl_0_12_00-13_00_2.dbf",
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\akl_0_16_00-17_00_3.dbf",
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\akl_0_17_00-18_00_4.dbf",
    r"d:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile\akl_0_20_00-21_00_5.dbf",
]

dfs = [gpd.read_file(f) for f in files]


#%%
TomTom_all = dfs[0]

for df in dfs[1:]:
    id_col = [c for c in df.columns if c.endswith("_Id")][0]
    TomTom_all = TomTom_all.merge(df, left_on=TomTom_all.columns[0], right_on=id_col, how='outer')
    
    # drop redundant Id column after merge
    if id_col != TomTom_all.columns[0]:
        TomTom_all.drop(columns=id_col, inplace=True)
TomTom_all.head()


#%% link prefixes to times
for i in range(0, len(dfs)):
    print(dfs[i].columns)
    # akl_0_7_00-8_00_0     BS
    # akl_0_8_00-9_00_1     CS2
    # akl_0_12_00-13_00_2   CS3 
    # akl_0_16_00-17_00_3   CS4 
    # akl_0_17_00-18_00_4   CS5
    # akl_0_20_00-21_00_5   CS6



#%%
prefix_map = {
    "BS_": "TT0708_",
    "CS2_": "TT0809_",
    "CS3_": "TT1213_",
    "CS4_": "TT1617_",
    "CS5_": "TT1718_",
    "CS6_": "TT2021_",
}

for old, new in prefix_map.items():
    TomTom_all.rename(
        columns={c: c.replace(old, new) for c in TomTom_all.columns if c.startswith(old)},
        inplace=True
    )

TomTom_all.columns
#%%
#Id is the variable used for linking
#MedSp - The median speed for this time period (kph)
#Hits - The number of measurements used for calculation
#TomTom_medspeed_aug = TomTom_all[['TT0708_Id', 'TT0708_MedSp', 'TT0708_Hits']]
cols = [c for c in TomTom_all.columns 
        if any(c.endswith(suffix) for suffix in ["_Id", "_MedSp", "_Hits"])
        and c.startswith("TT")]

TomTom_medspeed_aug = TomTom_all[cols].copy()
TomTom_medspeed_aug.head()
#%%
TomTom_medspeed_aug.rename(columns={"TT0708_Id": "TT_Id"}, inplace=True)


#%% join this to the 'edges'
print(len(TomTom_missingedges)) # 86
print(len(TomTom_medspeed_aug)) # 65,313
TomTom_missingedges_medspeed = TomTom_missingedges.merge(TomTom_medspeed_aug, left_on = "Id", right_on='TT_Id', how='left')
print(len(TomTom_missingedges_medspeed)) # 86
print(TomTom_missingedges_medspeed.Id.nunique()) # 86
print(TomTom_missingedges_medspeed.osm_id.nunique()) # 75 --> some osmids have been assigned multiple TomTom counts
TomTom_missingedges_medspeed.head() 



#%% now we have osm_id and TomTom counts, but some osmids have been assigned multiple TomTom counts
TomTom_missingedges_medspeed["osm_id"].value_counts()[lambda x: x > 1] # 8 osmids have 2 to 3 TomTom ids assigned to them
# they are different ids, i.e., different segments, would I be right to sum them?
# no becuase it's speed, not counts
# could chose one of them randomly or the longer one - but length doesn't equal matching length with osm segment
# or take the median of the two?
# decideded to take the bigger median speed


#%%
pd.set_option('display.max_columns', None)
TomTom_missingedges_medspeed[TomTom_missingedges_medspeed.duplicated(subset="osm_id", keep=False)].head()

#%% keep the osm_id assigned that has the highest median speed in the TomTom sample
# sort descending by TT0708_MedSp so highest comes first
TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.sort_values('TT0708_MedSp', ascending=False)
# drop duplicates based on osm_id, keeping the first (highest TT0708_MedSp)
TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.drop_duplicates(subset='osm_id', keep='first')
print(TomTom_missingedges_medspeed.Id.nunique()) # 75
print(TomTom_missingedges_medspeed.osm_id.nunique()) # 75, no more duplicate osm ids


#%% TomTom media speed is in km/h, need it to be in m/s 
TomTom_missingedges_medspeed.columns


#%% finalise final speed column, i.e., fill na's with TomTom if possible, otherwise osm speed limit
medsp_cols = [c for c in TomTom_missingedges_medspeed.columns if c.endswith('_MedSp')] # all MedSp columns
TomTom_missingedges_medspeed[medsp_cols] = TomTom_missingedges_medspeed[medsp_cols] / 3.6 # Convert km/h → m/s
#%% round the median speed to 1 decimal
TomTom_missingedges_medspeed[medsp_cols] = TomTom_missingedges_medspeed[medsp_cols].round(1)

#%% drop unneded columns
TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.drop(columns=['Id', 'Segment Id', 'NewSegId', 'Length', 'FRC', 'geometry', 'TT_Id'])
#%%
TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.rename(
    columns={
        "SpeedLimit": "TT_SpeedLimit",
        "StreetName": "TT_StreetName"
    }
)

TomTom_missingedges_medspeed.head()


#%% add season ans time of day
TomTom_missingedges_medspeed['season'] = 'winter'

#%% tomtom times of day are not the same as my Uber aggregation, must find median on median depending on time of day
# for 07 to 08 to 09
# and 16 to 17 to 18

# weigthed median, as hits are known
import numpy as np

def weighted_median_row(row, med_cols, count_cols):
    """
    Compute weighted median for a single row across multiple median columns.

    Parameters:
        row: pandas Series (the row)
        med_cols: list of column names with medians
        count_cols: list of column names with counts/hits

    Returns:
        float: weighted median
    """
    values = []
    for med_col, count_col in zip(med_cols, count_cols):
        n = row[count_col]
        if n > 0 and not np.isnan(row[med_col]):
            values.extend([row[med_col]] * int(n))
    if len(values) == 0:
        return np.nan
    return np.median(values)


TomTom_missingedges_medspeed['TT0709_MedSp'] = TomTom_missingedges_medspeed.apply(weighted_median_row, axis=1, args=(['TT0708_MedSp', 'TT0809_MedSp'], ['TT0708_Hits', 'TT0809_Hits']))
TomTom_missingedges_medspeed['TT1618_MedSp'] = TomTom_missingedges_medspeed.apply(weighted_median_row, axis=1, args=(['TT1617_MedSp', 'TT1718_MedSp'], ['TT1617_Hits', 'TT1718_Hits']))

TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.drop(columns=['TT0708_MedSp', 'TT0809_MedSp', 'TT1617_MedSp', 'TT1718_MedSp'])

TomTom_missingedges_medspeed.head()

#%% restructure the df
TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.drop(columns=['TT0708_MedSp', 'TT0809_MedSp', 'TT1617_MedSp', 'TT1718_MedSp'])

#%%
hits_cols = [c for c in TomTom_missingedges_medspeed.columns if c.endswith('_Hits')]
TomTom_missingedges_medspeed = TomTom_missingedges_medspeed.drop(columns=hits_cols)

#%%
medsp_cols = [c for c in TomTom_missingedges_medspeed.columns if c.endswith('_MedSp')]
# Keep all other columns except the MedSp columns
id_vars = [c for c in TomTom_missingedges_medspeed.columns if c not in medsp_cols]


TomTom_missingedges_medspeed_long = TomTom_missingedges_medspeed.melt(
    id_vars=id_vars,
    value_vars=medsp_cols,
    var_name='hour_of_day',  # temporary name for the column containing the original column name
    value_name='TT_MedSp'
)

TomTom_missingedges_medspeed_long


#%% update hour_of_day column
hour_map = {
    'TT0709_MedSp': '07 to 09',
    'TT1213_MedSp': '12 to 13',
    'TT1618_MedSp': '16 to 18',
    'TT2021_MedSp': '20 to 21'
}

TomTom_missingedges_medspeed_long['hour_of_day'] = TomTom_missingedges_medspeed_long['hour_of_day'].map(hour_map)
TomTom_missingedges_medspeed_long.head()


#%% export TomTom
TomTom_missingedges_medspeed_long.rename(columns={"osm_id": "id"}, inplace=True)
TomTom_missingedges_medspeed_long.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/TomTom_edgesShortestPathNoData_TomTomMedSpeed.parquet')



#%%
#################
#%% running out of ram for merge, must reduce df size
maxspeed_speed_stats_seasons_h_u.columns
# could add TomTom before user based speeds, might be less RAM intense



#%% seepdlookup, does not need geometry or u anc v
cols_to_drop = ['geometry', 'u', 'v', 'name', 'length', 'ns_nh_min_speed_ms', 'ns_nh_mean_speed_ms', 'ns_nh_max_speed_ms', 'ns_nh_std_speed_ms',
       'count_NSeason_NHour', 'hour_of_day_nh', 'nseason', 'ns_min_speed_ms', 'ns_mean_speed_ms', 'ns_max_speed_ms', 'ns_std_speed_ms', 
       'count_nSeason_hour', 'min_speed_ms', 'mean_speed_ms', 'max_speed_ms', 'std_speed_ms', 'count_season_hour', 'u_min_speed_ms',
       'u_mean_speed_ms', 'u_max_speed_ms', 'u_std_speed_ms', 'u_count']

maxspeed_speed_stats_seasons_h_u = maxspeed_speed_stats_seasons_h_u.drop(columns=cols_to_drop)

#%%
import gc
gc.collect()

#%%
maxspeed_speed_stats_seasons_h_u.head()
#%%
maxspeed_speed_stats_seasons_h_u.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_seasons_h_u_ram_reduced.parquet')

#%% add TomTom data to traj data
import pandas as pd
TomTom_missingedges_medspeed_long = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/TomTom_edgesShortestPathNoData_TomTomMedSpeed.parquet')
TomTom_missingedges_medspeed_long.head()

#%%
print(maxspeed_speed_stats_seasons_h_u[['id', 'season', 'hour_of_day']].dtypes) # hour of day is category
print(TomTom_missingedges_medspeed_long[['id', 'season', 'hour_of_day']].dtypes) # hour of day is object

#%%
#maxspeed_speed_stats_seasons_h_u['season'] = maxspeed_speed_stats_seasons_h_u['season'].astype('category')
#TomTom_missingedges_medspeed_long['season'] = TomTom_missingedges_medspeed_long['season'].astype('category')
#TomTom_missingedges_medspeed_long['hour_of_day'] = TomTom_missingedges_medspeed_long['hour_of_day'].astype('category')
maxspeed_speed_stats_seasons_h_u['season'] = maxspeed_speed_stats_seasons_h_u['season'].astype('str')
TomTom_missingedges_medspeed_long['season'] = TomTom_missingedges_medspeed_long['season'].astype('str')
maxspeed_speed_stats_seasons_h_u['hour_of_day'] = maxspeed_speed_stats_seasons_h_u['hour_of_day'].astype('str')
TomTom_missingedges_medspeed_long['hour_of_day'] = TomTom_missingedges_medspeed_long['hour_of_day'].astype('str')

print(maxspeed_speed_stats_seasons_h_u[['id', 'season', 'hour_of_day']].dtypes) # hour of day is category
print(TomTom_missingedges_medspeed_long[['id', 'season', 'hour_of_day']].dtypes) # hour of day is object

# str or category, same merge problem with TomTom speeds being nan after the merge

#%% check the actual values
print(maxspeed_speed_stats_seasons_h_u['season'].unique())
print(TomTom_missingedges_medspeed_long['season'].unique())

print(maxspeed_speed_stats_seasons_h_u['hour_of_day'].unique())
print(TomTom_missingedges_medspeed_long['hour_of_day'].unique())

#%% clean values
import numpy as np

maxspeed_speed_stats_seasons_h_u['hour_of_day'] = np.where(
    maxspeed_speed_stats_seasons_h_u['hour_of_day'] == '00nan',
     np.nan,
    maxspeed_speed_stats_seasons_h_u['hour_of_day']
)


TomTom_missingedges_medspeed_long['hour_of_day'] = np.where(
    TomTom_missingedges_medspeed_long['hour_of_day'] == '07 to 09',
    '7 to 9',
    TomTom_missingedges_medspeed_long['hour_of_day']
)


print(maxspeed_speed_stats_seasons_h_u['hour_of_day'].unique())
print(TomTom_missingedges_medspeed_long['hour_of_day'].unique())

#%%
import gc
gc.collect()

#%% replace None string
print(maxspeed_speed_stats_seasons_h_u.season.unique())

maxspeed_speed_stats_seasons_h_u['season'] = np.where(
    maxspeed_speed_stats_seasons_h_u['season'] == 'None',
     np.nan,
    maxspeed_speed_stats_seasons_h_u['season']
)

maxspeed_speed_stats_seasons_h_u.season.unique()
#%%
maxspeed_speed_stats_seasons_h_u.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_seasons_h_u_ForMerge.parquet')
TomTom_missingedges_medspeed_long.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/TomTom_edgesShortestPathNoData_TomTomMedSpeed_ForMerge.parquet')
#%%
import pandas as pd
maxspeed_speed_stats_seasons_h_u = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/maxspeed_speed_stats_seasons_h_u_ForMerge.parquet')
TomTom_missingedges_medspeed_long = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/TomTom_edgesShortestPathNoData_TomTomMedSpeed_ForMerge.parquet')



#%% manually look for matches
#TT_osmids = TomTom_missingedges_medspeed_long.id.unique()
#t_speeds_osmids = maxspeed_speed_stats_seasons_h_u[maxspeed_speed_stats_seasons_h_u['id'].isin(TT_osmids)]
#t_speeds_osmids

#%% now look at winter
#t_speeds_osmids.hour_of_day.notna().any()# this is the problem, all hour_of day are na
# and all the season say none
#%% look at this in excel, only 75 rows
t#_speeds_osmids.to_csv(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\debugging\t_speeds_osmids_debug.csv", index=False)

#%%
#print(len(TomTom_missingedges_medspeed_long)) # 300 records, for
#TomTom_missingedges_medspeed_long.id.nunique() # for 75 road segments

#%%
TomTom_missingedges_medspeed_long.to_csv(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\debugging\TomTom_missingedges_medspeed_long_debug.csv", index=False)
#%%
#TomTom_missingedges_medspeed_long['id'].value_counts().unique() # all edges have at speed data for all four time periods (its TomTom, was to be expected)

#%% only joining TomTom data for edges with no trajectory data
# i.e., edges in maxspeed_speed_stats_seasons_h_u that match the osm id in TomTom_missingedges_medspeed_long do not have season or hour of day values
# i.e., cannot be matched on season or hour of day
# also have multiple entries per edge, one for each of the available time columns

# would it be easiest to remove these rows from the df and then append the ones from TomTom??
#speedlookup = maxspeed_speed_stats_seasons_h_u.merge(TomTom_missingedges_medspeed_long, on='id', how='left')

#%% now i have _y for season and hour of the day though.
# fill the missing _x with the ones from _y and delete _y
#speedlookup['season_x'] = speedlookup['season_x'].fillna(speedlookup['season_y'])
#speedlookup['hour_of_day_x'] = speedlookup['hour_of_day_x'].fillna(speedlookup['hour_of_day_y'])
#speedlookup = speedlookup.rename(columns={'season_x': 'season', 'hour_of_day_x': 'hour_of_day'})

#speedlookup = speedlookup.drop(columns=['season_y', 'hour_of_day_y'])

#%% logical error somewhere
#%% join based on osm id, season, and hour of day
#speeds = maxspeed_speed_stats_seasons_h_u.merge(TomTom_missingedges_medspeed_long, on = ['id', 'season', 'hour_of_day'], how= 'left')
#speeds = maxspeed_speed_stats_seasons_h_u.merge(TomTom_missingedges_medspeed_long, on = ['id', 'hour_of_day'], how= 'left') # ignoring seasons = more options to join, in theory
#speeds = maxspeed_speed_stats_seasons_h_u.merge(TomTom_missingedges_medspeed_long, on = ['id'], how= 'left') # less strict joining

#speeds.head()
#%%
#speeds[speeds['TT_MedSp'].notna()] # all na, meaning no rows matched on the keys
# not na is only merged based on id, ignoriging season and hour of day
# missing osm ids are missing
# have no other info than maxpseed
# i.e., are nan for season and hour of day, just like for any speed value from the trajectories 

#%% shouldn't fill them all with winter, because how would we look up maxspeed for the ones where we dont have data? i.e., not in winter
# append would be smooother - keeps the nan ones to fill with maxspeed when no season is given
# but adds winter and hours of day for available TomTom data

# concat works because we are only adding info on edges that have no other data
# and want to keep track of the ones that have no data
speedlookup_v2 = pd.concat([maxspeed_speed_stats_seasons_h_u, TomTom_missingedges_medspeed_long], ignore_index=True)

print(len(maxspeed_speed_stats_seasons_h_u))                        # 78,599,128
print(len(TomTom_missingedges_medspeed_long))                       # 300
print(len(speedlookup_v2))                                          # 78,599,428
print(len(speedlookup_v2)-len(maxspeed_speed_stats_seasons_h_u))    # 300, worked as expected

speedlookup_v2.head()

#%% ran out of ram
import gc
gc.collect()

speedlookup_v2.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speedlookup.parquet')
#%%
import pandas as pd
speedlookup_v2 = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speedlookup.parquet')


#%% also fill missing maxpseed
# does only work for the appended ones, not for the ones that i purposefully left empty for season
# Coerce errors to NaN (non-numeric strings become NaN)
speedlookup_v2['maxspeed'] = pd.to_numeric(speedlookup_v2['maxspeed'], errors='coerce')

speedlookup_v2['maxspeed'] = speedlookup_v2['maxspeed'].fillna(speedlookup_v2['TT_SpeedLimit'])

# fill missing maxspeed per id with the maximum value for that id
speedlookup_v2['maxspeed'] = speedlookup_v2.groupby('id')['maxspeed'].transform(
    lambda x: x.fillna(x.max())
)

#%%
#TT_osmids = TomTom_missingedges_medspeed_long.id.unique()
TT_osmids = [
40705822, 82020275, 330316139, 378990833, 378992966, 379038045, 505457826, 
605685491, 615621294, 615621295, 621322226, 626769586, 626769593, 626988070, 
628120396, 628342510, 662019542, 662280550, 663454432, 663484559, 664094629, 
665049601, 665061832, 665092587, 665092592, 665349113, 681808687, 814617493, 
817739974, 818610361, 856697554, 885468337, 885468338, 885468340, 950225822, 
951678088, 997016215, 1013412771, 1050981205, 1063124550, 1063124561, 
1069510323, 1088759950, 1102477053, 1122826622, 1125528432, 1125534274, 
1125534279, 1125536952, 1126922477, 1126922484, 1162801728, 1174206215, 
1206332870, 1208210995, 1208210996, 1214711844, 1237730272, 1239010664, 
1268561748, 1272685663, 1272685668, 1303656372, 1357683410, 1363187362, 
1367648230, 1370432364, 1370439363, 1370439565, 1370439570, 1370446790, 
1383244678, 1387272751, 1390688983, 1395095217
]

t_speeds_osmids = speedlookup_v2[speedlookup_v2['id'].isin(TT_osmids)]
t_speeds_osmids
#%%
t_speeds_osmids.to_csv(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\debugging\t_speeds_osmids_debug2.csv", index=False)
# all maxspeed are filled
# have the winter speeds from TomTom, and still the missing ones for the other seasons

#%%
speedlookup_v2.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speedlookup_v2.parquet')

#%%
speedlookup_v2 = pd.read_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speedlookup_v2.parquet')


#%% fill nans in median_speed_traj_final with TomTom if possible, otherwise maxspeed
#speedlookup_v2[speedlookup_v2['median_speed_traj_final'].isna()].to_csv(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\debugging\speedlookup_v2_nafinal.csv", index=False)

# still a lot of edges that do not have speed data from TomTom? 
#%%
print(len(speedlookup_v2[speedlookup_v2['median_speed_traj_final'].isna()])) # 1,492
speedlookup_v2[speedlookup_v2['median_speed_traj_final'].isna()].id.nunique() # 1,192 # 300 different

#%% maxspeed must be in m/s before filling median_speed_traj_final
# Convert 'speed_kmh' to 'speed_ms' in m/s, rounded to 1 decimal
speedlookup_v2['maxspeed'] = (speedlookup_v2['maxspeed'] / 3.6).round(1)


#%% fill final speed column
#speedlookup_v2['median_speed_traj_final'] = speedlookup_v2['median_speed_traj_final'].fillna(speedlookup_v2['TT_MedSp'])
#speedlookup_v2['median_speed_traj_final'] = speedlookup_v2['median_speed_traj_final'].fillna(speedlookup_v2['maxspeed'])


import numpy as np

# Keep track of which rows were originally NaN
was_na = speedlookup_v2['median_speed_traj_final'].isna()

# Fill median_speed_traj_final step by step
speedlookup_v2['median_speed_traj_final'] = speedlookup_v2['median_speed_traj_final'].fillna(speedlookup_v2['TT_MedSp'])
speedlookup_v2['median_speed_traj_final'] = speedlookup_v2['median_speed_traj_final'].fillna(speedlookup_v2['maxspeed'])

# Create the source column, only for rows that were originally NaN
speedlookup_v2.loc[was_na, 'final_median_speed_source'] = np.select(
    [
        speedlookup_v2.loc[was_na, 'TT_MedSp'].notna(),
        speedlookup_v2.loc[was_na, 'maxspeed'].notna()
    ],
    [
        'TT_MedSp',
        'maxspeed'
    ],
    default=None  # instead of np.nan
)





#%%
#speedlookup_v2[speedlookup_v2['median_speed_traj_final'].isna()] # still na - the ones that do not have a maxspeed
#%%
#speedlookup_v2[speedlookup_v2['median_speed_traj_final'].isna()].maxspeed.notna().any()


#%% final check in excel
s_osmid = ids = [4279302, 4279709, 4290868, 7632348, 7634511, 7635171, 7635892, 7637440, 9779541, 23973449,
    24447362, 24447366, 24447537, 24457498, 24490907, 24514937, 26154970, 26663328, 26663962, 26663974,
    27376527, 28240183, 28316780, 28887948, 29916187, 30925256, 31362310, 31363070, 31525295, 32076880,
    32078225, 32866047, 33104973, 35131707, 35463461, 35803568, 35837871, 37124544, 37446335, 39212523,
    39375828, 40705822, 40725463, 40805970, 43096418, 44632475, 44632671, 44633407, 44674201, 45098416,
    47472787, 47472827, 48143968, 48268428, 48268435, 48381182, 48436719, 48488429, 54499692, 61382025,
    61382036, 61382931, 61386014, 61600940, 62062704, 62064691, 62252542, 67329655, 67329677, 69975452,
    69975454, 69975460, 70842334, 70845034, 71299328, 72215967, 72526590, 73175913, 74866485, 74879530,
    75032036, 82020275, 82021861, 84277962, 84277967, 85796776, 86831671, 86978791, 88615906, 89157619,
    91650333, 91652132, 98115353, 98115354, 98115355, 98935639, 105372419, 105682442, 109496015, 109496016,
    114502425, 114533396, 115570524, 116424976, 116923463, 117760729, 117903495, 119008644, 120740665,
    120759816, 120760806, 122207165, 128366990, 135350073, 135726069, 144681254, 145516706, 145526759,
    145526760, 146433990, 146433992, 146433993, 146433996, 146434041, 146434049, 147395349, 147395350,
    147395352, 147395356, 147395357, 147603905, 147603912, 147615264, 147842501, 149634603, 150278913,
    150279312, 151700265, 153473591, 153473606, 153700341, 159428360, 163898145, 163899694, 170798662,
    177783689, 180074611, 190167474, 190167475, 190167482, 202936096, 202936097, 203679930, 217104458,
    234868095, 253536889, 253536892, 253536894, 253536895, 253536897, 253763170, 253763172, 253763174,
    253763176, 261967622, 262333959, 263443330, 263443331, 263608410, 263743697, 264244759, 272713604,
    272713607, 282602897, 282602898, 282602899, 282602904, 285828663, 291855485, 291855487, 291855488,
    293815585, 294092053, 294097261, 301620222, 304450772, 306447793, 307368140, 307368143, 307522073,
    309127907, 310435839, 310435840, 310435843, 311356960, 312527613, 316898543, 319063145, 319368477,
    321083805, 321093377, 324621495, 324623024, 328326871, 330316139, 330316141, 330884616, 337782216,
    339310389, 342470389, 342470461, 348839824, 353564206, 353564213, 353564214, 353564295, 353564303,
    353564338, 356910450, 363290652, 373810406, 373848770, 374246407, 378990833, 378992966, 379038045,
    394850491, 408850269, 427744994, 429260611, 432529584, 432529585, 448093808, 448093819, 450181301,
    450181302, 460144536, 460144537, 460275114, 460496829, 461267804, 465570495, 480591495, 494793116,
    505247356, 505457826, 506988917, 507895908, 520460423, 523420154, 547222281, 549102221, 579053825,
    579362193, 579629337, 597045909, 597085571, 597506680, 597506682, 597506691, 597508114, 598156957,
    598156959, 598206502, 598209224, 598211515, 598969036, 598987395, 598987424, 598990379, 599027699,
    599036006, 599036012, 599067531, 599461082, 600410814, 600878503, 601801007, 601827618, 602213866,
    602213867, 602213868, 602213875, 602213899, 602242031, 602261741, 602670384, 602670389, 602674516,
    602674926, 602674931, 602674935, 602674938, 602674943, 602674948, 602674952, 603108193, 603126817,
    603131827, 603131829, 603131831, 603144022, 603460166, 603460211, 603468304, 604315465, 604316207,
    604385439, 604385456, 604387183, 604387184, 604408767, 604410290, 604696881, 604698502, 605332539,
    605343226, 605343276, 605354881, 605367114, 605367116, 605367121, 605384649, 605385206, 605392217,
    605392218, 605410379, 605410383, 605410422, 605666961, 605685491, 605685521, 605686888, 611794693,
    613888255, 615621294, 615627964, 615633075, 617288959, 617651221, 619215036, 620726737, 621322226,
    621522961, 622800408, 623073031, 623576739, 623580294, 623584940, 624134355, 624534624, 624791931,
    624882631, 625021289, 625155324, 625367486, 625369492, 626467153, 626769586, 626769593, 626970853,
    626988070, 627205137, 627814202, 627818833, 627818836, 628120396, 628342510, 629192799, 629192800,
    629348365, 629437874, 630152397, 632248940, 632248949, 632329270, 632329272, 632646955, 633140671,
    633140673, 633144270, 633144277, 633416972, 634058897, 634058900, 635405179, 635762811, 636036467,
    636098179, 637579370, 637965897, 639176437, 639345313, 639651337, 639851645, 649815071, 651380493,
    653239124, 653259894, 655138158, 655152993, 661117596, 661363014, 661665431, 661678135, 661685229,
    662019542, 662023782, 662280550, 662336655, 662336656, 663091324, 663091327, 663134747, 663208832,
    663440497, 663443341, 663454432, 663454445, 663484559, 663510610, 663520191, 663680504, 663746775,
    663746781, 663746788, 663749863, 664094629, 664390500, 664989399, 664999973, 665011314, 665026978,
    665030731, 665049601, 665049623, 665061832, 665063031, 665092587, 665092592, 665240695, 665248205,
    665250355, 665252494, 665262568, 665265100, 665265104, 665291539, 665291540, 665321385, 665328493,
    665341508, 665341511, 665349113, 665501685, 665501687, 666031453, 666031454, 666031455, 666048655,
    666048657, 666048658, 666079608, 666845221, 667687265, 669689409, 669716330, 670198306, 670684504,
    671463797, 671779145, 671786287, 671809036, 671823857, 671984197, 672001654, 672001667, 672001673,
    672001679, 675668816, 676221407, 676247220, 676726845, 681793170, 681795249, 681808687, 682360092,
    684818421, 684909992, 684909995, 684909996, 684909997, 684909999, 688520137, 688525356, 688545458,
    688549537, 689021400, 689021401, 689400677, 690068796, 690068798, 690068804, 690068806, 690068818,
    690071442, 690071444, 690071446, 693662240, 693662241, 700486938, 700486939, 700486940, 700615422,
    700615426, 700615434, 700615438, 700615440, 700615648, 700616146, 704112457, 705364917, 705617959,
    709999930, 710853731, 721048298, 722827538, 724435582, 724435583, 725720794, 729295172, 730991749,
    732506359, 733440600, 733453575, 733453583, 734284619, 737761052, 740629479, 741946732, 742120603,
    742790538, 744191017, 746034954, 746487019, 747431505, 749703192, 750317362, 753100675, 755605620,
    755605626, 755605636, 755605640, 760846147, 761120723, 763522026, 764306547, 765314797, 765314798,
    765314825, 765314826, 765320877, 766799929, 770173480, 777610137, 781164343, 794615950, 798170388,
    802301640, 810751073, 812399723, 812446373, 813507890, 813515211, 814134120, 814201664, 814582863,
    814617493, 814848652, 814853142, 814855481, 814920006, 817739974, 818610361, 819024001, 819405116,
    819996793, 821325944, 821353926, 822070448, 822119381, 822135109, 822373542, 827266678, 830631751,
    831644640, 831654280, 831767119, 832179355, 832210642, 833430787, 833430792, 833523305, 833686490,
    833862089, 836222802, 837275645, 840886719, 840886753, 842901212, 842931946, 843498811, 843850512,
    844874697, 845904549, 846618634, 849128778, 849672689, 853227499, 853517978, 855008290, 856697554,
    859494559, 864527488, 865280451, 865799671, 867633563, 874932411, 875431312, 881216462, 883754427,
    885468337, 885468338, 885468340, 885468358, 886342400, 887675802, 888549786, 890541196, 894434039,
    900619129, 901118530, 903697376, 905643379, 905993699, 907514489, 907996408, 908547660, 909925790,
    909929753, 910276745, 910635349, 911023677, 911026361, 911422078, 911680485, 912218882, 912963147,
    913318696, 914964951, 921924483, 923235395, 927593139, 928127972, 929439471, 930040247, 935281727,
    936163441, 949229484, 949984699, 950225822, 951678088, 951682003, 952559708, 954190272, 956163352,
    959726286, 965851438, 972973848, 974169209, 975107531, 980471422, 984651141, 991579435, 993404882,
    994836560, 995883334, 997016214, 997798612, 998699555, 1004609293, 1004614326, 1004614402, 1004856220,
    1005065680, 1006892177, 1009234715, 1009529801, 1013411076, 1018145609, 1018979948, 1020235916, 1021603485,
    1023511884, 1023954860, 1025138797, 1029533351, 1033367439, 1034703364, 1038584403, 1039455461, 1040094868,
    1040439593, 1040667914, 1040698723, 1040963749, 1041821923, 1042804682, 1050163916, 1050229764, 1050981205,
    1051174850, 1052011842, 1052187065, 1052359043, 1052560368, 1053908639, 1053919102, 1054952877, 1056541183,
    1058774965, 1061898752, 1062610038, 1063124550, 1063133174]


s_speedlookup = speedlookup_v2[speedlookup_v2['id'].isin(s_osmid)]
s_speedlookup.to_csv(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\debugging\s_speedlookup.csv", index=False)
#%%
speedlookup_v2.to_parquet(r'E:\paper2\Data\shortestpath_output\speed_lookup/speedlookup_final.parquet')
#%%
speedlookup_v2['final_median_speed_source'].value_counts(dropna=False)


#%%
#################


#%% look at the geometry of the shortest path, must be LineString
clkd_shortestpath.geom_type.value_counts()
# 93 MultiLinestring
# 9 GeometryCollection 
# 154,498 Line string 

#%% must lookup original timestamp in odid file
od_pairs = gpd.read_parquet(r'd:\Paper2_shortestpath_osmways\OD_parquets_final\OD.parquet')
print(len(od_pairs)) # 36,069
print(od_pairs.odid.nunique())
# but clkd_shortestpath.odid.nunique() is 30,058 - must have filtered some out at some point.
od_pairs.head() # includes unix_timestamp_origin and unix_timestamp_destination
#%% reduce od_pair columms and join to clked_shortestpath
od_pairs = od_pairs[['odid', 'unix_timestamp_origin', 'unix_timestamp_destination']].copy()
od_pairs.head()

#%%
clkd_shortestpath = clkd_shortestpath.merge(od_pairs, on='odid', how='left')
clkd_shortestpath.head()
#%% check if all odid have a timestamp now
print(clkd_shortestpath.unix_timestamp_origin.isna().any())
print(clkd_shortestpath.unix_timestamp_destination.isna().any())
# False, good

#%%
# must know timestamp of odid to find matching speed in speed lookup
# based on origin timestamp
clkd_shortestpath['datetime_akl'] = (
    pd.to_datetime(clkd_shortestpath['unix_timestamp_origin'], unit='s', utc=True)
      .dt.tz_convert('Pacific/Auckland')
)

# extract hour
clkd_shortestpath['hour'] = clkd_shortestpath['datetime_akl'].dt.hour

# define bins and labels
bins = [0, 7, 9, 12, 13, 16, 18, 20, 21, 24]
labels = [
    "0 to 7",
    "7 to 9",
    "9 to 12",
    "12 to 13",
    "13 to 16",
    "16 to 18",
    "18 to 20",
    "20 to 21",
    "21 to 24"
]

# cut into categories
clkd_shortestpath['hour_of_day'] = pd.cut(
    clkd_shortestpath['hour'],
    bins=bins,
    labels=labels,
    right=False,   # include left edge, exclude right (so 7:00 → 07–09)
    include_lowest=True
)

clkd_shortestpath.head()

#%% and season
clkd_shortestpath["season"] = clkd_shortestpath["datetime_akl"].apply(get_season)
clkd_shortestpath.head()
#%% rename osmid column
clkd_shortestpath = clkd_shortestpath.rename(columns={'id': 'osm_id'})

#%% calculate length of way segment
clkd_shortestpath.to_crs(2193, inplace=True)
print(clkd_shortestpath.crs)
clkd_shortestpath['length_m'] = clkd_shortestpath.geometry.length
clkd_shortestpath.head()  # length_m, calculated here, is different to length from OSRM. work with length_m

#%% have maxspeed in ms
clkd_shortestpath['maxspeed_ms'] = (clkd_shortestpath['maxspeed'].astype(float) / 3.6).round(2)
clkd_shortestpath.head()


#%% export updated shortest path
clkd_shortestpath.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final/shortestpath_osmways_output_final_timestampsFixed.parquet")

#%%
clkd_shortestpath = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final/shortestpath_osmways_output_final_timestampsFixed.parquet")





#%% look at one shortest path
example_odid = clkd_shortestpath.head(15).odid.unique()
print(example_odid)
#example_shortestpath = clkd_shortestpath[clkd_shortestpath['odid']== '22_1037_20191215_ca1785cf9ad0d2b30f7ce72c2aaf45ef95001515_3049']
example_shortestpath = clkd_shortestpath[clkd_shortestpath['odid'].isin(example_odid)]


print(example_shortestpath.odid.nunique()) #5 different odid
example_shortestpath.odid.value_counts() # number of segments per odid


#%% run on all shortest paths
print(clkd_shortestpath.odid.nunique())
example_shortestpath = clkd_shortestpath.copy() # 30,058 shortest paths to process


#%% FILL GAPS IN TRAJECTORIES (introduced by cloaking)
# (1) add points on shortest path - distance based on speed
# add synthetic points based on shortest path geometry and speed info

from shapely.geometry import LineString
if ~example_shortestpath.geometry.apply(lambda g: isinstance(g, LineString)).any():
    print("MUST check geometry, not every edge is a  LineString")


#%% get speed infor for each osm_id, uid and hour/season
speed_stats_h_s_red = speed_stats_h_s[['uid', 'season', 'osm_id', 'hour_of_day', 'u_median_speed_ms', 'u_count', 'median_speed_ms', 'count_seasons', 'ns_median_speed_ms', 'count_nseason']].copy()
example_shortestpath_speed = example_shortestpath.merge(speed_stats_h_s_red, on = ['uid', 'osm_id', 'hour_of_day', 'season'], how= 'left')
example_shortestpath_speed 


# only two osm ways have a median speed by user and hour and season
# only one osm way does not have a median speed value based on all users at this hour and season
#%% look at speed data, available for each osm way?
cols = ['u_median_speed_ms', 'median_speed_ms', 'ns_median_speed_ms', 'maxspeed_ms']
example_shortestpath_speed['speed_data'] = example_shortestpath_speed[cols].notna().any(axis=1)

#%% add info on speed source
import numpy as np
example_shortestpath_speed['speed_source'] = np.where(
    example_shortestpath_speed['u_median_speed_ms'].notna(), 'user',
    np.where(
        example_shortestpath_speed['median_speed_ms'].notna(), 'all users',
        np.where(
            example_shortestpath_speed['ns_median_speed_ms'].notna(), 'all users, all seasons',
            np.where(
                example_shortestpath_speed['maxspeed_ms'].notna(), 'max speed',
                'MISSING'
            )
        )
    )
)

example_shortestpath_speed




#%% final speed column
cols_priority = ['u_median_speed_ms', 'median_speed_ms', 'ns_median_speed_ms', 'maxspeed_ms']
# copy first non-NaN value in priority order
example_shortestpath_speed['final_speed_ms'] = example_shortestpath_speed[cols_priority].bfill(axis=1).iloc[:, 0]
example_shortestpath_speed # now we have one gdf with the line geometry and speed info 


#%% is speed data vailable for all osm ways?
print((~example_shortestpath_speed['speed_data']).any()) # expect False, want all to be True
# False, i.e., all ways have a speed assigned, can calculate syn traj

#%% look at the ones that have False values
missing_speed = example_shortestpath_speed[~example_shortestpath_speed['speed_data']].osm_id.unique() # 13,766 rows
print(len(missing_speed)) #2,569


#%% take speed from any hour and season
#%% all users, not taking hour into account either
grouped = nearestw_shortestpath_speed_5to150kmh.groupby(["osm_id"])["speed"]
speed_stats_nsnh = grouped.agg(["min", "median", "mean", "max", "std", "count"]).reset_index()
speed_stats_nsnh = speed_stats_nsnh.round(2)

speed_stats_nsnh = speed_stats_nsnh.rename(columns={
    "min": "nsnh_min_speed_ms",
    "median": "nsnh_median_speed_ms",
    "mean": "nsnh_mean_speed_ms",
    "max": "nsnh_max_speed_ms",
    "std": "nsnh_std_speed_ms"
})

print(speed_stats_nsnh['count'].median()) # 2
print(speed_stats_nsnh.head())

speed_stats_nsnh.rename(columns={'count': 'count_nseasonnh'}, inplace=True)

#%%
speed_stats_nsnh_red = speed_stats_nsnh[['osm_id', 'nsnh_median_speed_ms', 'count_nseasonnh']].copy()
speed_stats_nsnh_red
#%%
speed_stats_nsnh_fill = speed_stats_nsnh_red[speed_stats_nsnh_red['osm_id'].isin(missing_speed)]
print(speed_stats_nsnh_fill.osm_id.nunique()) # 1,274 osm_id have speed data when taking all users at any time of the day into account

#%% still not all ways covered though 
missing_speed_df = example_shortestpath_speed[~example_shortestpath_speed['speed_data']] # 13,766 rows
print(missing_speed_df.osm_id.nunique()) #2,569

# add some speed data
missing_speed_df = missing_speed_df.merge(speed_stats_nsnh_fill, on= ['osm_id'], how='left')
missing_speed_df

#%% replace nan final speed with nsnh_speed
# condition: nsnh_median_speed_ms is not NaN
cond = missing_speed_df['nsnh_median_speed_ms'].notna()

# replace final_speed_ms, speed_data, and speed_source where the condition is True
missing_speed_df.loc[cond, 'final_speed_ms'] = missing_speed_df.loc[cond, 'nsnh_median_speed_ms']
missing_speed_df.loc[cond, 'speed_data'] = True
missing_speed_df.loc[cond, 'speed_source'] = 'all users, all seasons, any time'
missing_speed_df

#%%
missing_speed_df_final = missing_speed_df[~missing_speed_df['speed_data']]
print(len(missing_speed_df_final))
print(missing_speed_df_final.osm_id.nunique()) #1295
#%%
missing_speed_df_final.length_m.median()

#%% drop osm ways with missing speed info from the df
print(len(missing_speed_df))
missing_speed_df = missing_speed_df[missing_speed_df['speed_data']]
print(len(missing_speed_df))
missing_speed_df

#%% add this back to df
print(len(example_shortestpath_speed))
example_shortestpath_speed = example_shortestpath_speed[example_shortestpath_speed['speed_data']]
print(len(example_shortestpath_speed))

example_shortestpath_speed = pd.concat([example_shortestpath_speed, missing_speed_df])
print(len(example_shortestpath_speed))

#%%
example_shortestpath_speed.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final/shortestpath_osmways_output_final_timestampsFixed_speedAvailable.parquet")


#%% (1) add synthetic trajectory points at every second
import numpy as np
import geopandas as gpd
from shapely.geometry import Point

syn_sinterval = 1  # seconds between points

# --- spacing and segment lengths ---
speed_mps = example_shortestpath_speed['final_speed_ms'].values
segment_lengths = example_shortestpath_speed['length_m'].values
spacing = speed_mps * syn_sinterval

# --- compute number of points per segment ---
leftover = 0
num_points = np.zeros(len(example_shortestpath_speed), dtype=int)
for i, seg_len in enumerate(segment_lengths):
    n = max(0, int(np.floor((seg_len - max(0, spacing[i] - leftover)) / spacing[i])))
    num_points[i] = n
    leftover = seg_len - (max(0, spacing[i] - leftover) + (n-1)*spacing[i]) if n > 0 else leftover + seg_len

# --- expand rows ---
rows_expanded = example_shortestpath_speed.loc[example_shortestpath_speed.index.repeat(num_points)].reset_index(drop=True)

# --- compute distances per segment ---
distances_list = []
leftover = 0
example_shortestpath_speed = example_shortestpath_speed.reset_index(drop=True)
for i, row in example_shortestpath_speed.iterrows():
    n = num_points[i]
    if n > 0:
        d = max(0, spacing[i] - leftover) + spacing[i] * np.arange(n)
        distances_list.append(d)
        leftover = row.length_m - d[-1]
distances = np.concatenate(distances_list)

# --- interpolate points along each line (loop per segment, not per point) ---
all_points = []
idx = 0
for i, row in example_shortestpath_speed.iterrows():
    n = num_points[i]
    if n > 0:
        d = distances[idx: idx + n]
        all_points.extend([row.geometry.interpolate(dist) for dist in d])
        idx += n

rows_expanded['geometry'] = all_points

# --- compute times and unix ---
rows_expanded['time_sec_sinceOrigin'] = np.arange(len(rows_expanded)) * syn_sinterval
rows_expanded['unix'] = example_shortestpath_speed['unix_timestamp_origin'].iloc[0] + rows_expanded['time_sec_sinceOrigin']

# --- copy speed and source ---
rows_expanded['speed_mps'] = rows_expanded['final_speed_ms']
rows_expanded['speed_source'] = rows_expanded['speed_source']
rows_expanded['odid'] = rows_expanded['odid']
rows_expanded['uid'] = rows_expanded['uid']

#%%
syn_sinterval = 1  # seconds between points

# compute spacing
speed_mps = example_shortestpath_speed['final_speed_ms'].values
segment_lengths = example_shortestpath_speed['length_m'].values
spacing = speed_mps * syn_sinterval

# compute number of points per segment
num_points = np.floor(segment_lengths / spacing).astype(int)

# expand rows
rows_expanded = example_shortestpath_speed.loc[example_shortestpath_speed.index.repeat(num_points)].reset_index(drop=True)

# distances along each line
distances_list = [np.linspace(0, row.length_m, n, endpoint=False) if n>0 else np.array([]) 
                  for row, n in zip(example_shortestpath_speed.itertuples(), num_points)]
distances = np.concatenate(distances_list)

# interpolate geometry
all_points = []
idx = 0
for row, n in zip(example_shortestpath_speed.itertuples(), num_points):
    if n > 0:
        d = distances[idx: idx + n]
        all_points.extend([row.geometry.interpolate(dist) for dist in d])
        idx += n
rows_expanded['geometry'] = all_points

# times
rows_expanded['time_sec_sinceOrigin'] = np.arange(len(rows_expanded)) * syn_sinterval
rows_expanded['unix'] = example_shortestpath_speed['unix_timestamp_origin'].repeat(num_points).reset_index(drop=True) \
                        + rows_expanded['time_sec_sinceOrigin']

# copy other columns
rows_expanded['speed_mps'] = example_shortestpath_speed['final_speed_ms'].repeat(num_points).reset_index(drop=True)
rows_expanded['speed_source'] = example_shortestpath_speed['speed_source'].repeat(num_points).reset_index(drop=True)
rows_expanded['odid'] = example_shortestpath_speed['odid'].repeat(num_points).reset_index(drop=True)
rows_expanded['uid'] = example_shortestpath_speed['uid'].repeat(num_points).reset_index(drop=True)

# --- create GeoDataFrame ---
syn_points_gdf = gpd.GeoDataFrame(
    rows_expanded[['geometry', 'unix', 'time_sec_sinceOrigin', 'osm_id', 'speed_mps', 'speed_source', 'odid', 'uid']],
    crs=example_shortestpath_speed.crs
)



syn_points_gdf

#%% # --- compute time since origin per odid ---
syn_points_gdf['time_sec_sinceOrigin'] = syn_points_gdf.groupby('odid').cumcount() * syn_sinterval

# --- compute unix timestamp per odid ---
# first get the origin unix per odid
origin_unix = example_shortestpath_speed.set_index('odid')['unix_timestamp_origin'].to_dict()
syn_points_gdf['unix'] = syn_points_gdf['odid'].map(origin_unix) + syn_points_gdf['time_sec_sinceOrigin']


syn_points_gdf


#%% (2) downsample  to show randomness
import random
import pandas as pd

# set your fraction limits
frac_min = 0.1
frac_max = 0.2

# --- downsample per odid ---
def downsample_group(group):
    random_frac = random.uniform(frac_min, frac_max)
    return group.sample(frac=random_frac, random_state=None)

d_syn_points_gdf = (
    syn_points_gdf
    .groupby("odid", group_keys=False)
    .apply(downsample_group)
    .reset_index(drop=True)
)



# --- add point index per trajectory ---
# sort by odid and unix first
d_syn_points_gdf = d_syn_points_gdf.sort_values(by=["odid", "unix"])
d_syn_points_gdf.reset_index(inplace=True, drop=True)
# assign sequential index per odid
d_syn_points_gdf["synpoint_id"] = d_syn_points_gdf.groupby("odid").cumcount() + 1


d_syn_points_gdf
#%%
import matplotlib.pyplot as plt

d_syn_points_gdf.head(300).plot(
    column='odid',       
    legend=True,         
    markersize=5,        
    alpha=0.6,          
    figsize=(8, 8),      
    cmap='tab20'         
)
plt.title("Synthetic points colored by odid")
plt.show()

#%%
print(d_syn_points_gdf.time_sec_sinceOrigin.min())
print(d_syn_points_gdf.time_sec_sinceOrigin.max())
print(d_syn_points_gdf.time_sec_sinceOrigin.median())

# how can i control whetehr the times since origin are correct?

#%% (3) must join syn traj to cloaked traj
# odid must have info on origin an destination point_id_t
# i.e., 22_1037_20191215_ca1785cf9ad0d2b30f7ce72c2aaf45ef95001515_3049
# connecting point 22 to 1037 for user ca1785cf9ad0d2b30f7ce72c2aaf45ef95001515 on  20191215?


#%%
print(d_syn_points_gdf.head(300).odid.nunique())
sample_odid = d_syn_points_gdf.head(300).odid.unique()
sample_example_shortestpath_speed = example_shortestpath_speed[example_shortestpath_speed['odid'].isin(sample_odid)]
print(len(sample_example_shortestpath_speed))
#%%
sample_d_syn_points_gdf = d_syn_points_gdf[d_syn_points_gdf['odid'].isin(sample_odid)]

#%% quikcly map this
import geopandas as gpd
import os
import webbrowser

m= sample_example_shortestpath_speed.explore(
    column='odid',           
    categorical=True, 
    weight=20,
    opacity=0.7,
    tooltip=['odid', 'uid'],            
    tiles='CartoDB positron',         # grey basemap
    zoom_start=14
)

sample_d_syn_points_gdf.explore(
    m=m,                               
    column='odid',               
    cmap='tab20',
    tooltip=['speed_mps', 'speed_source', 'odid', 'synpoint_id'],  
    marker_kwds={'radius': 2, 'fillOpacity': 0.5}
)

# --- save map to HTML ---
map_file = os.path.join(os.getcwd(), "trajectory_map.html")
m.save(map_file)

# --- open in default browser ---
webbrowser.open(f'file://{map_file}', new=2)

