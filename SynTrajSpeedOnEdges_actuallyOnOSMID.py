#%% load speed on edges using parallel - so much quicker!
import pandas as pd
import geopandas as gpd
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import multiprocessing  # to get CPU count

folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges"

# List all parquet files
parquet_files = [os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".parquet")]

def read_parquet_file(file_path):
    try:
        return pd.read_parquet(file_path)
    except Exception as e:
        print(f"Skipped {file_path}: {e}")
        return None

# Get number of CPU cores
num_cores = multiprocessing.cpu_count()
print(f"Using {num_cores} workers")

# Use ThreadPoolExecutor to read in parallel
dfs = []
with ThreadPoolExecutor(max_workers=num_cores) as executor:
    futures = [executor.submit(read_parquet_file, f) for f in parquet_files]
    for future in as_completed(futures):
        df = future.result()
        if df is not None:
            dfs.append(df)

# Combine all into one DataFrame
ranui_speed_shortestpathedges = pd.concat(dfs, ignore_index=True)
print(f"Combined DataFrame shape: {ranui_speed_shortestpathedges.shape}")

# Convert to GeoDataFrame 
from shapely import wkb

ranui_speed_shortestpathedges['geometry'] = ranui_speed_shortestpathedges['geometry'].apply(lambda x: wkb.loads(x) if x is not None else None)
ranui_speed_shortestpathedges_gdf = gpd.GeoDataFrame(ranui_speed_shortestpathedges, geometry="geometry", crs="EPSG:2193")

#%%
print(ranui_speed_shortestpathedges_gdf.uid.nunique()) # 5 users, good
ranui_speed_shortestpathedges_gdf.head()



#%% also look at 
import geopandas as gpd

# File paths
edges_fp = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_edges_osmidfixed_all5u.gpkg"
points_fp = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_cloakedareas_shortestpath_POINTSonEdges_osmidfixed_all5u.gpkg"
# points_fp comes from dest_edges_n in All_LinkAttributesToMapMatchedData_cleanedup.py

# Read the layers
edges_gdf = gpd.read_file(edges_fp)
points_gdf = gpd.read_file(points_fp)

# Check the first rows
print(edges_gdf.uid.nunique()) 
print(points_gdf.uid.nunique()) # both 5

#%%
print(len(ranui_speed_shortestpathedges_gdf)) # 41082
print(len(edges_gdf)) # 47587 # becoause osmid is fixed?
#%%
print(len(points_gdf)) # 8731
pd.set_option('display.max_columns', None)
points_gdf.head()

#%% join points and edges gdf for final df
speedOnEdges_gdf = gpd.GeoDataFrame(pd.concat([edges_gdf, points_gdf], ignore_index=True), crs=edges_gdf.crs)
speedOnEdges_gdf


#%% question, is the same osmid in this multiple times? - yes
# but has the same speed assigned to it anyway
# so split the chains of osmids into thery own (epxlode)
# (1a) split the 'osmid' strings by '_'
#ranui_speed_shortestpathedges['osmid_split'] = ranui_speed_shortestpathedges['osmid'].str.split('_')
# (1b) explode the list so each value gets its own row
#ranui_speed_shortestpathedges_nochainosmids = ranui_speed_shortestpathedges.explode('osmid_split')
# (1c) Replace the original osmid column with the exploded values and drop helper column
#ranui_speed_shortestpathedges_nochainosmids = ranui_speed_shortestpathedges_nochainosmids.drop(columns=['osmid']).rename(columns={'osmid_split': 'osmid'}).reset_index(drop=True)

#print(ranui_speed_shortestpathedges_nochainosmids[ranui_speed_shortestpathedges_nochainosmids['shortest_path_id_od']== '1cad5c5545a7e3e59f3082127b3151ff78d6c6b4_1550819036_to_1cad5c5545a7e3e59f3082127b3151ff78d6c6b4_1550818970' ].speed_kmh.nunique())
# 1, so drop duplicate osmid_s for each shortest_path_id_od
#ranui_speed_shortestpathedges_nochainosmids[ranui_speed_shortestpathedges_nochainosmids['shortest_path_id_od']== '1cad5c5545a7e3e59f3082127b3151ff78d6c6b4_1550819036_to_1cad5c5545a7e3e59f3082127b3151ff78d6c6b4_1550818970' ]

# already fixed in points and edges gdf so skip and drop duplicates immedeately
#%% then drop duplicates, as we are not interested in the specific geometry and will base the speed of the synthetic trajectory on the osmid and time of day/user
print(len(speedOnEdges_gdf))
speedOnOsmid_gdf = speedOnEdges_gdf.drop_duplicates(subset=['shortest_path_id_od', 'osmid']).reset_index(drop=True)
# unix_origin is the same for each shortest_path_id_od
# proof if needed
    #   duplicates = speedOnEdges_gdf.groupby('shortest_path_id_od')['unix_origin'].nunique()
    #   duplicates_with_multiple = duplicates[duplicates > 1]
    #   print(duplicates_with_multiple)
print(len(speedOnOsmid_gdf))

# all the osmids that make up this shortest route between the two points for wich we have calculated the speed

#%% start and end nodes are not accuarte anymore after dropping the duplicates, so remove this info
# keep info on uid, unix_origin (because new unix of synthetic data is based on origin)
# keep info on max speed
keep_cols = ['osmid', 'maxspeed', 'shortest_path_id_od', 'uid', 'unix_origin', 'unix_destination', 'speed_kmh', 'acceleration', 'distance_m', 'time_diff_s'] 
speedOnOsmid_gdf = speedOnOsmid_gdf[keep_cols].copy()

# look at all the different speed recordings (by time and user) for each osmid - these are the basis for the synthetic trajectories on the shortest route
speedOnOsmid_gdf = speedOnOsmid_gdf.sort_values(by='osmid').reset_index(drop=True)
speedOnOsmid_gdf

#%% add an hour column based on unix_origin
# Convert unix_origin to datetime
speedOnOsmid_gdf['datetime_origin'] = pd.to_datetime(
    speedOnOsmid_gdf['unix_origin'], unit='s'
)

# Extract hour and day of the week
speedOnOsmid_gdf['hour_origin'] = speedOnOsmid_gdf['datetime_origin'].dt.hour
speedOnOsmid_gdf['day_origin'] = speedOnOsmid_gdf['datetime_origin'].dt.day_name()

speedOnOsmid_gdf.head()


#%% export this
output_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/ranui_speed_shortestpathedges_speedOnOsmid.parquet"
speedOnOsmid_gdf.to_parquet(output_path, engine='pyarrow', index=False)













############################################################
#%% assign tomtom and AT speed to osrm edges
#%% edges 'network'
import geopandas as gpd
edges_network = gpd.read_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui/Edges.parquet")
print(edges_network.crs)
edges_network.head()

#%% merge the geometries of the different osmid geometries to one? to have my own bespoke network?
print(len(edges_network))
print(edges_network.osmid.nunique())
# 513 vs 237 --> duplicate osmids

print(edges_network.geometry.nunique()) # 423
print(edges_network.geom_wkt.nunique()) # 423
(edges_network['geometry'].apply(lambda g: g.wkt) == edges_network['geom_wkt']).all()
# True, both geometry columns the same, one stored as geometry, one as string

#%% disolve the different osmid geometries to one
# but first check for consistency
# Group by 'osmid' and count unique values for 'maxspeed' and 'name'
consistency_check = edges_network.groupby('osmid').agg({
    'maxspeed': 'nunique',
    'name': 'nunique'
})

# Show rows where there’s more than one unique value (inconsistent)
inconsistent = consistency_check[(consistency_check['maxspeed'] > 1) | (consistency_check['name'] > 1)]
print(inconsistent)

# Quick check if all osmids are consistent
all_consistent = inconsistent.empty
print(f"All osmids consistent? {all_consistent}")

#%% now dissolve
import geopandas as gpd

print(edges_network.osmid.nunique())

edges_dissolved = edges_network.dissolve(
    by='osmid',
    as_index=False,
    aggfunc='first'  # safe because all other columns are consistent
).reset_index(drop=True)

print(f"Number of unique osmids after discolve: {edges_dissolved.osmid.nunique()}") # same as before
edges_dissolved.head()

#%% drop columns
edges_dissolved.drop(columns=['geom_wkt', 'edge_id', 'u_start_node', 'v_end_node'], inplace=True)
edges_dissolved.head()

#%% look at network of sensitive osmids
import folium
import webbrowser

# make sure gdf are in 4326
edges_network = edges_dissolved.to_crs(4326)

# Create map centered on first dataset
m = folium.Map(
    location=[edges_network.geometry.iloc[0].centroid.y,
              edges_network.geometry.iloc[0].centroid.x],
    zoom_start=14,
    tiles="CartoDB Positron"
)


# add base gdf
folium.GeoJson(
    edges_network,
    name="edges_network",
    style_function=lambda x: {
        "color": "black",
        "weight": 3,
        "opacity": 0.6
    }
).add_to(m)

# Add a layer control so you can toggle visibility
folium.LayerControl().add_to(m)

# Save and open
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path) 


#%%
output_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/ranui_sen_osmid_network.parquet"
edges_dissolved.to_parquet(output_path, engine='pyarrow', index=False)

# osmids of donwloaded osm data does not match the osmid returned in the shortestpath edges!
# must work with own network of edges




#####################
# NETWORK ALIGNMENT #
#####################
#%% load TomTom and AT networks
# Ranui boundary
suburbs_ranui = gpd.read_file(r'\\tsclient\R/Paper2_LinkingTrajectories/Data/extraData/Geometries/suburbs/nz-suburbs-and-localities.shp')
suburbs_ranui = suburbs_ranui[suburbs_ranui['name']=='Ranui']
print(suburbs_ranui.crs) # 2193

#%% load auckland roadnetwork with speed limit attributes and clip to Ranui
akl_speedlimits = gpd.read_file(r'\\tsclient\R/Paper2_LinkingTrajectories/Data/extraData/akl_speedlimits/Speed_Limits.geojson')
akl_speedlimits.to_crs(suburbs_ranui.crs, inplace=True)

print(akl_speedlimits.crs)
akl_speedlimits = gpd.clip(akl_speedlimits, suburbs_ranui)
akl_speedlimits.head()

