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

#% (1) are tomTom and AT network the same?
akl_speedlimits
TomTom_Ranui

#%% edges 'network'
import geopandas as gpd
edges_network = gpd.read_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui/Edges.parquet")
print(edges_network.crs)
edges_network.head()
#%%
import folium
import webbrowser

# make sure gdf are in 4326
akl_speedlimits = akl_speedlimits.to_crs(4326)
edges_network = edges_network.to_crs(4326)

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

# Add first GeoDataFrame (blue, semi-transparent)
folium.GeoJson(
    akl_speedlimits,
    name="akl_speedlimits",
    style_function=lambda x: {
        "color": "blue",
        "weight": 3,
        "opacity": 0.6
    }
).add_to(m)

# Add second GeoDataFrame (red, semi-transparent)
folium.GeoJson(
    TomTom_Ranui,
    name="TomTom_Ranui",
    style_function=lambda x: {
        "color": "red",
        "weight": 3,
        "opacity": 0.6
    }
).add_to(m)




# Add a layer control so you can toggle visibility
folium.LayerControl().add_to(m)

# Save and open
map_path = "map.html"
m.save(map_path)
webbrowser.open(map_path) # not an exact match, i.e., both have to be added to osrm edges individually



#%% NETWORK ALIGNMENT
# Ensure same CRS
edges_network = edges_network.to_crs(2193)
TomTom_Ranui = TomTom_Ranui.to_crs(edges_network.crs)
akl_speedlimits = akl_speedlimits.to_crs(edges_network.crs)

# rename colummns for easier understanding
TomTom_Ranui = TomTom_Ranui.add_prefix("TT_")
akl_speedlimits = akl_speedlimits.add_prefix("AT_")

# set geometry now that column names have changed
TomTom_Ranui = TomTom_Ranui.set_geometry("TT_geometry")
akl_speedlimits = akl_speedlimits.set_geometry("AT_geometry") 

print(TomTom_Ranui.crs)
print(akl_speedlimits.crs)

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
num_matched = TomTom_Ranui_matched['edge_id'].notna().sum()
num_unmatched = TomTom_Ranui_matched['edge_id'].isna().sum()

pct_matched = (num_matched / num_total) * 100
pct_unmatched = (num_unmatched / num_total) * 100

print(f"Matched rows: {num_matched} ({pct_matched:.1f}%)")
print(f"Unmatched rows: {num_unmatched} ({pct_unmatched:.1f}%)") # 0%

#%%
num_total = len(akl_speedlimits_matched)
num_matched = akl_speedlimits_matched['edge_id'].notna().sum()
num_unmatched = akl_speedlimits_matched['edge_id'].isna().sum()

pct_matched = (num_matched / num_total) * 100
pct_unmatched = (num_unmatched / num_total) * 100

print(f"Matched rows: {num_matched} ({pct_matched:.1f}%)")
print(f"Unmatched rows: {num_unmatched} ({pct_unmatched:.1f}%)") # 0%

#%% look at the matched ones
TomTom_Ranui_matched.head()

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
TT_edge_counts = TomTom_Ranui_matched.groupby('TT_Id')['edge_id'].nunique().reset_index()
TT_edge_counts.rename(columns={'edge_id': 'n_unique_edge_ids'}, inplace=True)
TT_edge_counts.head()
#%%
# AT_OBJECTID is the segment id
AT_edge_counts = akl_speedlimits_matched.groupby('AT_OBJECTID')['edge_id'].nunique().reset_index()
AT_edge_counts.rename(columns={'edge_id': 'n_unique_edge_ids'}, inplace=True)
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
s_akl_speedlimits_matched_edges = s_akl_speedlimits_matched.edge_id.unique()
s_edges = edges_network[edges_network['edge_id'].isin(s_akl_speedlimits_matched_edges)]
s_edges



#%% map these
import matplotlib.pyplot as plt
import contextily as ctx
import matplotlib.cm as cm
import matplotlib.colors as mcolors

# Ensure CRS is Web Mercator
s_edges = s_edges.to_crs(epsg=3857)
s_akl_speedlimits_matched = s_akl_speedlimits_matched.to_crs(epsg=3857)

# Generate a color map for unique edge_ids
unique_edges = s_edges["edge_id"].unique()
colormap = cm.get_cmap("tab20", len(unique_edges))
edge_to_color = {eid: mcolors.to_hex(colormap(i)) for i, eid in enumerate(unique_edges)}

