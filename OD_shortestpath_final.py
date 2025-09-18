#%% load data and libaries
import geopandas as gpd
import pandas as pd

gdf = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\od_df.parquet")


print(gdf.geometry)
print(gdf.crs)
gdf.head()

#%% add uid and unix_timetsamp
#%% add uid and timestamp
# Make sure the column is string
gdf['point_id'] = gdf['point_id'].astype(str)

# Split into two columns
gdf[['uid', 'unix_timestamp']] = gdf['point_id'].str.split('_', n=1, expand=True)

# Optional: if the timestamp should be numeric
gdf['unix_timestamp'] = gdf['unix_timestamp'].astype('int64')

gdf.head()


#%% restructure OD df - pivot on odid and tid
out = (
    gdf
    .pivot(index=["uid", "odid", "tid_subid"], columns="origin_destination")
    .pipe(lambda d: d.set_axis(
        [f"{a}_{b}" for a, b in d.columns], axis=1))
    .reset_index()
)


pd.set_option('display.max_columns', None)
out.head()

#%% have one geometry column
from shapely.geometry import MultiPoint

out["geometry"] = out.apply(
    lambda row: MultiPoint([row["final_match_geometry_origin"], row["final_match_geometry_destination"]]),
    axis=1
)
out = out.set_geometry("geometry")
out = out.set_crs(4326) 

out.head()

#%%
len(out)


#%% and a smaller version for processing
out_red = out[['odid','geometry', 'unix_timestamp_origin', 'unix_timestamp_destination']]


#%%
#%% write this to 
output_path = "D:/paper2/Data/Output/cloaking_2sig_100150/traj_cloaked_anotated_mapmatched/OriginDestination_CloakingAreas"
out.to_parquet(f"{output_path}/od_restructured_lookup.parquet", index=False)
out_red.to_parquet(f"{output_path}/od_restructured_redColumns.parquet", index=False)






#############################################################################
############################# SHORTEST PATH #################################
#############################################################################

#%% load libraries 
from pyrosm import OSM, get_data
import osmnx as ox
import geopandas as gpd
import networkx as nx
from shapely.geometry import Point, LineString
from tqdm import tqdm

#%% read data
import geopandas as gpd
output_path = "D:/paper2/Data/Output/cloaking_2sig_100150/traj_cloaked_anotated_mapmatched/OriginDestination_CloakingAreas"
gdf = gpd.read_parquet(f"{output_path}/od_restructured_redColumns.parquet")


#%%
# Get the boundary polygon of Auckland, NZ
gdf = gdf[['odid','geometry']]
bbox = gdf.total_bounds  # (minx, miny, maxx, maxy)
print("Auckland BBOX:", tuple(bbox))

# Get akl network from pbf file
bbox_list = [float(x) for x in bbox]
akl = OSM(r"D:\paper2\Data\extraData\Geofabrik/new-zealand-250916.osm.pbf", bounding_box=bbox_list)
nodes, edges = akl.get_network(network_type="driving", nodes=True)

print(f"Edges for driving: {edges.shape}")
print(f"Nodes for driving: {nodes.shape}")

G = akl.to_graph(nodes, edges, graph_type="networkx")

#%%
#%% save graph and nodes etc
#nodes.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet", index=False)
#edges.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet", index=False)


from joblib import dump, load
graph_file = r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath\graph.joblib"
# Save graph
#dump(G, graph_file)

# Later, reload
G = load(graph_file)

nodes = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet")
edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")



#%% prep gdf
# set odid as index
#gdf.index = gdf.odid

# add uid back
gdf['uid'] = gdf['odid'].str.split('_').str.get(3)
print(gdf['uid'].nunique())
n_sp_u = gdf['uid'].value_counts().reset_index()
print(n_sp_u['count'].min())
print(n_sp_u['count'].median())
print(n_sp_u['count'].max())

#%% split gdf in two to run on two VMs
import geopandas as gpd


# 1️⃣ Compute approximate memory per user
user_mem = gdf.groupby('uid').apply(lambda x: x.memory_usage(index=True, deep=True).sum())

# 2️⃣ Sort users by memory (largest first) for greedy split
user_mem_sorted = user_mem.sort_values(ascending=False)