#%% load TomTom data and clip to Ranui
TomTom_shp = gpd.read_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\extraData\TomTom_AKL\jobs_6954152_results_akl.shapefile/network.shp")
TomTom_shp.to_crs(suburbs_ranui.crs, inplace=True)

print(TomTom_shp.crs)
TomTom_Ranui = gpd.clip(TomTom_shp, suburbs_ranui)
TomTom_Ranui.head()



#%% rename colummns for easier understanding
TomTom_Ranui = TomTom_Ranui.add_prefix("TT_")
akl_speedlimits = akl_speedlimits.add_prefix("AT_")

# set geometry now that column names have changed
TomTom_Ranui = TomTom_Ranui.set_geometry("TT_geometry")
akl_speedlimits = akl_speedlimits.set_geometry("AT_geometry") 

print(TomTom_Ranui.crs)
print(akl_speedlimits.crs)


#%%
input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\ranui_sen_osmid_network.parquet"
edges_network = gpd.read_parquet(input_path)
print(edges_network.crs)
print(edges_network.geometry)

#%% add a copy of the geometry column to keep
edges_network["geom_wkt"] = edges_network.geometry.to_wkt()

#%%
# inner joins because we are only interested in edges on the edges network and if there is no data from the other data source that is ok
# Match A to master
TomTom_Ranui_matched = gpd.sjoin_nearest(
    TomTom_Ranui, edges_network, how="inner", distance_col="dist_to_master",
    max_distance=10
)

# Match B to master
akl_speedlimits_matched = gpd.sjoin_nearest(
    akl_speedlimits, edges_network, how="inner", distance_col="dist_to_master",
    max_distance=10
)

TomTom_Ranui_matched.head()

#%% did any match?
num_total = len(TomTom_Ranui_matched)
num_matched = TomTom_Ranui_matched['osmid'].notna().sum()
num_unmatched = TomTom_Ranui_matched['osmid'].isna().sum()

pct_matched = (num_matched / num_total) * 100
pct_unmatched = (num_unmatched / num_total) * 100

print(f"Matched rows: {num_matched} ({pct_matched:.1f}%)")
print(f"Unmatched rows: {num_unmatched} ({pct_unmatched:.1f}%)") # 0%

#%%
num_total = len(akl_speedlimits_matched)
num_matched = akl_speedlimits_matched['osmid'].notna().sum()
num_unmatched = akl_speedlimits_matched['osmid'].isna().sum()

pct_matched = (num_matched / num_total) * 100
pct_unmatched = (num_unmatched / num_total) * 100

print(f"Matched rows: {num_matched} ({pct_matched:.1f}%)")
print(f"Unmatched rows: {num_unmatched} ({pct_unmatched:.1f}%)") # 0%

#%% look at the matched ones

#%%
print(TomTom_Ranui_matched.dist_to_master.max()) # 4m
print(akl_speedlimits_matched.dist_to_master.max()) #3m

#%% explore matching outcome
print(len(TomTom_Ranui))
print(len(TomTom_Ranui_matched))
print()
print(len(akl_speedlimits))
print(len(akl_speedlimits_matched)) # both longer after matching, as expected as one original id can have multiple edge_ids

#%% 
TT_edge_counts = TomTom_Ranui_matched.groupby('TT_Id')['osmid'].nunique().reset_index()
TT_edge_counts.rename(columns={'osmid': 'n_unique_osmids'}, inplace=True)
TT_edge_counts.head()
#%%
# AT_OBJECTID is the segment id
AT_edge_counts = akl_speedlimits_matched.groupby('AT_OBJECTID')['osmid'].nunique().reset_index()
AT_edge_counts.rename(columns={'osmid': 'n_unique_osmids'}, inplace=True)
AT_edge_counts.head()

#%% explore these matching outcomes
akl_speedlimits_matched[akl_speedlimits_matched['AT_OBJECTID'] == 5921]
# one AT segment, aka one AT geometry

# road names in AT and edges df are different!
# but length is similair
# length of full segment in AT: 379m, sum of edges: 329m

# distance to master: 0m

# two different osmids /road names in edges df

#%% look at this on a map
s_akl_speedlimits_matched = akl_speedlimits_matched[akl_speedlimits_matched['AT_OBJECTID'] == 5921]
s_akl_speedlimits_matched_edges = s_akl_speedlimits_matched.osmid.unique()
s_edges = edges_network[edges_network['osmid'].isin(s_akl_speedlimits_matched_edges)]

# map these
import matplotlib.pyplot as plt
import contextily as ctx
import matplotlib.cm as cm
import matplotlib.colors as mcolors

# Ensure CRS is Web Mercator
s_edges = s_edges.to_crs(epsg=3857)
s_akl_speedlimits_matched = s_akl_speedlimits_matched.to_crs(epsg=3857)

# Generate a color map for unique edge_ids
unique_edges = s_edges["osmid"].unique()
colormap = cm.get_cmap("tab20", len(unique_edges))
edge_to_color = {eid: mcolors.to_hex(colormap(i)) for i, eid in enumerate(unique_edges)}

# Map colors to the dataframe
s_edges["color"] = s_edges["osmid"].map(edge_to_color)

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Plot s_edges colored by edge_id
s_edges.plot(ax=ax, color=s_edges["color"], linewidth=2, alpha=0.7, label="S-edges")

# Overlay the speedlimits (in red)
s_akl_speedlimits_matched.plot(ax=ax, color="black", linewidth=2, alpha=0.6, label="Speedlimits")

# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title("osmids and matching AT network")
ax.axis("off")
ax.legend()
plt.show()

#issue: an extra road gets assigned because they intersect at an junction
# could filter matched based on road names, i.e., AT_road_name == name
# or have a minimumm length for the intersection?
# not all roads have names, might have to look at unnamed roads manually

# also, what is the geometry column for s_akl_speedlimits_matched and does it matter?
# seems like it is the ogrinal geometry

#%% match correct?
import numpy as np

akl_speedlimits_matched['match_correct'] = np.where(
    akl_speedlimits_matched['AT_road_name'] == akl_speedlimits_matched['name'],
    True,
    False
)

match_percent = akl_speedlimits_matched['match_correct'].value_counts(normalize=True) * 100
print(match_percent) # pretty much 50/50 when looking at edge ids
# now 60 False, 40 True based on OSMID

#%% look at false
false_match = akl_speedlimits_matched[akl_speedlimits_matched['match_correct']== False]
print(false_match.name.isna().any()) # all have a edge Name
print(false_match.AT_road_name.isna().any()) # all have an AT Name

#%% 
print(false_match.dist_to_master.unique())
# is the 0m match a clue? 0m when they match at an intersection?
false_match_0 = false_match[false_match['dist_to_master']== 0]

#%% map one of those
s_fm_akl_speedlimits_matched = akl_speedlimits_matched[akl_speedlimits_matched['AT_OBJECTID'] == 6197]
s_fm_akl_speedlimits_matched_edges = s_fm_akl_speedlimits_matched.osmid.unique()
s_fm_edges = edges_network[edges_network['osmid'].isin(s_akl_speedlimits_matched_edges)]

# Ensure CRS is Web Mercator
s_fm_edges = s_fm_edges.to_crs(epsg=3857)
s_fm_akl_speedlimits_matched = s_fm_akl_speedlimits_matched.to_crs(epsg=3857)

# Generate a color map for unique edge_ids
unique_edges = s_fm_edges["osmid"].unique()
colormap = cm.get_cmap("tab20", len(unique_edges))
edge_to_color = {eid: mcolors.to_hex(colormap(i)) for i, eid in enumerate(unique_edges)}

# Map colors to the dataframe
s_fm_edges["color"] = s_fm_edges["osmid"].map(edge_to_color)

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Plot s_edges colored by edge_id
s_fm_edges.plot(ax=ax, color=s_fm_edges["color"], linewidth=2, alpha=0.7, label="S-edges")

# Overlay the speedlimits (in black)
s_fm_akl_speedlimits_matched.plot(ax=ax, color="black", linewidth=2, alpha=0.1, label="Speedlimits")

# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title("osmids and matching AT network")
ax.axis("off")
ax.legend()
plt.show()

# matched edges are not even close to the black speed limit segment! 
# even though matching distance said 0

#%% show the matching ones
s_true_match = s_fm_akl_speedlimits_matched[s_fm_akl_speedlimits_matched['match_correct'] == True]
s_true_match_edges = s_true_match.osmid.unique()
s_fm_true_edges = edges_network[edges_network['osmid'].isin(s_true_match_edges)]
s_true_match.plot()
#%%
s_fm_true_edges.plot()

#%%
# Ensure CRS is Web Mercator
s_fm_true_edges = s_fm_true_edges.to_crs(epsg=3857)
s_true_match = s_true_match.to_crs(epsg=3857)

# Generate a color map for unique edge_ids
unique_edges = s_fm_true_edges["osmid"].unique()
colormap = cm.get_cmap("tab20", len(unique_edges))
edge_to_color = {eid: mcolors.to_hex(colormap(i)) for i, eid in enumerate(unique_edges)}

# Map colors to the dataframe
s_fm_true_edges["color"] = s_fm_true_edges["osmid"].map(edge_to_color)

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Overlay the speedlimits (in black)
s_true_match.plot(ax=ax, color="black", linewidth=16, alpha=0.1, label="Speedlimits")

# Plot s_edges colored by edge_id
s_fm_true_edges.plot(ax=ax, color=s_fm_true_edges["color"], linewidth=4, alpha=1, label="edges")



# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title("osmids and matching AT network")
ax.axis("off")
ax.legend()
plt.show()



#%% what happens if i only take the ones where names match? are all segnents assigned?
# intersted in nunqiue AT_OBJECTID - same?
print(akl_speedlimits.AT_OBJECTID.nunique())
print(akl_speedlimits_matched[akl_speedlimits_matched['match_correct']== True].AT_OBJECTID.nunique()) 
# only 46, 60 akl speedlimits not matched to edges
# same based on osmid

#%% look at the false matches
match_false_ATgeom = akl_speedlimits_matched[akl_speedlimits_matched['match_correct']== False] # or just accept that not all AT segments can be matched succesfully
print(match_false_ATgeom.head(1))
match_false_ATgeom.head(1).plot()



#%%
import geopandas as gpd
from shapely import wkt

# Convert WKT strings to actual geometry
match_false_ATgeom['geom_wkt'] = match_false_ATgeom['geom_wkt'].apply(wkt.loads)