# Map colors to the dataframe
s_edges["color"] = s_edges["edge_id"].map(edge_to_color)

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Plot s_edges colored by edge_id
s_edges.plot(ax=ax, color=s_edges["color"], linewidth=2, alpha=0.7, label="S-edges")

# Overlay the speedlimits (in red)
s_akl_speedlimits_matched.plot(ax=ax, color="black", linewidth=2, alpha=0.6, label="Speedlimits")

# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title("edge ids and matching AT network")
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
print(match_percent) # pretty much 50/%=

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
s_fm_akl_speedlimits_matched_edges = s_fm_akl_speedlimits_matched.edge_id.unique()
s_fm_edges = edges_network[edges_network['edge_id'].isin(s_akl_speedlimits_matched_edges)]
s_fm_edges


#%%
# Ensure CRS is Web Mercator
s_fm_edges = s_fm_edges.to_crs(epsg=3857)
s_fm_akl_speedlimits_matched = s_fm_akl_speedlimits_matched.to_crs(epsg=3857)

# Generate a color map for unique edge_ids
unique_edges = s_fm_edges["edge_id"].unique()
colormap = cm.get_cmap("tab20", len(unique_edges))
edge_to_color = {eid: mcolors.to_hex(colormap(i)) for i, eid in enumerate(unique_edges)}

# Map colors to the dataframe
s_fm_edges["color"] = s_fm_edges["edge_id"].map(edge_to_color)

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Plot s_edges colored by edge_id
s_fm_edges.plot(ax=ax, color=s_fm_edges["color"], linewidth=2, alpha=0.7, label="S-edges")

# Overlay the speedlimits (in black)
s_fm_akl_speedlimits_matched.plot(ax=ax, color="black", linewidth=2, alpha=0.1, label="Speedlimits")

# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title("edge ids and matching AT network")
ax.axis("off")
ax.legend()
plt.show()

# matched edges are not even close to the black speed limit segment! 
# even though matching distance said 0

#%% show the matching ones
s_true_match = s_fm_akl_speedlimits_matched[s_fm_akl_speedlimits_matched['match_correct'] == True]
s_true_match_edges = s_true_match.edge_id.unique()
s_fm_true_edges = edges_network[edges_network['edge_id'].isin(s_true_match_edges)]
s_fm_true_edges
#%%
s_true_match.plot()
#%%
s_fm_true_edges.plot()

#%%
# Ensure CRS is Web Mercator
s_fm_true_edges = s_fm_true_edges.to_crs(epsg=3857)
s_true_match = s_true_match.to_crs(epsg=3857)

# Generate a color map for unique edge_ids
unique_edges = s_fm_true_edges["edge_id"].unique()
colormap = cm.get_cmap("tab20", len(unique_edges))
edge_to_color = {eid: mcolors.to_hex(colormap(i)) for i, eid in enumerate(unique_edges)}

# Map colors to the dataframe
s_fm_true_edges["color"] = s_fm_true_edges["edge_id"].map(edge_to_color)

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Overlay the speedlimits (in black)
s_true_match.plot(ax=ax, color="black", linewidth=16, alpha=0.1, label="Speedlimits")

# Plot s_edges colored by edge_id
s_fm_true_edges.plot(ax=ax, color=s_fm_true_edges["color"], linewidth=4, alpha=1, label="edges")



# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title("edge ids and matching AT network")
ax.axis("off")
ax.legend()
plt.show()

#%% what happens if i only take the ones where names match? are all segnents assigned?
# intersted in nunqiue AT_OBJECTID - same?
print(akl_speedlimits.AT_OBJECTID.nunique())
print(akl_speedlimits_matched[akl_speedlimits_matched['match_correct']== True].AT_OBJECTID.nunique()) 
# only 46, 60 akl speedlimits not matched to edges

#%% look at the false matches
match_false_ATgeom = akl_speedlimits_matched[akl_speedlimits_matched['match_correct']== False] # or just accept that not all AT segments can be matched succesfully
print(match_false_ATgeom.head(1))
match_false_ATgeom.head(1).plot()
#%%
import geopandas as gpd
from shapely import wkt

# Convert WKT strings to actual geometry
#match_false_ATgeom['geom_wkt'] = match_false_ATgeom['geom_wkt'].apply(wkt.loads)

