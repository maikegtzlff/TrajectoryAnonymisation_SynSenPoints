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
speed_onEdges_s_osmidfixed['edge_id'] = speed_onEdges_s_osmidfixed['osmid'].astype(str) + '_' + speed_onEdges_s_osmidfixed['edge_id'].astype(str)
speed_onEdges_s_osmidfixed[['osmid', 'geometry', 'edge_id']].head()

#%% (3) add time for afternoon peak
from datetime import time

# (3a) convert unix to datetime
speed_onEdges_s_osmidfixed['origin_datetime_nz'] = (
    pd.to_datetime(speed_onEdges_s_osmidfixed['unix_origin'], unit='s', utc=True)
    .dt.tz_convert('Pacific/Auckland')
)

# (3b) add peak hours
peak_start = time(14, 0)
peak_end = time(16, 30)

speed_onEdges_s_osmidfixed['peak_wd_afternoon'] = (
    speed_onEdges_s_osmidfixed['origin_datetime_nz'].dt.weekday.between(0, 4) &  # Monday–Friday
    speed_onEdges_s_osmidfixed['origin_datetime_nz'].dt.time.between(peak_start, peak_end)
)

speed_onEdges_s_osmidfixed.head()

#%% export df
speed_onEdges_s_osmidfixed.to_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges_osmidfixed_all5u.gpkg", driver="GPKG")

#%% add the speed data from points where destination and orign have the same osm node
dest_edges_n = gpd.read_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_POINTSonEdges_osmidfixed_all5u.gpkg")
dest_edges_n.head()

#%% look at the two dfs and their columns - which ones need to be adjusted for a good concat?
set(dest_edges_n.columns) == set(speed_onEdges_s_osmidfixed.columns)
# False so look at columns
#%%
# Columns in dest_edges_n but not in speed_onEdges_s_osmidfixed
print("Extra in dest_edges_n:", set(dest_edges_n.columns) - set(speed_onEdges_s_osmidfixed.columns))
# Columns in speed_onEdges_s_osmidfixed but not in dest_edges_n
print("Extra in speed_onEdges_s_osmidfixed:", set(speed_onEdges_s_osmidfixed.columns) - set(dest_edges_n.columns))

#%% only keep columns that are in speed_onEdges
common_cols = dest_edges_n.columns.intersection(speed_onEdges_s_osmidfixed.columns)
dest_edges_n = dest_edges_n[common_cols]

# add info on speed vs edge
dest_edges_n['TrueEdge'] = False
speed_onEdges_s_osmidfixed['TrueEdge'] = True

#%% concat the two
speed_onEdges_combined = pd.concat([dest_edges_n, speed_onEdges_s_osmidfixed], ignore_index=True)
speed_onEdges_combined.head()

print((len(dest_edges_n) + len(speed_onEdges_s_osmidfixed)) == len(speed_onEdges_combined))

#%% (4) can now calculate speed per osmid
avg_speed_by_osmid = (
    speed_onEdges_combined
    .groupby('edge_id')['speed_kmh']
    .agg(
        all_n_points='count', # there are some edges where only 1 point provides infor
        all_mean_speed='mean',
        all_min_speed='min',
        all_max_speed='max',
        all_median_speed='median'
    )
    .reset_index()
    .round(2)
)

print(avg_speed_by_osmid.all_n_points.min())

avg_speed_by_osmid 
# 513 edge_id once all 5 users are processed
# average speed on edge id


#%% speeds per hour
speed_onEdges_combined['datetime_origin'] = pd.to_datetime(speed_onEdges_combined['unix_origin'], unit='s')
speed_onEdges_combined['hour_origin'] = speed_onEdges_combined['datetime_origin'].dt.hour

avg_speed_by_osmid_hour = (
    speed_onEdges_combined
    .groupby(['edge_id', 'hour_origin'])['speed_kmh']
    .agg(
        all_n_points_h='count',
        all_mean_speed_h='mean',
        all_min_speed_h='min',
        all_max_speed_h='max',
        all_median_speed_h='median'
    )
    .reset_index()
    .round(2)
)

avg_speed_by_osmid_hour

#%% and by user
avg_speed_by_osmid_hour_u = (
    speed_onEdges_combined
    .groupby(['edge_id', 'uid','hour_origin'])['speed_kmh']
    .agg(
        u_n_points_h='count',
        u_mean_speed_h='mean',
        u_min_speed_h='min',
        u_max_speed_h='max',
        u_median_speed_h='median'
    )
    .reset_index()
    .round(2)
)