# Set geometry and CRS
match_false_edgesgeom = match_false_ATgeom.set_geometry('geom_wkt')
match_false_edgesgeom = match_false_edgesgeom.set_crs(epsg=2193)  

# Check
print(match_false_edgesgeom.geometry)
print(match_false_edgesgeom.crs)

# Plot the first row
print(match_false_edgesgeom.head(1))
match_false_edgesgeom.head(1).plot()

#%%
match_false_ATgeom.head(1) == match_false_edgesgeom.head(1)

#%% map of both
import geopandas as gpd
import matplotlib.pyplot as plt
import contextily as ctx
from shapely import wkt


print(match_false_ATgeom.head() == match_false_edgesgeom.head())
      
# Select first row from both
gdf1 = match_false_ATgeom.head()
gdf2 = match_false_edgesgeom.head()

# Plot
fig, ax = plt.subplots(figsize=(10, 10))
gdf1.plot(ax=ax, color='red', marker='o', label='ATgeom', linewidth=5)
gdf2.plot(ax=ax, color='blue', marker='x', label='Edgesgeom')

# Add basemap
ctx.add_basemap(ax, crs=gdf1.crs.to_string(), source=ctx.providers.CartoDB.Positron)

ax.legend()
ax.set_title("Comparison of ATgeom and Edgesgeom - false match")
plt.show()


#%%
# Select first row from both
gdf1 = match_false_ATgeom[match_false_ATgeom['AT_OBJECTID'] == 6197]
gdf2 = match_false_edgesgeom[match_false_edgesgeom['AT_OBJECTID'] == 6197]

match_True_ATgeom = akl_speedlimits_matched[akl_speedlimits_matched['match_correct']== True] 
match_True_ATgeom["geom_wkt"] = match_True_ATgeom["geom_wkt"].apply(wkt.loads)
match_True_edgesgeom = match_True_ATgeom.set_geometry('geom_wkt')
match_True_edgesgeom = match_True_edgesgeom.set_crs(epsg=2193)  
gdf4 = match_True_edgesgeom[match_True_edgesgeom['AT_OBJECTID'] == 6197]



# Plot
fig, ax = plt.subplots(figsize=(10, 10))
gdf1.plot(ax=ax, color='red', marker='o', label='ATgeom', linewidth=8)
gdf2.plot(ax=ax, color='blue', marker='x', label='Edgesgeom - false')
gdf4.plot(ax=ax, color='green', marker='x', label='Edgesgeom - true', linewidth=4)



# Add basemap
ctx.add_basemap(ax, crs=gdf1.crs.to_string(), source=ctx.providers.CartoDB.Positron)

ax.legend()
ax.set_title("Comparison of ATgeom and Edgesgeom - false match")
plt.show()

#%% for matching and calculating speed on edge:
# not interested in geometry, only edge_id
match_True_ATgeom # would merge this to raw speeds based on edge_id
# has some speed limits that edge df does not have

#%%
#%% but what about those AT segments where the roadname does not match? would a wider sjoin.nearest theshold help? 
# no because it would only assign the nearest road

# AT segments with false assginments only
# 7280, 7520, 7542 # too many to keep track of visually

# - says wrong but is true!
# 14524, 6630, 6902, 6679 (one wrong, one correct), 6579, 7582, 7344 
# 6542 - say wrong but part of is is correct (roundabout)
# 6490 - says wrong, is roundabout and displaced a little


# --> cant ignore all 'False'
# --> look at length of intersection?
# Compute intersection length
match_false_ATgeom['intersection_length'] = match_false_ATgeom.apply(lambda row: row['AT_geometry'].intersection(row['geom_wkt']).length, axis=1)
match_false_ATgeom['intersection_length'].unique()

#%%
buffer_size = 0.1  # meters, adjust as needed
match_false_ATgeom['intersection_length_buffered'] = match_false_ATgeom.apply(
    lambda row: row['AT_geometry'].buffer(buffer_size).intersection(row['geom_wkt'].buffer(buffer_size)).length, axis=1
)
match_false_ATgeom['intersection_length_buffered'].unique()
#%%
match_false_edgesgeom
buffer_size = 0.1  # meters, adjust as needed
match_false_edgesgeom['intersection_length_buffered'] = match_false_edgesgeom.apply(
    lambda row: row['AT_geometry'].buffer(buffer_size).intersection(row['geom_wkt'].buffer(buffer_size)).length, axis=1
)
match_false_edgesgeom['intersection_length_buffered'].unique()





#%% add info for gdf3
match_false_edgesgeom
buffer_size = 0.1  # meters, adjust as needed
akl_speedlimits_matched["geom_wkt"] = akl_speedlimits_matched["geom_wkt"].apply(wkt.loads)
akl_speedlimits_matched['intersection_length_buffered'] = akl_speedlimits_matched.apply(
    lambda row: row['AT_geometry'].buffer(buffer_size).intersection(row['geom_wkt'].buffer(buffer_size)).length, axis=1
)
akl_speedlimits_matched['intersection_length_buffered'].unique()

#%%
import os
import matplotlib.pyplot as plt

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\AT_network_alignment\maps_intersection_osmid"
os.makedirs(output_folder, exist_ok=True)

for i in match_false_ATgeom.AT_OBJECTID.unique():
    # Select rows
    gdf1 = match_false_ATgeom[match_false_ATgeom['AT_OBJECTID'] == i]
    gdf2 = match_false_edgesgeom[match_false_edgesgeom['AT_OBJECTID'] == i]
    match_True_ATgeom = akl_speedlimits_matched[akl_speedlimits_matched['match_correct'] == True] 
    match_True_edgesgeom = match_True_ATgeom.set_geometry('geom_wkt')
    match_True_edgesgeom = match_True_edgesgeom.set_crs(epsg=2193)  
    gdf3 = match_True_edgesgeom[match_True_edgesgeom['AT_OBJECTID'] == i]

    # Transform to Web Mercator
    gdf1 = gdf1.to_crs(epsg=3857)
    gdf2 = gdf2.to_crs(epsg=3857)
    gdf3 = gdf3.to_crs(epsg=3857)

    # Plot with wider figure for two tables
    fig, ax = plt.subplots(figsize=(18, 6))  # wider to fit both tables

    # Plot GeoDataFrames
    gdf1.plot(ax=ax, color='red', marker='o', label='ATgeom', linewidth=8)
    gdf2.plot(ax=ax, color='blue', marker='x', label='Edgesgeom - false', linewidth=4)
    gdf3.plot(ax=ax, color='green', marker='x', label='Edgesgeom - true', linewidth=4)

    # Add basemap
    ax.set_aspect('equal')
    ctx.add_basemap(ax, crs=gdf1.crs.to_string(), source=ctx.providers.CartoDB.Positron)
    ax.legend()
    ax.set_title(f"Comparison of ATgeom and Edgesgeom - {i}")

    # Prepare table for gdf2 (edges match False), rounding values to 2 decimals
    table_data2 = gdf2[['osmid', 'intersection_length_buffered']].copy()
    table_data2['intersection_length_buffered'] = table_data2['intersection_length_buffered'].round(2)
    table_data2.reset_index(drop=True, inplace=True)

    # Prepare table for gdf3 (edges match True), rounding values to 2 decimals
    table_data3 = gdf3[['osmid', 'intersection_length_buffered']].copy()
    table_data3['intersection_length_buffered'] = table_data3['intersection_length_buffered'].round(2)
    table_data3.reset_index(drop=True, inplace=True)

    # Table for gdf2 (Edges match False)
    if len(table_data2) > 0:
        table_ax2 = fig.add_axes([0.7, 0.55, 0.25, 0.35])
        table_ax2.axis('off')
        table_ax2.table(cellText=table_data2.values,
                        colLabels=table_data2.columns,
                        cellLoc='center',
                        loc='center')
        table_ax2.set_title("gdf2: osmid match False", fontweight='bold')

    # Table for gdf3 (Edges match True)
    if len(table_data3) > 0:
        table_ax3 = fig.add_axes([0.7, 0.1, 0.25, 0.35])
        table_ax3.axis('off')
        table_ax3.table(cellText=table_data3.values,
                        colLabels=table_data3.columns,
                        cellLoc='center',
                        loc='center')
        table_ax3.set_title("gdf3: osmid match True", fontweight='bold')


    # Save figure
    output_path = os.path.join(output_folder, f"comparison_AT_OBJECTID_{i}.png")
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)


#%% 
# segments that are actually not matching: interscetion length is generally under 1m
# one is 1.71m, AT id 5966 - vzr cery short, can be ignored


# AT Ids
# 7542 - classed as false but intersection length is 35m and they match visually
# 6542 - roundabout natching and over 10m intersection
# 7528 - intersect 340m
# 6579 - 105m intersect
# 6670 13m intersect
# 6902 - 25m 
# 6630 - 16 and 60m intersect
# 14524 - 56m
# 14523 - 11m intersect - SAME FOR OSMID

# 733 visual intersection but length is 0
# 6490 edge of a roundabout, no intersection, but clearly same roundabout - length 0m

# --> if match_correct is false, but intersection_length_buffered is over 2m: keep match
# ignore the two scenarios where a match is actually true but both road name and intersection length do not follow these rules

# final AT assignment to edges
akl_speedlimits_matched_final = akl_speedlimits_matched[
    (akl_speedlimits_matched['match_correct'] == True) |
    ((akl_speedlimits_matched['match_correct'] == False) & (akl_speedlimits_matched['intersection_length_buffered'] > 2))
]
akl_speedlimits_matched_final.head()

#%% export this
#akl_speedlimits_matched_final['geom_wkt'] = akl_speedlimits_matched_final['geom_wkt'].apply(lambda g: g.wkt if g is not None else None)
akl_speedlimits_matched_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/akl_speedlimits_edgesAssigned_osmid.parquet")






###############
#%% now do the same filtering for TomTom
import numpy as np

TomTom_Ranui_matched['match_correct'] = np.where(
    TomTom_Ranui_matched['TT_StreetName'] == TomTom_Ranui_matched['name'],
    True,
    False
)

match_percent = TomTom_Ranui_matched['match_correct'].value_counts(normalize=True) * 100
print(match_percent) # only 12% are false


#%%
TomTom_Ranui_matched[['match_correct', 'TT_StreetName', 'name']] # this works