# Set geometry and CRS
match_false_edgesgeom = match_false_ATgeom.set_geometry('geom_wkt')
match_false_edgesgeom = match_false_edgesgeom.set_crs(epsg=2193)  # or whatever CRS you want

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
#%%

import os
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import contextily as ctx

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\AT_network_alignment\maps_intersection"
os.makedirs(output_folder, exist_ok=True)

for i in match_false_ATgeom.AT_OBJECTID.unique():
    # Select rows
    gdf1 = match_false_ATgeom[match_false_ATgeom['AT_OBJECTID'] == i]
    gdf2 = match_false_edgesgeom[match_false_edgesgeom['AT_OBJECTID'] == i]

    match_True_ATgeom = akl_speedlimits_matched[akl_speedlimits_matched['match_correct'] == True] 
    match_True_edgesgeom = match_True_ATgeom.set_geometry('geom_wkt').set_crs(epsg=2193)  
    gdf4 = match_True_edgesgeom[match_True_edgesgeom['AT_OBJECTID'] == i]

    # Plot
    fig, ax = plt.subplots(figsize=(10, 10))
    gdf1.plot(ax=ax, color='red', marker='o', linewidth=8)
    gdf2.plot(ax=ax, color='blue', marker='x', linewidth=4)
    gdf4.plot(ax=ax, color='green', marker='x', linewidth=4)

    # Annotate intersection lengths for gdf1
    for idx, row in gdf1.iterrows():
        x, y = row['geom_wkt'].centroid.x, row['geom_wkt'].centroid.y
        ax.text(x, y, f"{row['intersection_length']:.1f}", color='black', fontsize=10, ha='center')

    # Add basemap (convert to Web Mercator for contextily)
    gdf1_web = gdf1.to_crs(epsg=3857)
    ax.set_aspect('equal')
    ctx.add_basemap(ax, crs=gdf1_web.crs.to_string(), source=ctx.providers.CartoDB.Positron)

    # Custom legend
    legend_elements = [
        Line2D([0], [0], marker='o', color='red', label='ATgeom', markersize=10, linestyle=''),
        Line2D([0], [0], marker='x', color='blue', label='Edgesgeom - false', markersize=10, linestyle=''),
        Line2D([0], [0], marker='x', color='green', label='Edgesgeom - true', markersize=10, linestyle=''),
    ]
    ax.legend(handles=legend_elements, loc='best')

    ax.set_title(f"Comparison of ATgeom and Edgesgeom - {i}")

    # Save figure
    output_path = os.path.join(output_folder, f"comparison_AT_OBJECTID_{i}.png")
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)  # free memory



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




#%%
import os
import matplotlib.pyplot as plt

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\AT_network_alignment\maps_intersection"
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

    # Plot with wider figure for table
    fig, ax = plt.subplots(figsize=(14, 6))  # wider to fit table

    # Plot GeoDataFrames
    gdf1.plot(ax=ax, color='red', marker='o', label='ATgeom', linewidth=8)
    gdf2.plot(ax=ax, color='blue', marker='x', label='Edgesgeom - false', linewidth=4)
    gdf3.plot(ax=ax, color='green', marker='x', label='Edgesgeom - true', linewidth=4)

    # Add basemap
    ax.set_aspect('equal')
    ctx.add_basemap(ax, crs=gdf1.crs.to_string(), source=ctx.providers.CartoDB.Positron)
    ax.legend()
    ax.set_title(f"Comparison of ATgeom and Edgesgeom - {i}")

    # Create a table of gdf2 attributes based on edge_id
    table_data = gdf2[['edge_id', 'intersection_length_buffered']].copy()
    table_data.reset_index(drop=True, inplace=True)
    
    # Add table to the right of the plot
    table_ax = fig.add_axes([0.75, 0.1, 0.2, 0.8])  # [left, bottom, width, height]
    table_ax.axis('off')
    table_ax.table(cellText=table_data.values,
                   colLabels=table_data.columns,
                   cellLoc='center',
                   loc='center')

    # Save figure
    output_path = os.path.join(output_folder, f"comparison_AT_OBJECTID_{i}.png")
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)


#%% add info for gdf3
match_false_edgesgeom
buffer_size = 0.1  # meters, adjust as needed
akl_speedlimits_matched['intersection_length_buffered'] = akl_speedlimits_matched.apply(
    lambda row: row['AT_geometry'].buffer(buffer_size).intersection(row['geom_wkt'].buffer(buffer_size)).length, axis=1
)
akl_speedlimits_matched['intersection_length_buffered'].unique()

