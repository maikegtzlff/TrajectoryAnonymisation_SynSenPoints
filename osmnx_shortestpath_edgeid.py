
#%%
import os
import pandas as pd
import geopandas as gpd
from tqdm import tqdm
from pyrosm import OSM, get_data
import osmnx as ox
import networkx as nx
from concurrent.futures import ThreadPoolExecutor, as_completed

#%%
gdf = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\od_restructured_redColumns.parquet")

#%%
# Get the boundary polygon of Auckland, NZ
bbox = gdf.total_bounds  # (minx, miny, maxx, maxy)
print("Auckland BBOX:", tuple(bbox))

# Get akl network from pbf file
bbox_list = [float(x) for x in bbox]
akl = OSM(r"D:\paper2\Data\extraData\Geofabrik/new-zealand-250916.osm.pbf", bounding_box=bbox_list)
nodes, edges = akl.get_network(network_type="driving", nodes=True)

print(f"Edges for driving: {edges.shape}")
print(f"Nodes for driving: {nodes.shape}")

G = akl.to_graph(nodes, edges, graph_type="networkx")

#%% save graph and nodes etc
nodes.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet", index=False)
edges.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet", index=False)

import networkx as nx
nx.write_gpickle(G, r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/graph.gpickle")

# Reload
#G = nx.read_gpickle(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/graph.gpickle")
#nodes = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet")
#edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")



#%% 
# -----------------------------
# Config
# -----------------------------
output_folder = r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\shortestpath_edgeid"
os.makedirs(output_folder, exist_ok=True)

success_log_file = os.path.join(output_folder, "processed_odids.txt")
failure_log_file = os.path.join(output_folder, "failed_trips.csv")
batch_size = 100
max_workers = 30 

# Load already processed ODIDs
if os.path.exists(success_log_file):
    with open(success_log_file, "r") as f:
        processed_odids = set(line.strip() for line in f.readlines())
else:
    processed_odids = set()

# Ensure failure log exists
if not os.path.exists(failure_log_file):
    pd.DataFrame(columns=["odid", "reason"]).to_csv(failure_log_file, index=False)

# -----------------------------
# Prebuild edge lookup dictionary
# -----------------------------
# Key = (u, v), Value = row (Series)
edges_dict = {(row.u, row.v): row for idx, row in edges.iterrows()}

# -----------------------------
# Function to process a single trip
# -----------------------------
def process_trip(row):
    odid = str(row.get("odid", None))
    trip_geom = row.geometry

    # Skip already processed
    if odid in processed_odids:
        return None, None

    try:
        # Snap origin/destination to nodes
        orig_node = ox.distance.nearest_nodes(G, X=trip_geom.geoms[0].x, Y=trip_geom.geoms[0].y)
        dest_node = ox.distance.nearest_nodes(G, X=trip_geom.geoms[1].x, Y=trip_geom.geoms[1].y)

        if orig_node == dest_node:
            return None, f"{odid},origin and destination snapped to same node"

        # Shortest path
        try:
            path_nodes = ox.shortest_path(G, orig_node, dest_node, weight="length", cpus=1)
        except nx.NetworkXNoPath:
            return None, f"{odid},no path exists (nodes disconnected)"
        except Exception as e:
            return None, f"{odid},exception: {str(e)}"

        if path_nodes is None or len(path_nodes) < 2:
            return None, f"{odid},path too short or invalid"

        # Consecutive node pairs
        pairs = list(zip(path_nodes[:-1], path_nodes[1:]))

        # Use dictionary lookup for edges (much faster)
        route_edges_list = [edges_dict[pair] for pair in pairs if pair in edges_dict]

        if not route_edges_list:
            return None, f"{odid},no edges extracted"

        # Convert list of Series to GeoDataFrame
        route_edges = gpd.GeoDataFrame(route_edges_list, crs=edges.crs)
        route_edges["odid"] = odid

        return route_edges, None

    except Exception as e:
        return None, f"{odid},exception: {str(e)}"

# -----------------------------
# Parallel processing loop
# -----------------------------
batch_edges = []
with ThreadPoolExecutor(max_workers=max_workers) as executor:
    futures = {executor.submit(process_trip, row): idx for idx, row in gdf.head(10).iterrows()}

    for future in tqdm(as_completed(futures), total=len(futures), desc="Processing trips"):
        route_edges, failure = future.result()

        if failure:
            with open(failure_log_file, "a") as f:
                f.write(f"{failure}\n")
            continue

        if route_edges is not None:
            batch_edges.append(route_edges)

        # Write batch if reached batch_size
        if len(batch_edges) >= batch_size:
            batch_df = gpd.GeoDataFrame(pd.concat(batch_edges, ignore_index=True), crs=edges.crs)
            batch_file = os.path.join(output_folder, f"edges_batch_{futures[future]}.parquet")
            batch_df.to_parquet(batch_file, index=False)

            # Update success log
            with open(success_log_file, "a") as f:
                for trip_edges in batch_edges:
                    if not trip_edges.empty:
                        f.write(f"{trip_edges['odid'].iloc[0]}\n")

            batch_edges = []

# -----------------------------
# Write remaining batch
# -----------------------------
if batch_edges:
    batch_df = gpd.GeoDataFrame(pd.concat(batch_edges, ignore_index=True), crs=edges.crs)
    batch_file = os.path.join(output_folder, "edges_batch_last.parquet")
    batch_df.to_parquet(batch_file, index=False)

    with open(success_log_file, "a") as f:
        for trip_edges in batch_edges:
            if not trip_edges.empty:
                f.write(f"{trip_edges['odid'].iloc[0]}\n")