avg_speed_by_osmid_hour_u # then pick and chose from this df based on needs of synthetic trajectory, i.e., uder and hour or day




#%% can be two df frames



#%% speed averages for peak weekday afternoon hours
avg_speed_by_osmid_peak = (
    speed_onEdges_combined[speed_onEdges_combined['peak_wd_afternoon']]
    .groupby(['edge_id'])['speed_kmh']
    .agg(
        apwd_n_points='count', # there are some edges where only 1 point provides infor
        apwd_mean_speed='mean',
        apwd_min_speed='min',
        apwd_max_speed='max',
        apwd_median_speed='median'
    )
    .reset_index()
    .round(2)
)

print(avg_speed_by_osmid.apwd_n_points.min())

avg_speed_by_osmid_peak # add this to non-time based averages
# only 455 rows - i.e. not data on all osmids during the peak afternoon hours

#%% adding base averages and peak averages sepees together
#avg_speed_by_osmid # want to keep all osmids, so a left join
#avg_speed_by_osmid_peak
avg_speed_by_osmid_final = avg_speed_by_osmid.merge(avg_speed_by_osmid_peak, on = 'edge_id', how= 'left')
avg_speed_by_osmid_final

#%% avg_speed_by_osmid_final is the base for average speeds on the network, attach this to the network



#%% all the information of interest is osmid and geometry

#%%
avg_speed_by_uid = (
    speed_onEdges_s_osmidfixed
    .groupby(['edge_id', 'uid'])['speed_kmh']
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
# now 1279 - for all 5 users in sample 

# --> not each osmid has data from all five users, questionable how useful the 'all users' average is based on 5 users

# --> would split this by user... sounds like a lot of splitting, could calculate averages by user in the first place


#%% 
#avg_speed_by_osmid_final # overall average speeds
#avg_speed_by_uid # average speed on edge_id by user

# get complete speed info for one user

u_uid = avg_speed_by_uid.uid.unique()[0]
u_avg_speed_by_uid = avg_speed_by_uid[avg_speed_by_uid['uid'] == u_uid]

u_avg_speed_by_uid_lookup = avg_speed_by_osmid_final.merge(avg_speed_by_uid, on='edge_id', how='left')

u_avg_speed_by_uid_lookup

#%% calculate median trajectory speed first before adding to the AT data?
# i.e, only adding the median/ min/ max etc values to the iAT data
# because wirght now each speed is represented by one edge, whereas what we want is an aggreate speed value represented by one edge.
# than AT speed limit data can be added as the final step ( and compared toi OSM speed limit info)

#%% can i downoload the raw edges from osmid? then assign trajectroy speed based on osmid?




#########################################################################
#%% TOMTOM
TomTom_gdf = gpd.read_file(r"D:\Paper2\data\TomTom_AKL/jobs_7249299_results_AKL_Traffic_Density.geojson")
TomTom_gdf.head()
#%% looks werid open shp file instead
TomTom_shp = gpd.read_file(r"D:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile/network.shp")
TomTom_shp.head()

#%%
import folium 
import webbrowser

gdf_head = TomTom_shp.head(5)  # first 5 features

# Create map centered on the first feature

m = folium.Map(location=[gdf_head.geometry.iloc[0].centroid.y,
                         gdf_head.geometry.iloc[0].centroid.x],
               zoom_start=14)

# Add shapefile features
folium.GeoJson(gdf_head).add_to(m)

# Save to HTML and open in browser
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)


#%% TomTom network
TomTom_shp.head()

# must clip to Ranui

#%% attaching TomTom speed data
# afternoon hours for now
# akl_0_16_00-17_00_3.dbf
akl_0_16_00 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_16_00-17_00_3.dbf")  # uses the .dbf internally for attributes
#%%
pd.set_option('display.max_columns', None) 
akl_0_16_00.head()