#%%
import os
import matplotlib.pyplot as plt

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\AT_network_alignment\maps_intersection"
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
    table_data2 = gdf2[['edge_id', 'intersection_length_buffered']].copy()
    table_data2['intersection_length_buffered'] = table_data2['intersection_length_buffered'].round(2)
    table_data2.reset_index(drop=True, inplace=True)

    # Prepare table for gdf3 (edges match True), rounding values to 2 decimals
    table_data3 = gdf3[['edge_id', 'intersection_length_buffered']].copy()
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
        table_ax2.set_title("gdf2: Edge match False", fontweight='bold')

    # Table for gdf3 (Edges match True)
    if len(table_data3) > 0:
        table_ax3 = fig.add_axes([0.7, 0.1, 0.25, 0.35])
        table_ax3.axis('off')
        table_ax3.table(cellText=table_data3.values,
                        colLabels=table_data3.columns,
                        cellLoc='center',
                        loc='center')
        table_ax3.set_title("gdf3: Edge match True", fontweight='bold')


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
# 14523 - 11m intersect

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
akl_speedlimits_matched_final['geom_wkt'] = akl_speedlimits_matched_final['geom_wkt'].apply(lambda g: g.wkt if g is not None else None)
akl_speedlimits_matched_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats/akl_speedlimits_edgesAssigned.parquet")






###############
#%% now do the same filtering for TomTom
import numpy as np

TomTom_Ranui_matched['match_correct'] = np.where(
    TomTom_Ranui_matched['TT_StreetName'] == TomTom_Ranui_matched['name'],
    True,
    False
)

match_percent = TomTom_Ranui_matched['match_correct'].value_counts(normalize=True) * 100
print(match_percent) # only 11% are false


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

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\TT_network_alignment\maps_intersection"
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
    table_data2 = gdf2[['edge_id', 'intersection_length_buffered']].copy()
    table_data2['intersection_length_buffered'] = table_data2['intersection_length_buffered'].round(2)
    table_data2.reset_index(drop=True, inplace=True)

    # Prepare table for gdf3 (edges match True), rounding values to 2 decimals
    table_data3 = gdf3[['edge_id', 'intersection_length_buffered']].copy()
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
        table_ax2.set_title("gdf2: Edge match False", fontweight='bold')

    # Table for gdf3 (Edges match True)
    if len(table_data3) > 0:
        table_ax3 = fig.add_axes([0.7, 0.1, 0.25, 0.35])
        table_ax3.axis('off')
        table_ax3.table(cellText=table_data3.values,
                        colLabels=table_data3.columns,
                        cellLoc='center',
                        loc='center')
        table_ax3.set_title("gdf3: Edge match True", fontweight='bold')


    # Save figure
    output_path = os.path.join(output_folder, f"comparison_TT_Id_{i}.png")
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)

#%% looks like some of the rtue matches are actually false?
# 34482
# must have mnixed uzp true and false in code

#%% look at the True assignments
import os
import matplotlib.pyplot as plt

output_folder = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\TT_network_alignment\maps_True"
os.makedirs(output_folder, exist_ok=True)


match_true_TTgeom = TomTom_Ranui_matched[TomTom_Ranui_matched['match_correct']== True] 
TT_match_true_edgesgeom = match_true_TTgeom.set_geometry('geom_wkt')
TT_match_true_edgesgeom = TT_match_true_edgesgeom.set_crs(epsg=2193) 
print(TT_match_true_edgesgeom.geometry)
print(match_true_TTgeom.geometry)


print(match_true_TTgeom.match_correct.unique()) # only making these maps for network alignmnet that are seemingly incorrect