#%% look at false
false_match = TomTom_Ranui_matched[TomTom_Ranui_matched['match_correct']== False]
print(false_match.name.isna().any()) # all have a edge Name
print(false_match.TT_StreetName.isna().any()) # all have an AT Name

#%% look at these visually
print(TomTom_Ranui_matched.geometry) # TT_geometry
print(TomTom_Ranui_matched.crs) # 2193



#%% # Convert WKT strings to actual geometry
TomTom_Ranui_matched['geom_wkt'] = TomTom_Ranui_matched['geom_wkt'].apply(wkt.loads)

buffer_size = 0.1  # meters, adjust as needed

TomTom_Ranui_matched['intersection_length_buffered'] = TomTom_Ranui_matched.apply(
    lambda row: row['TT_geometry'].buffer(buffer_size).intersection(row['geom_wkt'].buffer(buffer_size)).length, axis=1
)
TomTom_Ranui_matched['intersection_length_buffered'].unique()

#%%
match_false_TTgeom = TomTom_Ranui_matched[TomTom_Ranui_matched['match_correct']== False] 
TT_match_false_edgesgeom = match_false_TTgeom.set_geometry('geom_wkt')
TT_match_false_edgesgeom = TT_match_false_edgesgeom.set_crs(epsg=2193)
TT_match_false_edgesgeom.geometry
#%%
match_false_TTgeom[['TT_Id', 'match_correct', 'TT_StreetName', 'name']] # this works
#%%
TT_match_false_edgesgeom[['TT_Id', 'match_correct', 'TT_StreetName', 'name']] # this works
# also there are empty edge names!

#%%
import os
import matplotlib.pyplot as plt

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\TT_network_alignment\maps_intersection_osmid"
os.makedirs(output_folder, exist_ok=True)

print(match_false_TTgeom.match_correct.unique()) # only making these maps for network alignmnet that are seemingly incorrect

for i in match_false_TTgeom.TT_Id.unique():
    # Select rows
    gdf1 = match_false_TTgeom[match_false_TTgeom['TT_Id'] == i]
    gdf2 = TT_match_false_edgesgeom[TT_match_false_edgesgeom['TT_Id'] == i]

    match_True_TTgeom = TomTom_Ranui_matched[TomTom_Ranui_matched['match_correct'] == True] 
    #match_True_edgesgeom = match_True_TTgeom.set_geometry('geom_wkt') # why set this to the edges geom?
    #match_True_edgesgeom = match_True_edgesgeom.set_crs(epsg=2193)  
    #gdf3 = match_True_edgesgeom[match_True_edgesgeom['TT_Id'] == i]
    gdf3 = match_True_TTgeom[match_True_TTgeom['TT_Id'] == i]


    # Transform to Web Mercator
    gdf1 = gdf1.to_crs(epsg=3857)
    gdf2 = gdf2.to_crs(epsg=3857)
    gdf3 = gdf3.to_crs(epsg=3857)

    # Plot with wider figure for two tables
    fig, ax = plt.subplots(figsize=(18, 6))  # wider to fit both tables

    # Plot GeoDataFrames
    gdf1.plot(ax=ax, color='red', marker='o', label='TTgeom', linewidth=8)
    gdf2.plot(ax=ax, color='blue', marker='x', label='Edgesgeom - false', linewidth=4)
    gdf3.plot(ax=ax, color='green', marker='x', label='Edgesgeom - true', linewidth=4)

    # Add basemap
    ax.set_aspect('equal')
    ctx.add_basemap(ax, crs=gdf1.crs.to_string(), source=ctx.providers.CartoDB.Positron)
    ax.legend()
    ax.set_title(f"Comparison of TTgeom and Edgesgeom - {i}")

    # Prepare table for gdf2 (edges match False), rounding values to 2 decimals
    table_data2 = gdf2[['osmid', 'intersection_length_buffered']].copy()
    table_data2['intersection_length_buffered'] = table_data2['intersection_length_buffered'].round(2)
    table_data2.reset_index(drop=True, inplace=True)

    # Prepare table for gdf3 (edges match True), rounding values to 2 decimals
    table_data3 = gdf3[['osmid', 'intersection_length_buffered']].copy()
    table_data3['intersection_length_buffered'] = table_data3['intersection_length_buffered'].round(2)
    table_data3.reset_index(drop=True, inplace=True)

    # Table for gdf2 (Edges match False)
    if len(table_data2) > 0:
        table_ax2 = fig.add_axes([0.7, 0.55, 0.25, 0.35])
        table_ax2.axis('off')
        table_ax2.table(cellText=table_data2.values,
                        colLabels=table_data2.columns,
                        cellLoc='center',
                        loc='center')
        table_ax2.set_title("gdf2: osmid match False", fontweight='bold')

    # Table for gdf3 (Edges match True)
    if len(table_data3) > 0:
        table_ax3 = fig.add_axes([0.7, 0.1, 0.25, 0.35])
        table_ax3.axis('off')
        table_ax3.table(cellText=table_data3.values,
                        colLabels=table_data3.columns,
                        cellLoc='center',
                        loc='center')
        table_ax3.set_title("gdf3: osmid match True", fontweight='bold')


    # Save figure
    output_path = os.path.join(output_folder, f"comparison_TT_Id_{i}.png")
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)


#%% true and length of intersection can be 0
# correct false usually have a instersection of under 1.31m

# a false that is actually a match has an intersection of 5.97 (see 34481)

# false but actually correct and length is 0
# 34156
# some TomTom segments are very short, 32527 for example

# --> can apply same threshold as for AT
# must think about multiple TomTom segments assigned to the same edge
# final AT assignment to edges
TomTom_Ranui_matched_final = TomTom_Ranui_matched[
    (TomTom_Ranui_matched['match_correct'] == True) |
    ((TomTom_Ranui_matched['match_correct'] == False) & (TomTom_Ranui_matched['intersection_length_buffered'] > 2))
]
TomTom_Ranui_matched_final.head()

#%% export this
TomTom_Ranui_matched_final['geom_wkt'] = TomTom_Ranui_matched_final['geom_wkt'].apply(lambda g: g.wkt if g is not None else None)
TomTom_Ranui_matched_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/TomTom_edgesAssigned_osmid.parquet")


#%% get median speed per edge
TomTom_Ranui_matched_final_counts = (
    TomTom_Ranui_matched_final
    .groupby("osmid")["TT_Id"]
    .nunique()
    .reset_index(name="unique_TT_Id_count")
)

print(TomTom_Ranui_matched_final_counts.unique_TT_Id_count.min()) #1
print(TomTom_Ranui_matched_final_counts.unique_TT_Id_count.median()) #3
print(TomTom_Ranui_matched_final_counts.unique_TT_Id_count.max()) #20

TomTom_Ranui_matched_final_counts
# can't calculate median right now because speed info is not attached yet

#%% out of interest, calculate stats on length of TomTom segments
print(TomTom_Ranui.TT_Length.min()) # 3.6m!
print(TomTom_Ranui.TT_Length.median()) # 30m!
print(TomTom_Ranui.TT_Length.mean()) # 45m!
print(TomTom_Ranui.TT_Length.max()) # 328m!
print(TomTom_Ranui.TT_Length.std()) # 48m!


#%% what about AT segments
akl_speedlimits_matched_final_counts = (
    akl_speedlimits_matched_final
    .groupby("osmid")["AT_OBJECTID"]
    .nunique()
    .reset_index(name="unique_AT_OBJECTID_count")
)

print(akl_speedlimits_matched_final_counts.unique_AT_OBJECTID_count.min()) #1
print(akl_speedlimits_matched_final_counts.unique_AT_OBJECTID_count.median()) #1
print(akl_speedlimits_matched_final_counts.unique_AT_OBJECTID_count.max()) #3

akl_speedlimits_matched_final_counts

#%%
akl_speedlimits_matched_final # AT_ns_speed_limit is the column of interest

#%% look at those edges with multiple AT objects
akl_more_than_one = akl_speedlimits_matched_final_counts[
    akl_speedlimits_matched_final_counts["unique_AT_OBJECTID_count"] > 1
]
akl_more_than_one_id = akl_more_than_one.osmid.unique()

akl_more_than_one_id_df = akl_speedlimits_matched_final[akl_speedlimits_matched_final['osmid'].isin(akl_more_than_one_id)]

# For each osmid, check if all AT_ns_speed_limit values are the same
check_speed_limits = (
    akl_more_than_one_id_df
    .groupby("osmid")["AT_ns_speed_limit"]
    .nunique()
    .reset_index(name="unique_speed_limit_count")
)

# Add a flag for whether they are the same
check_speed_limits["same_speed_limit"] = check_speed_limits["unique_speed_limit_count"] == 1
check_speed_limits # some have different speed limits, this is problematic

#%%
check_speed_limits_id_same_l = check_speed_limits[check_speed_limits['same_speed_limit']==True].osmid.unique()
check_speed_limits_id_same_l # can drop one of the duplicates as speed is the same
#%%
check_speed_limits_id_diff_l = check_speed_limits[check_speed_limits['same_speed_limit']==False].osmid.unique()

check_speed_limits_id_diff_df = akl_speedlimits_matched_final[akl_speedlimits_matched_final['osmid'].isin(check_speed_limits_id_diff_l)]
check_speed_limits_id_diff_df = check_speed_limits_id_diff_df.sort_values("osmid")
check_speed_limits_id_diff_df
# ok, only difference is 50 vs 'Variable 40 to 50'
# 
#%%
check_speed_limits_id_diff_df.AT_ns_speed_limit.dtype # Object. Would need integer to calculate synthetic speed
#%% replace speeds that are strings with nan
import pandas as pd
check_speed_limits_id_diff_df['AT_ns_speed_limit_int'] = pd.to_numeric(check_speed_limits_id_diff_df['AT_ns_speed_limit'], errors='coerce')
check_speed_limits_id_diff_df
# --> final df can only have non nan speed limits - AT_ns_speed_limit_int
# remove nans => removing the duplicate egde_ids
# get list of object_id with nan for speed limit

#%% clean AT df by removing duplicate edge_ids
# decicde on the AT_objectid to remove
# AT_OBJECTID where duplicate edge_id can be dropped: check_speed_limits_id_same_l # can drop one of the duplicates as speed is the same
# Example lists you already have
edge_ids_to_simplify = check_speed_limits_id_same_l  # just drop duplicates, keep first
object_ids_to_remove = check_speed_limits_id_diff_df.loc[check_speed_limits_id_diff_df['AT_ns_speed_limit_int'].isna(), 'AT_OBJECTID'].tolist()  # explicitly remove these rows

