#%% import libaries
import os
import glob
import geopandas as gpd
import pandas as pd


#%% import data
folder_path_1 = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges_firstrun"
folder_path_2 = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges"

# Get all parquet files from both folders
parquet_files = glob.glob(os.path.join(folder_path_1, "*.parquet")) + \
                glob.glob(os.path.join(folder_path_2, "*.parquet"))

# Read and concatenate all files into a single GeoDataFrame
speed_onEdges_s = gpd.GeoDataFrame(pd.concat([gpd.read_parquet(f) for f in parquet_files], ignore_index=True))

print(f"Combined {len(parquet_files)} parquet files into a single GeoDataFrame with {len(speed_onEdges_s)} rows.")


#%%
print(speed_onEdges_s.geometry) # linestring
print(speed_onEdges_s.crs) # 2193

# only interested speedlimits on 'sensitive' roads
# in this case edges from speed_onEdges_s
print(speed_onEdges_s.name.isna().any()) # some roads dornÄt have names
print(speed_onEdges_s.osmid.nunique()) # 183
print(len(speed_onEdges_s)) # 20002 
# --> one osmid, many measurements
speed_onEdges_s.head()

#%% fix osmid
# (1) must decide how to handle 'chains' of osmids...
# work around multiple osmids by adding a fake id
# or: as long as one osmid is included in the list of osmids this one osmid counts towards the final average of the 'combined osmids'
# --> the other way round: assign the real speed from all osmids in the chain to each osmid
# (1a) split the 'osmid' strings by '_'
speed_onEdges_s['osmid_split'] = speed_onEdges_s['osmid'].str.split('_')
# (1b) explode the list so each value gets its own row
speed_onEdges_s_osmidfixed = speed_onEdges_s.explode('osmid_split')
# (1c) Replace the original osmid column with the exploded values and drop helper column
speed_onEdges_s_osmidfixed = speed_onEdges_s_osmidfixed.drop(columns=['osmid']).rename(columns={'osmid_split': 'osmid'})
speed_onEdges_s_osmidfixed = speed_onEdges_s_osmidfixed.reset_index(drop=True)
speed_onEdges_s_osmidfixed.head()


#%% (2) add final osm id taking goemetry into account
# (2a) geom to WKT for hashing
speed_onEdges_s_osmidfixed['geom_wkt'] = speed_onEdges_s_osmidfixed['geometry'].apply(lambda x: x.wkt)
# (2b) create a unique string
speed_onEdges_s_osmidfixed['edge_id'] = speed_onEdges_s_osmidfixed.groupby(['osmid', 'geom_wkt']).ngroup()
# (2c) add original osmid back
speed_onEdges_s_osmidfixed['edge_id'] = speed_onEdges_s_osmidfixed['osmid'].astype(str) + '_' + speed_onEdges_s_osmidfixed['osmid_final'].astype(str)
speed_onEdges_s_osmidfixed[['osmid', 'geometry', 'edge_id']].head()

#%% (3) add time for afternoon peak
from datetime import time

peak_start = time(14, 0)
peak_end = time(16, 30)

speed_onEdges_s_osmidfixed['peak_wd_afternoon'] = (
    speed_onEdges_s_osmidfixed['origin_datetime_nz'].dt.weekday.between(0, 4) &  # Monday–Friday
    speed_onEdges_s_osmidfixed['origin_datetime_nz'].dt.time.between(peak_start, peak_end)
)

speed_onEdges_s_osmidfixed.head()

#%% export df
speed_onEdges_s_osmidfixed.to_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges_osmidfixed_all5u.gpkg", driver="GPKG")

#%% try saving to parquet
speed_onEdges_s_osmidfixed.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges_osmidfixed_all5u.parquet")





#%% (4) can now calculate speed per osmid
avg_speed_by_osmid = (
    speed_onEdges_s_osmidfixed
    .groupby('osmid_final')['speed_kmh']
    .agg(
        mean_speed='mean',
        min_speed='min',
        max_speed='max',
        median_speed='median'
    )
    .reset_index()
    .round(2)
)

avg_speed_by_osmid # 218 osmids for now
# 476  osmid_final

#%% now look at speed by time of day
print(speed_onEdges_s_osmidfixed['unix_origin'].dtypes) #unix_origin, unix_destination
# only add afternoon peak hours for now
# 2.30 to 4.30
speed_onEdges_s_osmidfixed['origin_datetime_nz'] = (
    pd.to_datetime(speed_onEdges_s_osmidfixed['unix_origin'], unit='s', utc=True)
    .dt.tz_convert('Pacific/Auckland')
)
speed_onEdges_s_osmidfixed.head()


#%% speed averages for peak weekday afternoon hours
avg_speed_by_osmid_peak = (
    speed_onEdges_s_osmidfixed[speed_onEdges_s_osmidfixed['peak_wd_afternoon']]
    .groupby(['osmid_final'])['speed_kmh']
    .agg(
        apwd_mean_speed='mean',
        apwd_min_speed='min',
        apwd_max_speed='max',
        apwd_median_speed='median'
    )
    .reset_index()
    .round(2)
)