for i in match_true_TTgeom.TT_Id.unique():
    # Select rows
    gdf1 = match_true_TTgeom[match_true_TTgeom['TT_Id'] == i]
    gdf2 = TT_match_true_edgesgeom[TT_match_true_edgesgeom['TT_Id'] == i]

    #match_True_TTgeom = TomTom_Ranui_matched[TomTom_Ranui_matched['match_correct'] == True] 
    #match_True_edgesgeom = match_True_TTgeom.set_geometry('geom_wkt') # why set this to the edges geom?
    #match_True_edgesgeom = match_True_edgesgeom.set_crs(epsg=2193)  
    #gdf3 = match_True_edgesgeom[match_True_edgesgeom['TT_Id'] == i]
    #gdf3 = match_True_TTgeom[match_True_TTgeom['TT_Id'] == i]


    # Transform to Web Mercator
    gdf1 = gdf1.to_crs(epsg=3857)
    gdf2 = gdf2.to_crs(epsg=3857)
    #gdf3 = gdf3.to_crs(epsg=3857)

    # Plot with wider figure for two tables
    fig, ax = plt.subplots(figsize=(18, 6))  # wider to fit both tables

    # Plot GeoDataFrames
    gdf1.plot(ax=ax, color='red', marker='o', label='TTgeom', linewidth=8)
    #gdf2.plot(ax=ax, color='blue', marker='x', label='Edgesgeom - false', linewidth=4)
    #gdf3.plot(ax=ax, color='green', marker='x', label='Edgesgeom - true', linewidth=4)
    gdf2.plot(ax=ax, color='green', marker='x', label='Edgesgeom - true', linewidth=4)


    # Add basemap
    ax.set_aspect('equal')
    ctx.add_basemap(ax, crs=gdf1.crs.to_string(), source=ctx.providers.CartoDB.Positron)
    ax.legend()
    ax.set_title(f"Comparison of TTgeom and Edgesgeom - {i}")

    # Prepare table for gdf2 (edges match False), rounding values to 2 decimals
    table_data2 = gdf2[['edge_id', 'intersection_length_buffered']].copy()
    table_data2['intersection_length_buffered'] = table_data2['intersection_length_buffered'].round(2)
    table_data2.reset_index(drop=True, inplace=True)

    # Prepare table for gdf3 (edges match True), rounding values to 2 decimals
    #table_data3 = gdf3[['edge_id', 'intersection_length_buffered']].copy()
    #table_data3['intersection_length_buffered'] = table_data3['intersection_length_buffered'].round(2)
    #table_data3.reset_index(drop=True, inplace=True)

    # Table for gdf2 (Edges match False)
    if len(table_data2) > 0:
        table_ax2 = fig.add_axes([0.7, 0.55, 0.25, 0.35])
        table_ax2.axis('off')
        table_ax2.table(cellText=table_data2.values,
                        colLabels=table_data2.columns,
                        cellLoc='center',
                        loc='center')
        table_ax2.set_title("gdf2: Edge match False", fontweight='bold')

    # Table for gdf3 (Edges match True)
    #if len(table_data3) > 0:
    #    table_ax3 = fig.add_axes([0.7, 0.1, 0.25, 0.35])
    #    table_ax3.axis('off')
    #    table_ax3.table(cellText=table_data3.values,
    #                    colLabels=table_data3.columns,
    #                    cellLoc='center',
    #                    loc='center')
    #    table_ax3.set_title("gdf3: Edge match True", fontweight='bold')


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
TomTom_Ranui_matched_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats/TomTom_edgesAssigned.parquet")


#%% get median speed per edge
TomTom_Ranui_matched_final_counts = (
    TomTom_Ranui_matched_final
    .groupby("edge_id")["TT_Id"]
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
    .groupby("edge_id")["AT_OBJECTID"]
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
akl_more_than_one_id = akl_more_than_one.edge_id.unique()

akl_more_than_one_id_df = akl_speedlimits_matched_final[akl_speedlimits_matched_final['edge_id'].isin(akl_more_than_one_id)]

# For each edge_id, check if all AT_ns_speed_limit values are the same
check_speed_limits = (
    akl_more_than_one_id_df
    .groupby("edge_id")["AT_ns_speed_limit"]
    .nunique()
    .reset_index(name="unique_speed_limit_count")
)

# Add a flag for whether they are the same
check_speed_limits["same_speed_limit"] = check_speed_limits["unique_speed_limit_count"] == 1
check_speed_limits # some have different speed limits, this is problematic

#%%
check_speed_limits_id_same_l = check_speed_limits[check_speed_limits['same_speed_limit']==True].edge_id.unique()
check_speed_limits_id_same_l # can drop one of the duplicates as speed is the same
#%%
check_speed_limits_id_diff_l = check_speed_limits[check_speed_limits['same_speed_limit']==False].edge_id.unique()
check_speed_limits_id_diff_l

check_speed_limits_id_diff_df = akl_speedlimits_matched_final[akl_speedlimits_matched_final['edge_id'].isin(check_speed_limits_id_diff_l)]
check_speed_limits_id_diff_df = check_speed_limits_id_diff_df.sort_values("edge_id")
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
    akl_speedlimits_matched_final[~akl_speedlimits_matched_final['edge_id'].isin(edge_ids_to_simplify)],
    akl_speedlimits_matched_final[akl_speedlimits_matched_final['edge_id'].isin(edge_ids_to_simplify)]
        .drop_duplicates('edge_id', keep='first')
])