# ---- 1. Handle edge_id duplicates by keeping first ----
akl_speedlimits_matched_final_final = pd.concat([
    akl_speedlimits_matched_final[~akl_speedlimits_matched_final['osmid'].isin(edge_ids_to_simplify)],
    akl_speedlimits_matched_final[akl_speedlimits_matched_final['osmid'].isin(edge_ids_to_simplify)]
        .drop_duplicates('osmid', keep='first')
])

# ---- 2. Remove rows by AT_OBJECTID ----
akl_speedlimits_matched_final_final = akl_speedlimits_matched_final_final[
    ~akl_speedlimits_matched_final_final['AT_OBJECTID'].isin(object_ids_to_remove)
]
#%%
print(len(akl_speedlimits_matched_final_final) == akl_speedlimits_matched_final_final.osmid.nunique())
#%% export 
akl_speedlimits_matched_final_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/akl_speedlimits_edgesAssigned_osmid.parquet")
# only interested in edge_id and AT_ns_speed_limit


#### TomTom ####
#%% add speed data to TomTom network and clean up edges as needed
TomTom_Ranui_matched_final.head()
# multiple copies of the same edge_id 
# allow joins to all --> one to many
# left side (edges network, master) has unique edge_id, right side (TomTom) has edge_id duplicates
# left joing because we only want data for edges in Ranui



#%% restarted kernel so load data again
input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\TomTom_edgesAssigned_osmid.parquet"
TomTom_Ranui_matched_final = gpd.read_parquet(input_path)

#%% 
def get_TomTom_SpeedOnEdges(network_df, speed_df, right_merge_on, time_hour, hour_prefix, outputname):

    # only keep speed columns of interest
    TomTom_s_cols_to_keep = ['Id', 'AvgSp', 'HvgSp', 'MedSp', 'SdSp', 'Hits']
    TomTom_s_cols_to_keep_prefixed = [f"{hour_prefix}_{item}" for item in TomTom_s_cols_to_keep]
    speed_df = speed_df[TomTom_s_cols_to_keep_prefixed]

    # many to one join
    network_df_speed = network_df.merge(speed_df, left_on='TT_Id', right_on= right_merge_on, how='left')
    print(len(network_df_speed) == len(network_df)) # should be the same as before, yes

    # now calculate averages per osmid, then drop duplicate edge ids and only keep the columns with median speeds
    # information of interest now: osmid and the speed values
    network_df_speed_medianedge = network_df_speed.groupby("osmid")[TomTom_s_cols_to_keep_prefixed].median().reset_index()
    network_df_speed_medianedge.columns = [col if col == "osmid" else f"me_{time_hour}_" + col for col in network_df_speed_medianedge.columns]

    # export this
    network_df_speed_medianedge.to_parquet(fr"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/TomTom_Ranui_matched_{outputname}_medianosmid.parquet", index=False)

    return(network_df_speed_medianedge)

#%% might be different for each hourly df, so get edge_id by hour first and then create one master TomTom df
import geopandas as gpd
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

base = Path(r"D:\paper2\Data\extraData\jobs_6954152_results_akl.shapefile")
# data must be on local drive, kernel crashes otherwise

files = [
    "akl_0_7_00-8_00_0.dbf",
    "akl_0_8_00-9_00_1.dbf",
    "akl_0_12_00-13_00_2.dbf",
    "akl_0_16_00-17_00_3.dbf",
    "akl_0_17_00-18_00_4.dbf",
    "akl_0_20_00-21_00_5.dbf"
]

paths = [base / f for f in files]

def read_file(path):
    return gpd.read_file(path)

# threaded parallel read
with ThreadPoolExecutor() as executor:
    results = list(executor.map(read_file, paths))

# unpack if needed
akl_7, akl_8, akl_12, akl_16, akl_17, akl_20 = results


#%% reduce columns to columns of interest only
#Id - Value used for linking the additional DBF files per time set to the Shapefile
#AvgSp - The arithmetic average speed for this time period (kph)
#HvgSp - The harmonic average speed for this time period (kph)
#MedSp - The median speed for this time period (kph)
#SdSp - The standard deviation of the speed for this time period
#Hits - The number of measurements used for calculation


#%% now do this for every hour 
akl_7.columns

#%%
TomTom_Ranui_matched_final_akl_7_medianedge = get_TomTom_SpeedOnEdges(
    network_df= TomTom_Ranui_matched_final,
    speed_df = akl_7,
    right_merge_on= 'BS_Id',
    hour_prefix= 'BS',
    time_hour='7_8',
    outputname = 'akl_7_8'
)
TomTom_Ranui_matched_final_akl_7_medianedge

#%%
akl_8.columns

#%%
TomTom_Ranui_matched_final_akl_8_medianedge = get_TomTom_SpeedOnEdges(
    network_df= TomTom_Ranui_matched_final,
    speed_df = akl_8,
    right_merge_on= 'CS2_Id',
    hour_prefix= 'CS2',
    time_hour='8_9',
    outputname = 'akl_8_9'
)
TomTom_Ranui_matched_final_akl_8_medianedge

#%%
akl_12.columns

#%%
TomTom_Ranui_matched_final_akl_12_medianedge = get_TomTom_SpeedOnEdges(
    network_df= TomTom_Ranui_matched_final,
    speed_df = akl_12,
    right_merge_on= 'CS3_Id',
    hour_prefix= 'CS3',
    time_hour='12_13',
    outputname = 'akl_12_13'
)
TomTom_Ranui_matched_final_akl_12_medianedge

#%%
akl_16.columns
#%%
TomTom_Ranui_matched_final_akl_16_medianedge = get_TomTom_SpeedOnEdges(
    network_df= TomTom_Ranui_matched_final,
    speed_df = akl_16,
    right_merge_on= 'CS4_Id',
    hour_prefix= 'CS4',
    time_hour='16_17',
    outputname = 'akl_16_17'
)
TomTom_Ranui_matched_final_akl_16_medianedge

#%%
akl_17.columns
#%%
TomTom_Ranui_matched_final_akl_17_medianedge = get_TomTom_SpeedOnEdges(
    network_df= TomTom_Ranui_matched_final,
    speed_df = akl_17,
    right_merge_on= 'CS5_Id',
    hour_prefix= 'CS5',
    time_hour='17_18',
    outputname = 'akl_17_18'
)
TomTom_Ranui_matched_final_akl_17_medianedge

#%%
akl_20.columns
#%%
TomTom_Ranui_matched_final_akl_20_medianedge = get_TomTom_SpeedOnEdges(
    network_df= TomTom_Ranui_matched_final,
    speed_df = akl_20,
    right_merge_on= 'CS6_Id',
    hour_prefix= 'CS6',
    time_hour='20_21',
    outputname = 'akl_20_21'
)
TomTom_Ranui_matched_final_akl_20_medianedge




#%% now joing all hours to one df, because we do have unique edge ids
from functools import reduce

TomTom_speedsedges_l = [TomTom_Ranui_matched_final_akl_7_medianedge, 
                        TomTom_Ranui_matched_final_akl_8_medianedge, 
                        TomTom_Ranui_matched_final_akl_12_medianedge,
                        TomTom_Ranui_matched_final_akl_16_medianedge, 
                        TomTom_Ranui_matched_final_akl_17_medianedge, 
                        TomTom_Ranui_matched_final_akl_20_medianedge]

TomTom_speedsedges_final = reduce(lambda left, right: left.merge(right, on="osmid"), TomTom_speedsedges_l)
TomTom_speedsedges_final
#%%
TomTom_speedsedges_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/TomTom_Ranui_matched_alltimes_medianedge_osmid.parquet", index=False)



################################
################################
################################
# build synthetic trajectories #
#%% dfs to look up speed
import pandas as pd

# Read TomTom median edge speeds
TomTom_speedsedges_final = pd.read_parquet(
    r"\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/TomTom_Ranui_matched_alltimes_medianedge_osmid.parquet"
)

# Read Auckland speed limits
akl_speedlimits_matched_final_final = pd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/akl_speedlimits_edgesAssigned_osmid.parquet"
)

#%%  Read  speeds by osmid
import pandas as gpd

input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\ranui_speed_shortestpathedges_speedOnOsmid.parquet"
speedOnOsmid_df = pd.read_parquet(input_path)
speedOnOsmid_df # havem't calculated medians yet

#%% want median speed on osmid by uid and hour_origin, not taking day of week into account yet
median_speed_u = (
    speedOnOsmid_df
    .groupby(['osmid', 'uid', 'hour_origin'], as_index=False)
    .agg(
        u_n_obs=('speed_kmh', 'size'),
        u_median_speed_kmh_onOSMID=('speed_kmh', 'median'),
        u_mean_speed_kmh_onOSMID=('speed_kmh', 'mean'),
        u_min_speed_kmh_onOSMID=('speed_kmh', 'min'),
        u_max_speed_kmh_onOSMID=('speed_kmh', 'max'),
        u_std_speed_kmh_onOSMID=('speed_kmh', 'std')
        
    )
)

median_speed_u

#%%
median_speed_all = (
    speedOnOsmid_df
    .groupby(['osmid', 'hour_origin'], as_index=False)
    .agg(
        alln_obs=('speed_kmh', 'size'),
        all_median_speed_kmh_onOSMID=('speed_kmh', 'median'),
        all_mean_speed_kmh_onOSMID=('speed_kmh', 'mean'),
        all_min_speed_kmh_onOSMID=('speed_kmh', 'min'),
        all_max_speed_kmh_onOSMID=('speed_kmh', 'max'),
        all_std_speed_kmh_onOSMID=('speed_kmh', 'std')
        
    )
)

median_speed_all

#%% merge the auser info to the all, many to many
median_speed_osmid = median_speed_all.merge(median_speed_u, on = ['osmid', 'hour_origin'], how='outer')
median_speed_osmid
#%% export
output_fp = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\Speedlookup_median_speed_osmid.parquet"
median_speed_osmid.to_parquet(output_fp, index=False)
#%% can do the same for all or for other things like acceleration etc

#%% look at shortest path to add synthetic trajectories on to
#%% look at one for now
import geopandas as gpd
import os

