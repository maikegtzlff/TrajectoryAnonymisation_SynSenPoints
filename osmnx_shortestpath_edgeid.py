#%% returning edge id along shortest path
# keep odid
folder_path = Path(r"D:\Paper2\data\OD\od_pairs_10")

# Function to convert WKB to Shapely geometry
def wkb_to_geom(df, geom_col='final_match_geometry'):
    df[geom_col] = df[geom_col].apply(wkb.loads)
    return gpd.GeoDataFrame(df, geometry=geom_col, crs="EPSG:4326")

# Load and combine all parquet files
gdf = pd.concat([wkb_to_geom(pd.read_parquet(f)) for f in folder_path.glob("*.parquet")], ignore_index=True)

print(f"Total rows: {len(gdf)}")
print(f"CRS: {gdf.crs}")

odid_sample = gdf.odid.unique()


#%%
gdf = gpd.read_parquet(r"d:\Paper2\data\OD\od_restructured_redColumns.parquet")
#gdf.index = gdf.odid

gdf_sample =  gdf[gdf['odid'].isin(odid_sample)]
gdf_sample


#%% parellise the whole thing
import os
import pandas as pd
import geopandas as gpd
from tqdm import tqdm
import osmnx as ox
import networkx as nx
from concurrent.futures import ThreadPoolExecutor, as_completed

# -----------------------------
# Config
# -----------------------------
output_folder = r"D:\Paper2\output\shortestPath\route_edges_parquet"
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
# Function to process a single trip
# -----------------------------
def process_trip(row):
    odid = str(row.get("odid", None))
    trip_geom = row.geometry

    # Skip already processed
    if odid in processed_odids:
        return None, None  # success_edges, failure_reason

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

        # Extract edges
        route_edges = edges[edges.apply(lambda r: (r.u, r.v) in pairs, axis=1)].copy()
        route_edges["odid"] = odid
        route_edges.set_crs(edges.crs, inplace=True)

        if route_edges.empty:
            return None, f"{odid},no edges extracted"

        return route_edges, None

    except Exception as e:
        return None, f"{odid},exception: {str(e)}"

# -----------------------------
# Parallel processing loop
# -----------------------------
batch_edges = []
with ThreadPoolExecutor(max_workers=max_workers) as executor:
    futures = {executor.submit(process_trip, row): idx for idx, row in gdf_sample.iterrows()}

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