#Id - Value used for linking the additional DBF files per time set to the Shapefile
#AvgTt - The arithmetic average travel time for this time period (seconds)
#MedTt - The arithmetic median travel time for this time period (seconds)
#ratio - Average travel time of comparison set divided by base set
#AvgSp - The arithmetic average speed for this time period (kph)
#HvgSp - The harmonic average speed for this time period (kph)
#MedSp - The median speed for this time period (kph)
#SdSp - The standard deviation of the speed for this time period
#Hits - The number of measurements used for calculation
#P5sp - The 5th percentile speed, 5 percent of speeds are below this value (kph)
#P10sp - The 10th percentile speed, 10 percent of speeds are below this value (kph)
#P...sp - Percentile speeds are given in steps of 5 centiles.
#P90sp - The 90th percentile speed, 90 percent of speeds are below this value (kph)
#P95sp - The 95th percentile speed, 95 percent of speeds are below this value (kph)


#%% (1) clip network to Ranui
suburbs = gpd.read_file(r'\\tsclient\R/Paper2_LinkingTrajectories/Data/extraData/Geometries/suburbs/nz-suburbs-and-localities.shp')
suburbs = suburbs[suburbs['name']=='Ranui']
print(suburbs.crs) # 2193

#%% clip to Ranui
TomTom_shp.to_crs(4326, inplace=True)
suburbs.to_crs(4326, inplace=True)
print(TomTom_shp.crs)
print(suburbs.crs)

TomTom_Ranui = gpd.clip(TomTom_shp, suburbs)
TomTom_Ranui.head()
#%% must be in 4326 to show up on map!

m = folium.Map(location=[TomTom_Ranui.geometry.iloc[0].centroid.y,
                         TomTom_Ranui.geometry.iloc[0].centroid.x],
               zoom_start=14)

# Add shapefile features
folium.GeoJson(TomTom_Ranui).add_to(m)

# Save to HTML and open in browser
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)

# not a lot of roads in RAnui

#%%
import geopandas as gpd
import folium
import webbrowser
import matplotlib.cm as cm
import matplotlib.colors as mcolors


# Generate a color map based on unique IDs
unique_ids = TomTom_Ranui["Id"].unique()
colormap = cm.get_cmap('tab20', len(unique_ids))
id_to_color = {uid: mcolors.to_hex(colormap(i)) for i, uid in enumerate(unique_ids)}

# Style function
def style_function(feature):
    uid = feature["properties"]["Id"]
    return {
        "color": id_to_color.get(uid, "#000000"),
        "weight": 2
    }

# Create map with CartoDB Positron
m = folium.Map(
    location=[TomTom_Ranui.geometry.iloc[0].centroid.y,
              TomTom_Ranui.geometry.iloc[0].centroid.x],
    zoom_start=14,
    tiles="CartoDB Positron"
)

# Add shapefile with color styling
folium.GeoJson(
    TomTom_Ranui,
    style_function=style_function,
    tooltip=folium.GeoJsonTooltip(fields=["Id"])
).add_to(m)

# Save and open in browser
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)


#%% look at the full TomTom network
m = folium.Map(location=[TomTom_shp.geometry.iloc[0].centroid.y,
                         TomTom_shp.geometry.iloc[0].centroid.x],
               zoom_start=14)

# Add shapefile features
folium.GeoJson(TomTom_shp).add_to(m)

# Save to HTML and open in browser
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)

#%% (2) add speed data - interested in Ranui only so left merge on clipped network
TomTom_Ranui_16 = TomTom_Ranui.merge(akl_0_16_00, left_on = 'Id', right_on= 'CS4_Id', how='left')
print(len(TomTom_Ranui))
print(len(TomTom_Ranui_16))

TomTom_Ranui_16.head() # segment incl speed limit, Name, and speed info for 16 to 17
# 360 segments - but only5 roads (visbile inspection) ---> segments must be more precise (shorter) than on osrm
#%%
print(TomTom_Ranui_16.SpeedLimit.unique()) # all have a speed limit of 50
print(TomTom_Ranui_16.StreetName.nunique()) # 9 different road name


#%% match those 9 roads to my osmr roads.

# hits also of interest






#########################################################################
#%% match this to the AT speed info
#%% load auckland roadnetwork with speed limit attributes
akl_speedlimits = gpd.read_file(r'\\tsclient\R/Paper2_LinkingTrajectories/Data/extraData/akl_speedlimits/Speed_Limits.geojson')
print(akl_speedlimits.crs)

suburbs = gpd.read_file(r'\\tsclient\R/Paper2_LinkingTrajectories/Data/extraData/Geometries/suburbs/nz-suburbs-and-localities.shp')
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