directory_path = r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150\Ranui_cloakedareas_shortestpath\Ranui_cloakedareas_shortestpath_edges" # should be the right folder
file_name = "Ranui_cloakedareas_shortestpath_edges_Aug12.gpkg"
file_path = os.path.join(directory_path, file_name)
Ranui_sen_shortestroute = gpd.read_file(file_path)

print(Ranui_sen_shortestroute.crs)
print(Ranui_sen_shortestroute.geometry)
Ranui_sen_shortestroute.head() 



#%% this is the shortest path, not the edges along the shortest path
Ranui_sen_shortestroute.columns # osmid

#%% no timestamps. must look up point_id_ts for tinmetsamps
# try this one
input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_mapmatched_trajectoryattributeslinked\Ranui_attributes_all_mapmatched_final_Aug12.parquet"
gdf_orig_mapmatched = gpd.read_parquet(input_path)
gdf_orig_mapmatched.columns

#%%% point_id_t is only unique per tid
# create a look up for timestamps of point_id_t
# make point_id_t unique
gdf_orig_mapmatched['point_id_t_lookup'] = gdf_orig_mapmatched['point_id_t'].astype('str') + '_' + gdf_orig_mapmatched['tid']

#%%
pd.set_option("display.max_columns", None)  # show all columns
gdf_orig_mapmatched.head() # also keep final final_match_geometry OR a origin destination columns?! gap_label_working

#%% add a df to lookup timestamps
point_id_t_unix_df = gdf_orig_mapmatched[['point_id_t_lookup', 'unix_timestamp', 'gap_label', 'final_match_geometry']].copy()
# there shouldn't be duplicates
print(len(point_id_t_unix_df))
print(point_id_t_unix_df.point_id_t_lookup.nunique())
point_id_t_unix_df.head()

#%%
output_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\point_id_t_unix_lookup.parquet"
point_id_t_unix_df.to_parquet(output_path, engine='pyarrow', index=False)

#%% now add these to the shortest route
# add point_id_t based on shortest_path_id_od
split_cols = Ranui_sen_shortestroute['shortest_path_id_od'].str.split('_', n=3, expand=True)
# assign new columns
Ranui_sen_shortestroute['origin_point_id_t'] = split_cols[0]
Ranui_sen_shortestroute['destination_point_id_t'] = split_cols[1]

Ranui_sen_shortestroute.head()
#%% now make them uniuqe, i.e add tid back
Ranui_sen_shortestroute['origin_point_id_t_lookup'] = Ranui_sen_shortestroute['origin_point_id_t'].astype('str') + '_' + Ranui_sen_shortestroute['tid']
Ranui_sen_shortestroute['destination_point_id_t_lookup'] = Ranui_sen_shortestroute['destination_point_id_t'].astype('str') + '_' + Ranui_sen_shortestroute['tid']
Ranui_sen_shortestroute.head()


#%% now add timestamps for origin
Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute.merge(point_id_t_unix_df, 
                              left_on = 'origin_point_id_t_lookup',
                              right_on = 'point_id_t_lookup',
                              how='left')

Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp.rename(
    columns={'unix_timestamp': 'origin_unix_timestamp'}
)
Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp.drop(columns=['point_id_t_lookup', 'final_match_geometry', 'gap_label'])


Ranui_sen_shortestroute_timestamp.head()

#%% can add destination timetsamp just for completeness
Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp.merge(point_id_t_unix_df, 
                              left_on = 'destination_point_id_t_lookup',
                              right_on = 'point_id_t_lookup',
                              how='left')

Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp.rename(
    columns={'unix_timestamp': 'destination_unix_timestamp'}
)

Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp.drop(columns=['point_id_t_lookup', 'final_match_geometry', 'gap_label'])

Ranui_sen_shortestroute_timestamp.head()

#%% add a hour and weekday column
# Convert unix_origin to datetime
Ranui_sen_shortestroute_timestamp['datetime_origin'] = pd.to_datetime(
    Ranui_sen_shortestroute_timestamp['origin_unix_timestamp'], unit='s'
)

# Extract hour and day of the week
Ranui_sen_shortestroute_timestamp['hour_origin'] = Ranui_sen_shortestroute_timestamp['datetime_origin'].dt.hour
Ranui_sen_shortestroute_timestamp['day_origin'] = Ranui_sen_shortestroute_timestamp['datetime_origin'].dt.day_name()

Ranui_sen_shortestroute_timestamp.head()

#%% export
output_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\Ranui_sen_edges_shortestroute_timestamp.parquet"
Ranui_sen_shortestroute_timestamp.to_parquet(output_path, engine='pyarrow', index=False)


#%% still the probelm of chained osmids?
# and the problem of different geometries for the same osmid

# doesn't matter, just attaching the speed info based on osmid. can attach the same speed to two different rows. that is ok
#%%
sample_shortestpath = Ranui_sen_shortestroute_timestamp[Ranui_sen_shortestroute_timestamp['shortest_path_id_od'] == Ranui_sen_shortestroute_timestamp['shortest_path_id_od'].unique()[0]]
print(len(sample_shortestpath)) # 5
print(sample_shortestpath.osmid.nunique()) # but 3 unique osmids
# 5 egdes making up this shortest path
# in this case only one osmid per edge
 
#%% adding synthetic trajectories to shortest path
# geometry is the line string to add points to
# when multiple osmids = multiple line strings to place points on to

# length of shortest path:
# again, multiple osmids = multiple lengths

# could add them all together,
# but I think it makes more sense to look at the individual osmid / segment 
# (i.e., unique geometry) to add synthetic trajectories to!

# uid to look speed up for: 'uid'
print(sample_shortestpath.uid.nunique()) # should only be one
uid = sample_shortestpath.uid.unique()[0]
print(uid)
# 3d461f850b9b0b6e2af0124803217a74e9ad6b99

# osmids of interest
osmids = sample_shortestpath.osmid.unique()
print(osmids)



# START TIME, TAKE from shortest path id od. it
print(sample_shortestpath.hour_origin.unique()) # same because it's one shortest path id
print(sample_shortestpath.day_origin.unique())



#%% map sample
# Drop datetime columns (or convert them to string)
sample_shortestpath_clean = sample_shortestpath.copy()
for col in sample_shortestpath_clean.select_dtypes(include=["datetime64[ns]"]):
    sample_shortestpath_clean[col] = sample_shortestpath_clean[col].astype(str)

import folium
import webbrowser
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

# Ensure CRS
sample_shortestpath_clean = sample_shortestpath_clean.to_crs(4326).reset_index(drop=True)

# Add an ID column for coloring
sample_shortestpath_clean["path_id"] = sample_shortestpath_clean.index.astype(str)

# Build color map based on path_id
unique_ids = sample_shortestpath_clean["path_id"].unique()
cmap = plt.cm.get_cmap("tab20", len(unique_ids))
color_map = {uid: mcolors.to_hex(cmap(i)) for i, uid in enumerate(unique_ids)}

# Create folium map centered on first feature
m = folium.Map(
    location=[sample_shortestpath_clean.geometry.iloc[0].centroid.y,
              sample_shortestpath_clean.geometry.iloc[0].centroid.x],
    zoom_start=14,
    tiles="CartoDB Positron"
)

# Add GeoJson layer with per-path color
folium.GeoJson(
    sample_shortestpath_clean,
    name="sample_shortestpath",
    style_function=lambda feature: {
        "color": color_map[feature["properties"]["path_id"]],
        "weight": 3,
        "opacity": 0.8
    }
).add_to(m)

# Add layer control
folium.LayerControl().add_to(m)

# Add legend
legend_html = """
<div style="
position: fixed; 
bottom: 50px; left: 50px; width: 150px; max-height: 300px; overflow-y: auto;
background-color: white; 
border:2px solid grey; z-index:9999; font-size:14px;
padding: 10px;
">
<b>Path ID Legend</b><br>
"""
for uid, color in color_map.items():
    legend_html += f'<i style="background:{color};width:12px;height:12px;display:inline-block;margin-right:5px;"></i>{uid}<br>'
legend_html += "</div>"

m.get_root().html.add_child(folium.Element(legend_html))

# Save and open map
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)





#%%
import folium
import webbrowser
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

# Make a copy
sample_shortestpath_clean = sample_shortestpath.copy()

# Convert datetime columns to string
for col in sample_shortestpath_clean.select_dtypes(include=["datetime64[ns]"]):
    sample_shortestpath_clean[col] = sample_shortestpath_clean[col].astype(str)

# Ensure CRS
sample_shortestpath_clean = sample_shortestpath_clean.to_crs(4326).reset_index(drop=True)

# Add an ID column for coloring
sample_shortestpath_clean["path_id"] = sample_shortestpath_clean.index.astype(str)

# Build color map based on path_id
unique_ids = sample_shortestpath_clean["path_id"].unique()
cmap = plt.cm.get_cmap("tab20", len(unique_ids))
color_map = {uid: mcolors.to_hex(cmap(i)) for i, uid in enumerate(unique_ids)}

# Create folium map centered on first feature
m = folium.Map(
    location=[sample_shortestpath_clean.geometry.iloc[0].centroid.y,
              sample_shortestpath_clean.geometry.iloc[0].centroid.x],
    zoom_start=14,
    tiles="CartoDB Positron"
)

# Add GeoJson layer with per-path color and popup showing osmid
folium.GeoJson(
    sample_shortestpath_clean,
    name="sample_shortestpath",
    style_function=lambda feature: {
        "color": color_map[feature["properties"]["path_id"]],
        "weight": 3,
        "opacity": 0.8
    },
    tooltip=folium.GeoJsonTooltip(
        fields=["path_id", "osmid"],
        aliases=["Path ID:", "OSM ID:"],
        localize=True
    )
).add_to(m)

folium.LayerControl().add_to(m)

map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)




#%%
#%%
# do not know where the start and where the origin of the path is
# do have start and end node though. and times for origin and destination
# start and end nodes are for each edge, not the full df
# must look up the point_id for timestamps to also get geometry of origin and destination points

#point_id_t_unix_df # for point_id geometries

#print(sample_shortestpath.origin_point_id_t_lookup.nunique())
#print(sample_shortestpath.destination_point_id_t_lookup.nunique())

origin_geom = sample_shortestpath.origin_point_id_t_lookup.unique()[0]
dest_geom = sample_shortestpath.destination_point_id_t_lookup.unique()[0]
print(origin_geom)
print(dest_geom)

# get a gdf only of these two geometries
sample_od = point_id_t_unix_df[point_id_t_unix_df['point_id_t_lookup'].isin([origin_geom, dest_geom])]


