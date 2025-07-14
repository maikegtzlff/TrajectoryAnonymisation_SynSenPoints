# %%
# Merge the mapmatched tracks with the matched_data to have mapmatched data and all the pollution data
import pickle
import geopandas as gpd
with open('R:/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie\output_Maike\linux/ubuntu_onetid_ngapipi_mapmatched_r50.pkl', 'rb') as f:
    mapmatched_data = pickle.load(f)
mapmatched_data

#%% Converting the mapmatched data to a gdf, handling invalid geometries
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

# Get the raw geometry list
raw_geoms = mapmatched_data['track_id']['match_geometry']

# Replace -9999 with None (null geometry)
cleaned_geoms = [g if isinstance(g, Point) else None for g in raw_geoms]

# Build the full DataFrame (keeping all rows)
mapmatched_data_df = {
    'filter_xy_tuple': mapmatched_data['track_id']['filter_xy_tuple'],
    'match_xy_tuple': mapmatched_data['track_id']['match_xy_tuple'],
    'match_geometry': cleaned_geoms,
    'match_distance': mapmatched_data['track_id']['match_distance']
}

# Create GeoDataFrame with possibly-null geometries
mapmatched_data_gdf = gpd.GeoDataFrame(mapmatched_data_df, geometry='match_geometry', crs="EPSG:4326")

mapmatched_data_gdf['geometry_failed'] = mapmatched_data_gdf['match_geometry'].isna()
mapmatched_data_gdf[mapmatched_data_gdf['geometry_failed']]



#%% Merge the mapmatched with the pollution data on filter_xy tuple which are the original coordinates
import ast
#Split the filter_xy_tuple into latitude and longitude
mapmatched_data_gdf['LONGITUDE_raw'], mapmatched_data_gdf['LATITUDE_raw'] = zip(*mapmatched_data_gdf['filter_xy_tuple'])
print(mapmatched_data_gdf.head())
mapmatched_data_gdf[mapmatched_data_gdf['geometry_failed']]



#%%Merge mapmatched_data_gdf and matched_data on filter_xy_tuple
gdf_orig = gpd.read_parquet("R:/Paper2_LinkingTrajectories/Data/output/cloaked/onetid/u_c_i_test_tid.parquet")

# add a filter_xy_tuple to matched_data based on the LONGITUDE AND LATITUDE COLUMN (allow for joining dataframes later)
gdf_orig["filter_xy_tuple"] = list(zip(gdf_orig["lng_4326"],gdf_orig["lat_4326"]))
gdf_orig.head()


#%% Join mapmatched_data_gdf and matched_data on filter_xy_tuple
#mapmatched_pollution_data = gdf_orig.merge(mapmatched_data_gdf, on = 'filter_xy_tuple', how = 'left') # geometry of original df, want matched geometry (I think)
mapmatched_pollution_data = mapmatched_data_gdf.merge(gdf_orig, on = 'filter_xy_tuple', how = 'left') # geometry of mapmacthed points
print(mapmatched_pollution_data.columns)
mapmatched_pollution_data.explore(tiles="CartoDB positron")

#%%
mapmatched_pollution_data.head()



#%% look at sensitive points (i.e., remove)
mapmatched_pollution_data.cloaking.unique() # array([None, 'sensitive'], dtype=object)



#%% look for points to connect - must be mapmatched
print(mapmatched_pollution_data.gap_label.unique()) # array([None, 'last', 'first'], dtype=object)
mapmatched_pollution_data[mapmatched_pollution_data["gap_label"].notna()]

#%% what if points that connects has not been map matched?
import pandas as pd
import numpy as np

# Step 1: Split into invalid rows (need nearest point)
invalid_rows = mapmatched_pollution_data[
    mapmatched_pollution_data["gap_label"].notna() &
    mapmatched_pollution_data["geometry_failed"]
]