# ---- 2. Remove rows by AT_OBJECTID ----
akl_speedlimits_matched_final_final = akl_speedlimits_matched_final_final[
    ~akl_speedlimits_matched_final_final['AT_OBJECTID'].isin(object_ids_to_remove)
]
#%%
print(len(akl_speedlimits_matched_final_final) == akl_speedlimits_matched_final_final.edge_id.nunique())
#%% export 
akl_speedlimits_matched_final_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats/akl_speedlimits_edgesAssigned.parquet")
# only interested in edge_id and AT_ns_speed_limit


#### TomTom ####
#%% add speed data to TomTom network and clean up edges as needed
TomTom_Ranui_matched_final.head()
# multiple copies of the same edge_id 
# allow joins to all --> one to many
# left side (edges network, master) has unique edge_id, right side (TomTom) has edge_id duplicates
# left joing because we only want data for edges in Ranui

#%% might be different for each hourly df, so get edge_id by hour first and then create one master TomTom df
akl_0_16_00 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_16_00-17_00_3.dbf")  # uses the .dbf internally for attributes

#%% reduce columns to columns of interest only
# akl_0_16_00
#Id - Value used for linking the additional DBF files per time set to the Shapefile
#AvgSp - The arithmetic average speed for this time period (kph)
#HvgSp - The harmonic average speed for this time period (kph)
#MedSp - The median speed for this time period (kph)
#SdSp - The standard deviation of the speed for this time period
#Hits - The number of measurements used for calculation

TomTom_s_cols_to_keep = ['Id', 'AvgSp', 'HvgSp', 'MedSp', 'SdSp', 'Hits']
TomTom_s_cols_to_keep_prefixed = [f"CS4_{item}" for item in TomTom_s_cols_to_keep]
akl_0_16_00 = akl_0_16_00[TomTom_s_cols_to_keep_prefixed]
akl_0_16_00.columns

#%%
print(TomTom_Ranui_matched_final.columns)
TomTom_e_cols_to_keep = ['TT_Id', 'TT_Length', 'TT_SpeedLimit', 'TT_StreetName', 'TT_geometry', 'geom_wkt', 'edge_id', 'dist_to_master']
TomTom_Ranui_matched_final = TomTom_Ranui_matched_final[TomTom_e_cols_to_keep]

#%% 
print(len(TomTom_Ranui_matched_final) == TomTom_Ranui_matched_final.TT_Id.nunique())
# false, aka not the same length?!
print(len(TomTom_Ranui_matched_final)) # 694
print(TomTom_Ranui_matched_final.TT_Id.nunique()) # 250
print(TomTom_Ranui_matched_final.edge_id.nunique()) # 148
TomTom_Ranui_matched_final.groupby(["TT_Id", "edge_id"]).ngroups # same as length of df
# same TT_Id assigned to multiple edge id
# must keep all TT_id for now
# work through TT_id dfs by hour, cannot combined them all/ caclulate means first before combining them all

#%% many to one join
print(len(TomTom_Ranui_matched_final))
TomTom_Ranui_matched_final_akl_0_16_00 = TomTom_Ranui_matched_final.merge(akl_0_16_00, left_on='TT_Id', right_on= 'CS4_Id', how='left')
print(len(TomTom_Ranui_matched_final_akl_0_16_00)) # should be the same as before, yes
TomTom_Ranui_matched_final_akl_0_16_00.head()

#%% now calculate averages per edge_id, then drop duplicate edge ids and only keep the columns with median speeds
# information of interest now: edge_id and the speed values