# rename last to origin and first to destination for better redability
import numpy as np

sample_od['originDestination'] = np.where(
    sample_od['gap_label'] == 'last', 'origin',
    np.where(
        sample_od['gap_label'] == 'first', 'destination',
        np.nan
    )
)

sample_od
# now add this  to the map 
# origin destination label would be useful

#%%

import folium
import webbrowser
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import pandas as pd

# --- Ensure CRS is in 4326 (lat/lon) ---
sample_shortestpath_clean = sample_shortestpath_clean.to_crs(4326).reset_index(drop=True)
sample_od = sample_od.to_crs(4326).reset_index(drop=True)

# --- Add ID column for line coloring ---
sample_shortestpath_clean["path_id"] = sample_shortestpath_clean.index.astype(str)

# --- Build color map for lines ---
unique_ids = sample_shortestpath_clean["path_id"].unique()
line_cmap = plt.cm.get_cmap("tab20", len(unique_ids))
line_color_map = {uid: mcolors.to_hex(line_cmap(i)) for i, uid in enumerate(unique_ids)}

# --- Build color map for points ---
od_unique = sample_od["originDestination"].dropna().unique()
od_cmap = plt.cm.get_cmap("Set1", len(od_unique))
od_color_map = {val: mcolors.to_hex(od_cmap(i)) for i, val in enumerate(od_unique)}

# --- Create folium map centered on first line ---
m = folium.Map(
    location=[sample_shortestpath_clean.geometry.iloc[0].centroid.y,
              sample_shortestpath_clean.geometry.iloc[0].centroid.x],
    zoom_start=14,
    tiles="CartoDB Positron"
)

# --- Add lines layer ---
folium.GeoJson(
    sample_shortestpath_clean,
    name="Shortest Paths",
    style_function=lambda feature: {
        "color": line_color_map[feature["properties"]["path_id"]],
        "weight": 3,
        "opacity": 0.8
    },
    tooltip=folium.GeoJsonTooltip(
        fields=["path_id", "osmid"],
        aliases=["Path ID:", "OSM ID:"],
        localize=True
    )
).add_to(m)

# --- Add points layer ---
for _, row in sample_od.iterrows():
    origin_dest = row["originDestination"]
    if pd.notna(origin_dest):
        folium.CircleMarker(
            location=[row["final_match_geometry"].y, row["final_match_geometry"].x],  # access geometry column directly
            radius=5,
            color=od_color_map[origin_dest],
            fill=True,
            fill_opacity=0.8,
            popup=f"OriginDestination: {origin_dest}"
        ).add_to(m)

# --- Add layer control ---
folium.LayerControl().add_to(m)

# --- Save and open map ---
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)



#%% add information on origin destination to data
def add_odid_and_origin_dest(group):
    group = group.reset_index(drop=True)  # reset index per osmid
    group['odid_id'] = group.index.astype(str)
    group['OriginDestination'] = np.nan  # default NaN
    if len(group) > 0:
        group.loc[0, 'OriginDestination'] = 'origin'
        group.loc[len(group) - 1, 'OriginDestination'] = 'destination'
    return group

# Apply to each osmid group
sample_shortestpath = sample_shortestpath.groupby('shortest_path_id_od', group_keys=False).apply(add_odid_and_origin_dest)
sample_shortestpath

#%% update full data
# add info on origin and destination edge to df
Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp.groupby('shortest_path_id_od', group_keys=False).apply(add_odid_and_origin_dest)
Ranui_sen_shortestroute_timestamp

#%% all the data I need to look up speeds for this user on each osmid: sample_shortestpath
# space syn traj based on speed
# speeds of interest are in 
# (a) individual trajcetories: median_speed_osmid

# (b) TomTom Stats: TomTom_speedsedges_final

# (c) AT SpeedLimit: akl_speedlimits_matched_final_final

# need osmid, hour_orign, and uid
osmids = sample_shortestpath.osmid.unique()
print(osmids)

uid = sample_shortestpath.uid.unique()[0]
print(uid)

speed_hour = sample_shortestpath.hour_origin.unique()[0]
print(speed_hour) # same because it's one shortest path id
print(sample_shortestpath.day_origin.unique())

# interested in median speed by user on osmid during that hour (for now) - u_median_speed_kmh_onOSMID
speed_info_onOsmid = median_speed_osmid[
    (median_speed_osmid['uid'] == uid) &
    (median_speed_osmid['hour_origin'] == speed_hour) &
    (median_speed_osmid['osmid'].isin(osmids))
]
speed_info_onOsmid # speed info for each osmid for this hour and user
# and has info on how many observations went into calculating the median speed

# interested in this column: u_median_speed_kmh_onOSMID
#look at all vs user based median
speed_info_onOsmid[['osmid', 'all_median_speed_kmh_onOSMID', 'alln_obs', 'u_median_speed_kmh_onOSMID', 'u_n_obs']]
# --> this users median speed is higher than the overall median on all three osmid for the average during this time of day

# based on speed and length, calculate distance between points
# it's the median speed someone drives on that road segment
# I have the length of the osmid, but the actual edge might be shorter - does this matter?
# 'length' vs length calculated based on geometry column

# look at regularity later
# based on sampling rate - can remove points accoridingly?


#%% assume a sampling rate of one second, downsample later

# (1) convert to m/s
speed_info_onOsmid['u_median_speed_ms_onOSMID'] = speed_info_onOsmid['u_median_speed_kmh_onOSMID'] / 3.6 # should've done this before calculating medians

# (2) decide on sampling rate in seconds
syn_sinterval = 1

# (3) add points on line segment
origin_unix_timestamp = sample_shortestpath['origin_unix_timestamp'].unique()[0]

# attach speed data to df
sample_shortestpath_speed = sample_shortestpath.merge(speed_info_onOsmid, on= 'osmid', how='left')
sample_shortestpath_speed

#%% update length to match osmid
sample_shortestpath_speed = sample_shortestpath_speed.to_crs(epsg=2193)  # crs in m
# get length of osmid # not needed
sample_shortestpath_speed['osmid_length_m'] = sample_shortestpath_speed.geometry.length
sample_shortestpath_speed


#%%
all_points = []
all_times_unix = []
all_times = []
unix_current_time = origin_unix_timestamp
current_time = 0

for idx, row in sample_shortestpath_speed.iterrows():
    line = row.geometry # looking at one lineString aka road segment
    speed_mps = row.u_median_speed_ms_onOSMID / 3.6
    segment_length = line.length # returns the total distance along the geometry --> crs must be in meters
    distances = list(range(0, int(segment_length), int(speed_mps * syn_sinterval)))
    
    for d in distances:
        all_points.append(line.interpolate(d)) # extracting coordinates along the line
        all_times_unix.append(unix_current_time)
        unix_current_time += syn_sinterval
        all_times.append(current_time)  
        current_time += syn_sinterval



syn_points_gdf = gpd.GeoDataFrame({
    "geometry": all_points,
    "unix": all_times_unix, # aka unix timestamp based on origin
    "time_sec_sinceOrigin": all_times # both give the order of points, same as index would
}, crs=sample_shortestpath_speed.crs)
syn_points_gdf # must add attributes of these trajectory points

#%% map these points onto the shortest path
import folium
import webbrowser
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import pandas as pd

# --- Ensure CRS is in 4326 (lat/lon) ---
sample_shortestpath_clean = sample_shortestpath_clean.to_crs(4326).reset_index(drop=True)
syn_points_gdf = syn_points_gdf.to_crs(4326).reset_index(drop=True)

# --- Add ID column for line coloring ---
sample_shortestpath_clean["path_id"] = sample_shortestpath_clean.index.astype(str)

# --- Build color map for lines ---
unique_ids = sample_shortestpath_clean["path_id"].unique()
line_cmap = plt.cm.get_cmap("tab20", len(unique_ids))
line_color_map = {uid: mcolors.to_hex(line_cmap(i)) for i, uid in enumerate(unique_ids)}

# --- Build color map for points ---
od_unique = sample_od["originDestination"].dropna().unique()
od_cmap = plt.cm.get_cmap("Set1", len(od_unique))
od_color_map = {val: mcolors.to_hex(od_cmap(i)) for i, val in enumerate(od_unique)}

# --- Create folium map centered on first line ---
m = folium.Map(
    location=[sample_shortestpath_clean.geometry.iloc[0].centroid.y,
              sample_shortestpath_clean.geometry.iloc[0].centroid.x],
    zoom_start=14,
    tiles="CartoDB Positron"
)

# --- Add lines layer ---
folium.GeoJson(
    sample_shortestpath_clean,
    name="Shortest Paths",
    style_function=lambda feature: {
        "color": line_color_map[feature["properties"]["path_id"]],
        "weight": 3,
        "opacity": 0.8
    },
    tooltip=folium.GeoJsonTooltip(
        fields=["path_id", "osmid"],
        aliases=["Path ID:", "OSM ID:"],
        localize=True
    )
).add_to(m)

# --- Add points layer ---
folium.GeoJson(
    syn_points_gdf,
    name="Synthetic Points",
    marker=folium.CircleMarker(radius=2),  # optional styling
    tooltip=folium.GeoJsonTooltip(
        fields=["time_sec_sinceOrigin"],  # replace with a column you want to show
        aliases=["Point ID:"],
        localize=True
    ),
    style_function=lambda feature: {
        "color": "red",  # point color
        "fillColor": "red",
        "weight": 2,
        "fillOpacity": 0.8,
    }
).add_to(m)

# --- Add layer control ---
folium.LayerControl().add_to(m)

# --- Save and open map ---
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path)



#%% update code so that distance gets carried over to next segment
all_points = []
all_times_unix = []
all_times = []
all_osmids = []
all_speeds = []

unix_current_time = origin_unix_timestamp
current_time = 0
leftover_distance = 0  # distance carried over from previous segment

for idx, row in sample_shortestpath_speed.iterrows():
    line = row.geometry
    speed_mps = row.u_median_speed_ms_onOSMID / 3.6
    segment_length = line.length
    spacing = speed_mps * syn_sinterval  # distance between points

    # start at leftover_distance + spacing, skip first point if first segment
    distances = list(range(int(spacing - int(leftover_distance)), int(segment_length), int(spacing)))
    
    for d in distances:
        all_points.append(line.interpolate(d))
        all_times_unix.append(unix_current_time)
        unix_current_time += syn_sinterval
        all_times.append(current_time)
        current_time += syn_sinterval
        all_osmids.append(row.osmid)
        all_speeds.append(row.u_median_speed_ms_onOSMID)
    
    # compute leftover for next segment
    leftover_distance = segment_length - (distances[-1] if distances else 0)