# Step 2: Valid rows must have:
# - geometry_failed == False
# - cloaking == None (not 'sensitive', case-insensitive)
valid_rows = mapmatched_pollution_data[
    (mapmatched_pollution_data["geometry_failed"] == False) &
    (mapmatched_pollution_data["cloaking"].isna())
][["point_id_t"]].reset_index(drop=True)

valid_point_ids = valid_rows["point_id_t"].values.astype(int)

# Step 3: Define nearest function
def find_nearest_valid_point_id(row, valid_ids):
    if len(valid_ids) == 0:
        return np.nan
    diffs = np.abs(valid_ids - row["point_id_t"])
    return valid_ids[np.argmin(diffs)]

# Step 4: Apply the function
mapmatched_pollution_data.loc[invalid_rows.index, "nearest_valid_point_id"] = invalid_rows.apply(
    lambda row: find_nearest_valid_point_id(row, valid_point_ids),
    axis=1
)

#%%
mapmatched_pollution_data[mapmatched_pollution_data["nearest_valid_point_id"].notna()]
#%% assign gap label to new point
# Ensure the column exists
mapmatched_pollution_data["inherited_gap_label"] = None

# For each row with a nearest_valid_point_id, assign its gap_label to the target row
for _, row in mapmatched_pollution_data[
    mapmatched_pollution_data["nearest_valid_point_id"].notna()
].iterrows():
    gap_label = row["gap_label"]
    target_pid = row["nearest_valid_point_id"]
    
    if pd.notna(gap_label):
        mapmatched_pollution_data.loc[
            mapmatched_pollution_data["point_id_t"] == target_pid,
            "inherited_gap_label"
        ] = gap_label

#%%
mapmatched_pollution_data[mapmatched_pollution_data["inherited_gap_label"].notna()]

#%% finalising gap_labels
# Make sure all relevant columns exist
if "inherited_gap_label" not in mapmatched_pollution_data.columns:
    mapmatched_pollution_data["inherited_gap_label"] = None

# Define the condition mask explicitly
mask = (
    mapmatched_pollution_data["inherited_gap_label"].isna() &
    mapmatched_pollution_data["gap_label"].notna() &
    (mapmatched_pollution_data["geometry_failed"] == False)
)

# Apply the update
mapmatched_pollution_data.loc[mask, "inherited_gap_label"] = mapmatched_pollution_data.loc[mask, "gap_label"]

mapmatched_pollution_data[mapmatched_pollution_data["inherited_gap_label"].notna()]




###################### connect points
#%% identifying which last and first to connect - they are in the correct order/ the point ids that are closest to one another
#%% this might be tedious, but is the best approach I can come up with right now
import pandas as pd
def get_odpairs(df): 
    """
    input df must be map-matched
    returns list of dfs, each containing an origin and its matching destination
    """
    lasts = df[df['inherited_gap_label'] == 'last'].copy()
    origin_destination_list = []

    for i in range(len(lasts)):
        origin = lasts.iloc[[i]].copy()
        origin['OriginDestination'] = 'origin'

        destination_id = origin['next_point'].values[0] 
        destination = df[df['point_id_t'] == destination_id].copy()
        # if neareast_valid_point_id is not NaN, replace destination id with this id - otherwise geometry is not mapmatched
        if destination['nearest_valid_point_id'].notna().any():
            # update destination_id
            destination_id = destination['nearest_valid_point_id'].values[0] 
            destination = df[df['point_id_t'] == destination_id].copy()

        destination['OriginDestination'] = 'destination'

        combined = pd.concat([origin, destination], ignore_index=True)
        origin_destination_list.append(combined)
      

    return origin_destination_list

#%%
origindestination_l = get_odpairs(mapmatched_pollution_data)
#%%
origindestination_l[0]
#%%
origindestination_l[1]

#%%
origindestination_l[1].explore(tiles="CartoDB positron") # only one point? - because inherited_gaplabel is none




#%% run shortest path between first and last point
#%% Function that gives back the shortest path. It can have many origins and destinations
# based on https://github.com/bryanvallejo16/shortest-path-osm/blob/main/shortest_path_osm_updated_example.ipynb