gdf1_users = []
gdf2_users = []
mem1 = 0
mem2 = 0

# 3️⃣ Greedy assignment: add user to the GeoDataFrame with smaller total memory
for uid, mem in user_mem_sorted.items():
    if mem1 <= mem2:
        gdf1_users.append(uid)
        mem1 += mem
    else:
        gdf2_users.append(uid)
        mem2 += mem

# 4️⃣ Filter original GeoDataFrame by these user sets
gdf1 = gdf[gdf['uid'].isin(gdf1_users)].copy()
gdf2 = gdf[gdf['uid'].isin(gdf2_users)].copy()

# 5️⃣ Ensure geometry column is set correctly
gdf1 = gpd.GeoDataFrame(gdf1, geometry='geometry', crs=gdf.crs)
gdf2 = gpd.GeoDataFrame(gdf2, geometry='geometry', crs=gdf.crs)

print(f"GDF1: {len(gdf1)} rows, approx {mem1/1e9:.2f} GB")
print(f"GDF2: {len(gdf2)} rows, approx {mem2/1e9:.2f} GB")

#%%
gdf1.to_parquet(r"d:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\od_restructured_redColumns_split1.parquet", index=False)
gdf2.to_parquet(r"d:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\od_restructured_redColumns_split2.parquet", index=False)


#%%
######### Find shortest path (driving) by OSMNX.routing.shortest_path ############

#%%
#%% USER-PROCESSING WITH FLUSH-PER-USER
import pickle
from shapely.geometry import LineString
from tqdm import tqdm
import geopandas as gpd
import osmnx as ox

# -------------------------
# CONFIG
# -------------------------
success_file = r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\shortestPath_u\success_sample_u.pkl"
failure_file = r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\shortestPath_u\failure_sample_u.pkl"
cpus = 30  # threads OSRM/OSMNX can use internally

# Clear existing files
open(success_file, "wb").close()
open(failure_file, "wb").close()

# Buffers
success_buffer = []
failure_buffer = []

# Sort by user for predictable processing
gdf1 = gdf1.sort_values("uid")
total_users = gdf1['uid'].nunique()
completed_users = 0

# -------------------------
# Process users sequentially
# -------------------------
for uid, user_grp in gdf1.groupby("uid", sort=False):
    print(f"\nProcessing user {uid} ({len(user_grp)} trips)")

    # Trip-level progress bar
    for idx, row in tqdm(user_grp.iterrows(), total=len(user_grp), desc=f"User {uid} trips"):
        trip_geom = row.geometry
        odid = row.get("tid_subid", idx)

        try:
            # --- Extract origin/destination safely ---
            orig_point = trip_geom.geoms[0]
            dest_point = trip_geom.geoms[-1]

            # --- Find nearest nodes ---
            orig_node = ox.distance.nearest_nodes(G, X=orig_point.x, Y=orig_point.y)
            dest_node = ox.distance.nearest_nodes(G, X=dest_point.x, Y=dest_point.y)

            # --- Error checks ---
            if orig_node == dest_node:
                raise ValueError(f"{odid}, origin and destination snapped to same node")

            # --- Shortest path ---
            path_nodes = ox.shortest_path(G, orig_node, dest_node, weight="length", cpus=cpus)

            if not path_nodes or len(path_nodes) < 2:
                raise ValueError(f"{odid}, path too short or invalid")

            # --- Convert to LineString ---
            path_coords = [(G.nodes[n]["x"], G.nodes[n]["y"]) for n in path_nodes]
            route_geom = LineString(path_coords)

            # --- Append to success buffer ---
            success_buffer.append({"id": odid, "geometry": route_geom})

        except Exception as e:
            # --- Append to failure buffer (no full geometry, just OD info if desired) ---
            failure_buffer.append({
                "id": odid,
                "error": str(e),
                "orig_xy": (trip_geom.geoms[0].x, trip_geom.geoms[0].y),
                "dest_xy": (trip_geom.geoms[-1].x, trip_geom.geoms[-1].y)
            })

    # -------------------------
    # Flush buffers to pickle after each user
    # -------------------------
    if success_buffer:
        with open(success_file, "ab") as f:
            for record in success_buffer:
                pickle.dump(record, f)
        success_buffer = []

    if failure_buffer:
        with open(failure_file, "ab") as f:
            for record in failure_buffer:
                pickle.dump(record, f)
        failure_buffer = []

    completed_users += 1
    print(f"Completed user {uid}. Total users processed: {completed_users}/{total_users}")