#TomTom_s_cols_to_keep_prefixed # cols to median
TomTom_Ranui_matched_final_akl_0_16_00_medianedge = TomTom_Ranui_matched_final_akl_0_16_00.groupby("edge_id")[TomTom_s_cols_to_keep_prefixed].median().reset_index()
TomTom_Ranui_matched_final_akl_0_16_00_medianedge.columns = [col if col == "edge_id" else "me_1617_" + col for col in TomTom_Ranui_matched_final_akl_0_16_00_medianedge.columns]

TomTom_Ranui_matched_final_akl_0_16_00_medianedge
#%% export this
TomTom_Ranui_matched_final_akl_0_16_00_medianedge.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats/TomTom_Ranui_matched_akl_0_16_00_medianedge.parquet", index=False)




#%% now do this for every hour 
akl_7 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_7_00-8_00_0.dbf")  # uses the .dbf internally for attributes
akl_7.columns

#%% 
def get_TomTom_SpeedOnEdges(network_df, speed_df, right_merge_on, time_hour, hour_prefix, outputname):

    # only keep speed columns of interest
    TomTom_s_cols_to_keep = ['Id', 'AvgSp', 'HvgSp', 'MedSp', 'SdSp', 'Hits']
    TomTom_s_cols_to_keep_prefixed = [f"{hour_prefix}_{item}" for item in TomTom_s_cols_to_keep]
    speed_df = speed_df[TomTom_s_cols_to_keep_prefixed]

    # many to one join
    network_df_speed = network_df.merge(speed_df, left_on='TT_Id', right_on= right_merge_on, how='left')
    print(len(network_df_speed) == len(network_df)) # should be the same as before, yes

    # now calculate averages per edge_id, then drop duplicate edge ids and only keep the columns with median speeds
    # information of interest now: edge_id and the speed values
    network_df_speed_medianedge = network_df_speed.groupby("edge_id")[TomTom_s_cols_to_keep_prefixed].median().reset_index()
    network_df_speed_medianedge.columns = [col if col == "edge_id" else f"me_{time_hour}_" + col for col in network_df_speed_medianedge.columns]

    # export this
    network_df_speed_medianedge.to_parquet(fr"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats/TomTom_Ranui_matched_{outputname}_medianedge.parquet", index=False)

    return(network_df_speed_medianedge)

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
akl_8 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_8_00-9_00_1.dbf")  # uses the .dbf internally for attributes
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
akl_12 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_12_00-13_00_2.dbf")  # uses the .dbf internally for attributes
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
akl_17 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_17_00-18_00_4.dbf")  # uses the .dbf internally for attributes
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
akl_20 = gpd.read_file(r"d:\Paper2\data\TomTom_AKL\jobs_6954152_results_akl.shapefile\akl_0_20_00-21_00_5.dbf")  # uses the .dbf internally for attributes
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
                        TomTom_Ranui_matched_final_akl_0_16_00_medianedge, 
                        TomTom_Ranui_matched_final_akl_17_medianedge, 
                        TomTom_Ranui_matched_final_akl_20_medianedge]

TomTom_speedsedges_final = reduce(lambda left, right: left.merge(right, on="edge_id"), TomTom_speedsedges_l)

TomTom_speedsedges_final
#%%
TomTom_speedsedges_final.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats/TomTom_Ranui_matched_alltimes_medianedge.parquet", index=False)



################################
################################
################################
# build synthetic trajectories #
#%% dfs to look up speed
import pandas as pd

# Read TomTom median edge speeds
TomTom_speedsedges_final = pd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\TomTom_Ranui_matched_alltimes_medianedge.parquet"
)

# Read Auckland speed limits
akl_speedlimits_matched_final_final = pd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\akl_speedlimits_edgesAssigned.parquet"
)

# Read average speeds by osmid
avg_speed_by_osmid_final = pd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\avg_speed_by_osmid_final.parquet"
)

# Read average speeds by user
u_avg_speed_by_uid_lookup = pd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_speed_stats\u_avg_speed_by_uid_lookup.parquet"
)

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
Ranui_sen_shortestroute.columns # no edge-id...

#%%
print(len(Ranui_sen_shortestroute))
print(Ranui_sen_shortestroute.shortest_path_id_od.nunique())
print(Ranui_sen_shortestroute.osmid.nunique())

# Number of unique row-wise combinations of shortest_path_id_od and osmid
unique_combos = Ranui_sen_shortestroute[["shortest_path_id_od", "osmid"]].drop_duplicates()
num_unique_combos = len(unique_combos)