import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point
import osmnx  as ox
import networkx as nx
import matplotlib.pyplot as plt

import warnings
warnings.filterwarnings('ignore')


def shortest_path(od_df, network = 'drive', local_crs = 2193):
    '''
    origin and destination <geodataframe> crs 4326 (crs gets updated), --> one row for origin, one for destination, one df per origin destination pair
    network <str> drive, bike, walk
    return shortest path <GeoDataFrame>
    '''
    
    convex = od_df.unary_union.convex_hull
    graph_extent = convex.buffer(0.02)
    
    # fetching graph
    graph = ox.graph_from_polygon(graph_extent, network_type= network)
    # Reproject the graph
    # graph_proj = ox.project_graph(graph) # estimates projected crs, why not set it to 2193 instead
    graph_proj = ox.project_graph(graph, to_crs=local_crs)
    
    # Get the GeoDataFrame
    edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
    # Get CRS info UTM
    #local_crs = edges.crs
    
    # sepearte origin destination pair into their own df
    origin = od_df[od_df['OriginDestination'] == 'origin']
    destination = od_df[od_df['OriginDestination'] == 'destination']
    
    
    # Reproject all data
    origin_proj = origin.to_crs(crs=local_crs)
    destination_proj = destination.to_crs(crs=local_crs)
    
    
    # nodes from the graph
    nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    # get nearest nodes
    closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
    closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]
    # find shortest routes between nodes
    # # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    # Create a LineString out of the route
    path = LineString(list(route_nodes.geometry.values))
    
    # result into  GeoDataFrame
    shortest_route = gpd.GeoDataFrame({'geometry': [path]}, geometry='geometry', crs=route_nodes.crs)  # or 'EPSG:2193' if in meters, # FINAL SHORTEST PATH
    
    # add attributes of points to connect
    shortest_route['uid'] = origin['uid'].unique()[0]
    shortest_route['tid'] = origin['tid'].unique()[0]
    shortest_route['origin_point_id_t'] = origin['point_id_t'].unique()[0]
    shortest_route['destination_point_id_t'] = destination['point_id_t'].unique()[0]
    shortest_route['shortest_path_id_od'] = shortest_route['origin_point_id_t'].astype('str') + '_' + shortest_route['destination_point_id_t'].astype('str') + '_' + shortest_route['uid']
    shortest_route['origin_point_id'] = origin['point_id'].unique()[0]
    shortest_route['destination_point_id'] = origin['point_id'].unique()[0]
    
    shortest_route['origin_match_geometry'] = origin['match_geometry'].unique()[0]
    shortest_route['destination_match_geometry'] = destination['match_geometry'].unique()[0]
    
    # add attributes of closest node
    shortest_route['osmid_closest_origin_node'] = closest_origin_node
    shortest_route['lon_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lon'].unique()[0]
    shortest_route['lat_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lat'].unique()[0]
    # want geometry in 4326
    nodes = nodes.to_crs(4326)
    shortest_route['geom4326_closest_origin_node'] = nodes.loc[[closest_origin_node]]['geometry'].unique()[0]
    
    shortest_route['osmid_closest_destination_node'] = closest_destination_node
    shortest_route['lon_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lon'].unique()[0]
    shortest_route['lat_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lat'].unique()[0]
    shortest_route['geom4326_closest_destination_node'] = nodes.loc[[closest_destination_node]]['geometry'].unique()[0]
    
    return(shortest_route) 

#%%
routes_l = []
for i in origindestination_l:
    route = shortest_path(i)
    routes_l.append(route)

#%%
shortest_path_df = pd.concat(routes_l) 
shortest_path_df


#%% map shortest path and mapmatched points to connect
m = origindestination_l[1].explore(tiles="CartoDB positron", marker_kwds={"color": "red"})
routes_l[1].explore(m=m, style_kwds={"color": "blue"})


#%% shortest path extends the origin/destination poin
# Might be easier to make sure the points on the line are between origin destination only