print("\nAll users processed. Records saved incrementally to pickle files.")









######################################################################################
######################################################################################
######################################################################################

#%% load in shortest path
# Function to read a pickle file with multiple appended objects
import pandas as pd
import geopandas as gpd
import pickle

def load_pickle_as_gdf(file_path, crs="EPSG:4326"):
    """
    Load a pickle file of dicts with 'geometry' and 'id' keys
    and convert it into a GeoDataFrame.
    """
    records = []
    with open(file_path, "rb") as f:
        while True:
            try:
                records.append(pickle.load(f))
            except EOFError:
                break

    gdf = gpd.GeoDataFrame(records, geometry="geometry", crs=crs)
    return gdf

def load_pickle_as_df(file_path, crs="EPSG:4326"):
    """
    Load a pickle file of dicts with 'geometry' and 'id' keys
    and convert it into a DataFrame.
    """
    records = []
    with open(file_path, "rb") as f:
        while True:
            try:
                records.append(pickle.load(f))
            except EOFError:
                break

    df = pd.DataFrame(records)
    return df


failure_records_u = load_pickle_as_df(r"d:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\shortestPath_u\failure_sample_u_05001957978e7d64c4c542c191feb5e9d5365a13.pkl")
success_records_u = load_pickle_as_df(r"d:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\shortestPath_u\success_sample_u_05001957978e7d64c4c542c191feb5e9d5365a13.pkl")


#%% SPLIT SHORTEST PATH BY EDGE FOR SPEED LOOKUP
print(edges.crs)
print(success_records_3.crs)

#%% shorten edges
edges_lookup = edges[["id", "name", "maxspeed",  "u", "v", "length", "geometry"]].copy()
edges_lookup.head()

#%%
# Perform spatial overlay to get intersections
#print(len(success_buffer_gdf)) # 7, one line per odid
#split_gdf = gpd.overlay(success_buffer_gdf, edges_lookup, how='intersection')
#print(len(split_gdf)) # 1460, one line per edgeid?
#split_gdf


#%% BUT OVERLAY CAN BE SLOW FOR LARGE DF
import geopandas as gpd
from shapely.geometry import LineString
from concurrent.futures import ThreadPoolExecutor, as_completed

# Ensure both GeoDataFrames have the same CRS
success_records_gdf = success_records_3.to_crs(edges_lookup.crs)

# Build spatial index on edges
edges_sindex = edges_lookup.sindex

# Function to process one line
def split_line(line_row):
    results = []
    geom = line_row.geometry
    odid = line_row.odid  # or whatever line identifier
    
    # Find candidate edges using spatial index
    possible_idx = list(edges_sindex.intersection(geom.bounds))
    possible_edges = edges_lookup.iloc[possible_idx]

    # Check actual intersection
    for _, edge_row in possible_edges.iterrows():
        intersection_geom = geom.intersection(edge_row.geometry)
        if not intersection_geom.is_empty:
            # Merge attributes from edge + odid from line
            record = edge_row.to_dict()
            record['odid'] = odid
            record['geometry'] = intersection_geom
            results.append(record)
    return results

# Parallel processing
split_records = []
max_workers = 30
with ThreadPoolExecutor(max_workers=max_workers) as executor:
    futures = [executor.submit(split_line, row) for idx, row in success_records_gdf.iterrows()]
    for future in as_completed(futures):
        split_records.extend(future.result())

# Convert to GeoDataFrame
split_gdf = gpd.GeoDataFrame(split_records, geometry='geometry', crs=edges_lookup.crs)

print(f"Total segments: {len(split_gdf)}")
split_gdf.head()

#%%
split_gdf['geom_type'] = split_gdf.geometry.geom_type
print(split_gdf['geom_type'].value_counts())
split_gdf_lines = split_gdf[split_gdf.geom_type.isin(['LineString', 'MultiLineString'])]

#%%
split_gdf.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\shortestpath_edgeid/shortestpath_nodes_linestring_split_betterperformance_3.parquet", index=False)