print("Total rows:", len(Ranui_sen_shortestroute))
print("Unique shortest_path_id_od:", Ranui_sen_shortestroute.shortest_path_id_od.nunique())
print("Unique osmid:", Ranui_sen_shortestroute.osmid.nunique())
print("Unique (shortest_path_id_od, osmid) combinations:", num_unique_combos) # not the same as length of odf

#%% must add edge_id
# Count of unique osmid values per shortest_path_id_od
osmid_counts = Ranui_sen_shortestroute.groupby("shortest_path_id_od")["osmid"].nunique().reset_index()

# Rename the column for clarity
osmid_counts = osmid_counts.rename(columns={"osmid": "unique_osmid_count"})

print(osmid_counts.head())
# multiple osmids making up one shortest path --> looking at edges 

#%% are there strings for osmids
Ranui_sen_shortestroute.osmid.unique() # yes but they have coma not ,
#%%

#%%
# (1a) split the 'osmid' strings by '_'
# remove brackets and spaces, then split on commas
Ranui_sen_shortestroute['osmid_split'] = Ranui_sen_shortestroute['osmid'].str.strip("[]").str.replace(" ", "").str.split(',')
# (1b) explode the list so each value gets its own row
Ranui_sen_shortestroute_osmidfixed = Ranui_sen_shortestroute.explode('osmid_split')
# (1c) Replace the original osmid column with the exploded values and drop helper column
Ranui_sen_shortestroute_osmidfixed = Ranui_sen_shortestroute_osmidfixed.drop(columns=['osmid']).rename(columns={'osmid_split': 'osmid'}).reset_index(drop=True)

# (2) add final osm id taking goemetry into account
# (2a) geom to WKT for hashing
Ranui_sen_shortestroute_osmidfixed['geom_wkt'] = Ranui_sen_shortestroute_osmidfixed['geometry'].apply(lambda x: x.wkt)
# (2b) create a unique string
Ranui_sen_shortestroute_osmidfixed['edge_id'] = Ranui_sen_shortestroute_osmidfixed.groupby(['osmid', 'geom_wkt']).ngroup()
# (2c) add original osmid back
Ranui_sen_shortestroute_osmidfixed['edge_id'] = Ranui_sen_shortestroute_osmidfixed['osmid'].astype(str) + '_' + Ranui_sen_shortestroute_osmidfixed['edge_id'].astype(str)
Ranui_sen_shortestroute_osmidfixed[['osmid', 'geometry', 'edge_id']].head()

#%% edge_id suffix might not be the same when code is applied to different dfs
#ngroup() assigns numbers based on the order pandas sees the groups in that specific DataFrame.
#So in DF1, (28742471, geometryX) might become group 158,
#but in DF2, if groups are encountered in a different order, it might become 23, 201, or anything else.

# should've used
#import hashlib
#all_edges_osmidfixed['edge_id'] = (
#    all_edges_osmidfixed['osmid'].astype(str) + "_" +
#    all_edges_osmidfixed['geom_wkt'].apply(lambda g: hashlib.sha1(g.encode()).hexdigest()[:8])
#)

#%% ENSURE THAT EDGE_ID IS THE SAME ACROSS ALL DF
# how? compare edge id and geometry?
# can't, did not export the edge_id geometry for TomTom and AT,  neither do the speed dfs!

# for now, compare speed and edges ids
print(Ranui_sen_shortestroute_osmidfixed.edge_id.nunique())
print(avg_speed_by_osmid_final.edge_id.nunique()) # more unique edge_ids than the shortest routes
print(u_avg_speed_by_uid_lookup.edge_id.nunique())

# 


#%%
sample_shortestpath = Ranui_sen_shortestroute_osmidfixed[Ranui_sen_shortestroute_osmidfixed['shortest_path_id_od'] == Ranui_sen_shortestroute_osmidfixed['shortest_path_id_od'].unique()[0]]
sample_shortestpath
# 5 egdes making up this shortest path
# in this case only one osmid per edge

#%% look at a shortest path with multiple osmids and decide how to go from there

print(Ranui_sen_shortestroute['osmid'].unique())
#vs 
print(Ranui_sen_shortestroute_osmidfixed['osmid'].unique()) where osmids are now split. 
#%% adding synthetic trajectories to shortest path
# geometry is the line string to add points to
# length of shortest path:
# uid to look speed up for: 'uid'
# edge ids of interest