syn_points_gdf = gpd.GeoDataFrame({
    "geometry": all_points,
    "unix": all_times_unix,
    "time_sec_sinceOrigin": all_times,
    "osmid": all_osmids,
    "speed_kmh": all_speeds
}, crs=sample_shortestpath_speed.crs)


syn_points_gdf # needs more attibutes
# what would be attributes that are missing?
# look at attributes of cloaked trajectories (the hsensitive points have not been removed yet)
# could look at gdf_orig_mapmatched.cloaking.unique() - sensitive are the points that will get cloaked
# does this have a shortest path od id? how do i link the new trajectories back to the raw ones






#%% map with legend
# add omid for each edge
import pandas as pd

# Count how often each osmid appears
counts = sample_shortestpath_clean["osmid"].value_counts()

# Add a counter for duplicates
sample_shortestpath_clean["dup_idx"] = (
    sample_shortestpath_clean.groupby("osmid").cumcount() + 1
)

# Build path_id: keep osmid if unique, otherwise add suffix
sample_shortestpath_clean["edge_id"] = sample_shortestpath_clean.apply(
    lambda row: str(row["osmid"]) if counts[row["osmid"]] == 1 else f"{row['osmid']}_{row['dup_idx']}",
    axis=1
)

# Drop helper column if not needed
sample_shortestpath_clean = sample_shortestpath_clean.drop(columns="dup_idx")



#%% static map with legend
#%% static map with CartoDB Positron basemap + legend

#%% for now: randomly remove 80/90% of the points to downsample
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import geopandas as gpd
import contextily as ctx
import matplotlib.lines as mlines
from matplotlib_scalebar.scalebar import ScaleBar
import string

import random

# --- Reproject GeoDataFrames to Web Mercator (EPSG:3857) ---
lines_gdf_proj = sample_shortestpath_clean.to_crs(3857)
points_gdf_proj_full = syn_points_gdf.to_crs(3857)

# --- Prepare line color map ---
unique_ids = lines_gdf_proj["edge_id"].unique()
line_cmap = plt.cm.get_cmap("tab20", len(unique_ids))
line_color_map = {uid: mcolors.to_hex(line_cmap(j)) for j, uid in enumerate(unique_ids)}

# --- Create figure with 2x4 grid ---
fig, axs = plt.subplots(2, 4, figsize=(20, 10))
axs = axs.flatten()

# Capital letters for subplot labels (A–H)
labels = list(string.ascii_uppercase)[:len(axs)]

# --- Plot each iteration ---
for i, (ax, label) in enumerate(zip(axs, labels), start=1):

    # set downsamling rate here to make it more random
    random_downsampling_per = random.uniform(10, 20)
    random_downsampling = random_downsampling_per/100

    # Take a random 20% sample of points
    syn_points_sampled = points_gdf_proj_full.sample(frac=random_downsampling, random_state=i).reset_index(drop=True)
    
    # or based on osmid:
    #syn_points_sampled = (
    #    points_gdf_proj_full
    #    .groupby("osmid", group_keys=False)  # keep it as a flat DataFrame
    #    .apply(lambda g: g.sample(frac=random_downsampling, random_state=i))
    #    .reset_index(drop=True)
    #)

    # Plot lines
    for uid, geom in zip(lines_gdf_proj["edge_id"], lines_gdf_proj.geometry):
        color = line_color_map[uid]
        gpd.GeoSeries([geom], crs=3857).plot(ax=ax, color=color, linewidth=25, zorder=1)

    # Plot points
    syn_points_sampled.plot(ax=ax, color="red", markersize=30, zorder=2)
    
    # Add basemap: only last subplot gets attribution
    ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron, crs=3857, attribution=f'{round(random_downsampling_per, 2)},% of points removed')


    # Add box label in upper-left corner
    ax.text(
        0.02, 0.98, f"{label}", transform=ax.transAxes,
        fontsize=16, fontweight='bold', va='top', ha='left',
        bbox=dict(facecolor='white', edgecolor='black', boxstyle='round,pad=0.3')
    )
    
    ax.set_axis_off()

# --- Add main figure title closer to grid ---
fig.suptitle(f"downsampled synthetic trajectories - random between 10 and 20% of originally 1-second interval points removed", 
             fontsize=16, y=0.92)

# --- Add combined legend at bottom with bigger font ---
handles = []
labels_legend = []

# Lines
for uid, color in line_color_map.items():
    handles.append(mlines.Line2D([], [], color=color, linewidth=3))
    labels_legend.append(f"edge {uid}")

# Points
point_handle = plt.scatter([], [], color="red", s=30)
handles.append(point_handle)
labels_legend.append("Synthetic Points")

fig.legend(
    handles, labels_legend, title="Legend",
    loc='lower center', ncol=6, fontsize=12, title_fontsize=14, frameon=True,
    bbox_to_anchor=(0.5, 0.03)
)

# --- Add scale bar to last subplot only ---
scalebar = ScaleBar(1, units="m", location='lower right', length_fraction=0.25)
axs[-1].add_artist(scalebar)

# --- Adjust layout ---
plt.tight_layout(rect=[0, 0.05, 1, 0.95])

# --- Save figure ---
output_grid_path = fr"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\synthetic_trajpoints\maps\synthetic_points_randomPercent10to20_grid_2x4.png"
plt.savefig(output_grid_path, dpi=300, bbox_inches="tight")
plt.show()




#%% apply this to the full df

# (0) only fill gap if shortest path is under 300m and time difference is under 1 hour, 
# otherwise split trajectory id and move on

# calculate length of shortest path
# Make sure the CRS is in meters for accurate length calculation
sample_shortestpath_speed = sample_shortestpath_speed.to_crs(epsg=2193)

# Compute length of each line segment
#sample_shortestpath_speed['segment_length_m'] = sample_shortestpath_speed.geometry.length # same as length which is already provided

# Compute total length per shortest_path_id_od
total_lengths = (
    sample_shortestpath_speed
    .groupby('shortest_path_id_od')['length']
    .sum()
    .rename('length_shortest_path')
)

# Merge back to the original GeoDataFrame
sample_shortestpath_speed = sample_shortestpath_speed.merge(
    total_lengths, left_on='shortest_path_id_od', right_index=True
)


#%% look at time
sample_shortestpath_speed['time_dif_shortest_path'] = (sample_shortestpath_speed['destination_unix_timestamp'] - sample_shortestpath_speed['origin_unix_timestamp'])
sample_shortestpath_speed['time_dif_shortest_path_o1h'] = sample_shortestpath_speed['time_dif_shortest_path'] > 3600
sample_shortestpath_speed.head()
# time_dif_shortest_path_o1h False, so can move on and fill trajectory
# otherwise would have to assign a new tid to all points after the destination point id t

#%% column with decistion on how to proceed (either split or fill)
sample_shortestpath_speed['nextStep'] = np.where(
    (sample_shortestpath_speed['time_dif_shortest_path_o1h']) &
    (sample_shortestpath_speed['length_shortest_path'] > 300),
    'split tid',
    'fill'
)
sample_shortestpath_speed.head()




#%%(1) get trajectory points on shorstest path - 1 sec interval
all_points = []
all_times_unix = []
all_times = []
unix_current_time = origin_unix_timestamp
current_time = 0

for idx, row in sample_shortestpath_speed.iterrows():
    line = row.geometry # looking at one lineString aka road segment
    speed_mps = row.u_median_speed_ms_onOSMID / 3.6
    segment_length = line.length # returns the total distance along the geometry --> crs must be in meters
    distances = list(range(0, int(segment_length), int(speed_mps * syn_sinterval)))
    
    for d in distances:
        all_points.append(line.interpolate(d)) # extracting coordinates along the line
        all_times_unix.append(unix_current_time)
        unix_current_time += syn_sinterval
        all_times.append(current_time)  
        current_time += syn_sinterval



syn_points_gdf = gpd.GeoDataFrame({
    "geometry": all_points,
    "unix": all_times_unix, # aka unix timestamp based on origin
    "time_sec_sinceOrigin": all_times, # both give the order of points, same as index would
}, crs=sample_shortestpath_speed.crs)

 # must add attributes of these trajectory points
syn_points_gdf['origin_point_id_t'] = sample_shortestpath_speed.origin_point_id_t.unique()[0]
syn_points_gdf['destination_point_id_t'] = sample_shortestpath_speed.destination_point_id_t.unique()[0]
syn_points_gdf['tid'] = sample_shortestpath_speed.tid.unique()[0]
syn_points_gdf['uid'] = sample_shortestpath_speed.uid.unique()[0]
syn_points_gdf['origin_unix_timestamp'] = sample_shortestpath_speed.uorigin_unix_timestampid.unique()[0]
syn_points_gdf['destination_unix_timestamp'] = sample_shortestpath_speed.destination_unix_timestamp.unique()[0]

    
   
#%%(2) randomly downsample

import random
import pandas as pd

def sample_per_group_random_fraction(df, group_col="shortestpath_odid", frac_min=0.1, frac_max=0.2):
    """
    Sample points from each group with a random fraction per group.
    
    Parameters:
    - df: GeoDataFrame or DataFrame with points
    - group_col: column to group by (e.g., 'shortestpath_odid')
    - frac_min: minimum fraction to keep
    - frac_max: maximum fraction to keep
    
    Returns:
    - sampled DataFrame
    """
    def sample_group(g):
        random_frac = random.uniform(frac_min, frac_max)
        return g.sample(frac=random_frac)
    
    sampled_df = df.groupby(group_col, group_keys=False).apply(sample_group).reset_index(drop=True)
    return sampled_df

# Example usage
syn_points_sampled = sample_per_group_random_fraction(points_gdf_proj_full, group_col="osmid")
syn_points_sampled = syn_points_sampled.sort_values(["shortestpath_odid", "unix"]).reset_index(drop=True)

print(syn_points_sampled.head())





#%%




#%% add syn points to trajectories gdf, update unix timestamps after destination
#%% then find next cloaked area, must update unix origin timestanps


#%% how to handle lists of osmids in the osmid column