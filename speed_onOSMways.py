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


#%%
maxspeed_speed_stats_seasons_h_u.head()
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




#%% add TomTom data to traj data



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