avg_speed_by_osmid_peak # add this to non-time based averages
# only 167 rows - i.e. not data on all osmids during the peak afternoon hours

#%% adding base averages and peak averages sepees together
#avg_speed_by_osmid # want to keep all osmids, so a left join
#avg_speed_by_osmid_peak
avg_speed_by_osmid_final = avg_speed_by_osmid.merge(avg_speed_by_osmid_peak, on = 'osmid', how= 'left')
avg_speed_by_osmid_final

#%% avg_speed_by_osmid_final is the base for average speeds on the network, attach this to the network
# speed_onEdges_s_osmidfixed 
# only want one row per osmid --> drop duplicate osmids (assumption: each osmid has the same geometry!)
# check this first!
# Count unique geometries per osmid
unique_geom_count = speed_onEdges_s_osmidfixed.groupby('osmid')['geometry'].nunique()
# osmids with more than 1 unique geometry
osmids_multiple_geoms = unique_geom_count[unique_geom_count > 1]
osmids_multiple_geoms_sorted = osmids_multiple_geoms.sort_values(ascending=False)
osmids_multiple_geoms_sorted 

#%% do the same for without the osmid fix
# Count unique geometries per osmid
unique_geom_count_raw = speed_onEdges_s.groupby('osmid')['geometry'].nunique()
# osmids with more than 1 unique geometry
osmids_multiple_geoms_raw = unique_geom_count_raw[unique_geom_count_raw > 1]
osmids_multiple_geoms_raw_sorted = osmids_multiple_geoms_raw.sort_values(ascending=False)
osmids_multiple_geoms_raw_sorted # it is not the 'osmids' that have multiple geometries...

#%% look at an osmid with multiple geometries
# 12 different geoemetries for ['osmid'] == '28742471'
t= speed_onEdges_s[speed_onEdges_s['osmid'] == '28742471'] # 1890 rows

print(len(t)) # 1890
print(t.osmid.nunique()) # 1
print(t.geometry.nunique()) # 12
print(t.uid.nunique()) # 2
print(t.tid.nunique()) # 126

# look at rhoretst path id
# no clear answer as to why there are 12 different geometries for the same osmid




#%% map
t['geom_type'] = t['geometry'].astype(str)  #

t.explore(
    tiles='CartoDB Positron',
    column='geom_type',   # categorical column
    cmap='tab20',         # a palette with many distinct colors
    legend=False
)




#%% all the information of interest is osmid and geometry

#%%
avg_speed_by_uid = (
    speed_onEdges_s_osmidfixed
    .groupby(['osmid', 'uid'])['speed_kmh']
    .agg(
        u_mean_speed='mean',
        u_min_speed='min',
        u_max_speed='max',
        u_median_speed='median'
    )
    .reset_index()
    .round(2)
)

print(avg_speed_by_uid.uid.nunique()) # only looking at data from two users at the moment

avg_speed_by_uid # 350 rows, some osmids are duplicates (expected), but not all
# --> not each osmid has data from all five users, questionable how useful the 'all users' average is based on 5 users

# --> would split this by user... sounds like a lot of splitting, could calculate averages by user in the first place






#%% calculate median trajectory speed first before adding to the AT data?
# i.e, only adding the median/ min/ max etc values to the iAT data
# because wirght now each speed is represented by one edge, whereas what we want is an aggreate speed value represented by one edge.
# than AT speed limit data can be added as the final step ( and compared toi OSM speed limit info)

#%% can i downoload the raw edges from osmid? then assign trajectroy speed based on osmid?



#%%
#%% match this to the AT speed info
#%% load auckland roadnetwork with speed limit attributes
akl_speedlimits = gpd.read_file('R:/Paper2_LinkingTrajectories/Data/extraData/akl_speedlimits/Speed_Limits.geojson')
print(akl_speedlimits.crs)

suburbs = gpd.read_file('R:/Paper2_LinkingTrajectories/Data/extraData/Geometries/suburbs/nz-suburbs-and-localities.shp')
suburbs = suburbs[suburbs['name']=='Ranui']
print(suburbs.crs) # 2193

# clip to Ranui
akl_speedlimits.to_crs(2193, inplace=True)
print(akl_speedlimits.crs)

akl_speedlimits = gpd.clip(akl_speedlimits, suburbs)
akl_speedlimits.explore() # only main roads?

#%%
print(akl_speedlimits.road_name.isna().any()) # all roads have names
akl_speedlimits.head() 

#%% now we have speed info based on
# trajectory sample
# osm speed limits
# AT speed limits



#%% next: 
# build syn traj based on this speed info

#%% don't forget to calculate mobility metrics before cloaking and after cloaking and after cloaking with synthetic trajectories