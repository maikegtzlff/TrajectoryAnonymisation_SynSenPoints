#%% load libraries
from joblib import load

import networkx as nx
import osmnx as ox

import geopandas as gpd
from shapely.ops import linemerge

#%% load data
#%%
G = load(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath\graph.joblib")
#nodes = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet")
edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")


#%% sample data
sp = gpd.read_parquet(r"d:\Paper2\splitD_redoOriginalsplit1A\od_restructured_redColumns_split2.parquet")

# prep data: extract coordinates
sp['orig'] = sp['geometry'].apply(lambda geom: geom.geoms[0])
sp['dest'] = sp['geometry'].apply(lambda geom: geom.geoms[1])


#%% reduce sample data
sp.uid.value_counts()
#%% reduce sample to the two users with the least odid (heresome have up to 985)
#7a8c10d03f5ca2e03cbc957771307b3d8af253c7     25
#60c401ba49b018b3a658ab2a31b07fa5b8a3b365     11
sp = sp[sp['uid'].isin(['7a8c10d03f5ca2e03cbc957771307b3d8af253c7', '60c401ba49b018b3a658ab2a31b07fa5b8a3b365'])].copy()


#%% functions
def shortest_path_nodes(row):
    if row['orig_node'] == row['dest_node']:
        # Return informative message instead of None
        return f"origin and destination snapped to the same node: {row['orig_node']}"
    return nx.shortest_path(G, row['orig_node'], row['dest_node'], weight='length')


# convert node path to edges (one-way safe)
def nodes_to_edges(node_list, edges_gdf):
    rows = []
    errors = []

    for u, v in zip(node_list[:-1], node_list[1:]):
        candidates = edges_gdf[(edges_gdf['u'] == u) & (edges_gdf['v'] == v)]
        if not candidates.empty:
            rows.append(candidates.iloc[0].copy())
        else:
            errors.append((u, v))

    edges_out = gpd.GeoDataFrame(rows, crs=edges_gdf.crs) if rows else None
    return edges_out, errors


def segment_path_by_way(edges_path, way_id_col='id'):
    """
    Segment a shortest path GeoDataFrame by OSM way ID,
    merging connected edges into a single LineString per way.
    
    Parameters:
    - edges_path: GeoDataFrame of edges along the path
                  Must contain 'geometry' and a way ID column.
    - way_id_col: column name for OSM way ID ('osmid' or 'id')
    
    Returns:
    - segmented_path: GeoDataFrame with one row per way ID,
                      geometry is merged LineString per way
    """
    # (a) Merge geometries per way ID using linemerge
    geometry_grouped = edges_path.groupby(way_id_col)['geometry'] \
        .apply(lambda g: linemerge(list(g))) \
        .rename('geometry')
    
    # (b) Keep one row per way ID with other attributes
    other_attrs = edges_path.drop(columns='geometry').drop_duplicates(subset=[way_id_col])
    
    # Merge geometries back
    segmented_path = other_attrs.merge(geometry_grouped, on=way_id_col)
    
    # Convert to GeoDataFrame
    segmented_path = gpd.GeoDataFrame(segmented_path, geometry='geometry', crs=edges_path.crs)
    
    return segmented_path



#%% parallel processing
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import pickle
import geopandas as gpd
import osmnx as ox

success_file = r"D:\Paper2\output\shortestPath_OSMway_final\success_sample_u.pkl"
failure_file = r"D:\Paper2\output\shortestPath_OSMway_final\failure_sample_u.pkl"
cpus = 30  # threads OSRM/OSMNX can use internally

# Clear existing files
open(success_file, "wb").close()
open(failure_file, "wb").close()


# -------------------------
# Function to process one user
# -------------------------
def process_user(uid, user_df):
    success_buffer = []
    failure_buffer = []

    # Snap origin/dest nodes
    user_df['orig_node'] = user_df['orig'].apply(lambda pt: ox.distance.nearest_nodes(G, pt.x, pt.y))
    user_df['dest_node'] = user_df['dest'].apply(lambda pt: ox.distance.nearest_nodes(G, pt.x, pt.y))
    user_df['path_nodes'] = user_df.apply(shortest_path_nodes, axis=1)

    for _, row in user_df.iterrows():
        odid = row['odid']
        orig_pt = row['orig']
        dest_pt = row['dest']

        if isinstance(row['path_nodes'], str):
            # Failure: origin = destination
            failure_buffer.append({
                "uid": uid,
                "odid": odid,
                "orig": orig_pt,
                "dest": dest_pt,
                "error": "origin and destination snapped to the same node",
                "missing_edges": []
            })
            continue

        try:
            # Convert nodes to edges
            edges_path, unmatched_edges = nodes_to_edges(row['path_nodes'], edges)
            if unmatched_edges:
                # Failure: missing edges due to one-way constraints
                failure_buffer.append({
                    "uid": uid,
                    "odid": odid,
                    "orig": orig_pt,
                    "dest": dest_pt,
                    "error": "Missing edges in node path",
                    "missing_edges": unmatched_edges
                })
                continue  # skip segmentation for this OD

            edges_path['odid'] = odid
            # Segment by way
            seg = segment_path_by_way(edges_path, way_id_col='id')
            seg['uid'] = uid
            seg['orig'] = orig_pt
            seg['dest'] = dest_pt
            success_buffer.append(seg)

        except Exception as e:
            failure_buffer.append({
                "uid": uid,
                "odid": odid,
                "orig": orig_pt,
                "dest": dest_pt,
                "error": str(e),
                "missing_edges": []
            })

    return success_buffer, failure_buffer

# -------------------------
# Multithreaded processing
# -------------------------
sp_sorted = sp.sort_values("uid")
grouped = list(sp_sorted.groupby("uid"))
total_odids = len(sp_sorted)

with ThreadPoolExecutor(max_workers=cpus) as executor:
    futures = {executor.submit(process_user, uid, df): uid for uid, df in grouped}

    with tqdm(total=total_odids, desc="Processing all ODIDs") as pbar:
        for future in as_completed(futures):
            try:
                success_buffer, failure_buffer = future.result()

                # Write successes
                if success_buffer:
                    with open(success_file, "ab") as f:
                        for gdf in success_buffer:
                            pickle.dump(gdf, f)

                # Write failures
                if failure_buffer:
                    with open(failure_file, "ab") as f:
                        for record in failure_buffer:
                            pickle.dump(record, f)

                # Update progress bar
                odids_done = sum(len(buf) for buf in [success_buffer, failure_buffer])
                pbar.update(odids_done)

            except Exception as e:
                uid = futures[future]
                print(f"✖ {uid} failed entirely: {e}")

print("\nAll users processed. Records saved incrementally to pickle files.")






#%% look at the results
import pickle
import geopandas as gpd
import pandas as pd
from pathlib import Path

def load_pickle_file(pickle_path, file_type="success"):
    """
    Load a pickle file saved incrementally.

    Parameters
    ----------
    pickle_path : str or Path
        Path to the pickle file.
    file_type : str
        "success" for GeoDataFrame objects, "failure" for dict objects.

    Returns
    -------
    GeoDataFrame or DataFrame
        Combined GeoDataFrame for success, DataFrame for failures.
    """
    pickle_path = Path(pickle_path)
    if not pickle_path.exists():
        raise FileNotFoundError(f"{pickle_path} not found!")

    all_items = []

    with open(pickle_path, "rb") as f:
        while True:
            try:
                item = pickle.load(f)
                all_items.append(item)
            except EOFError:
                break

    if file_type == "success":
        if all_items:
            # Combine all GeoDataFrames
            combined = gpd.GeoDataFrame(pd.concat(all_items, ignore_index=True), crs=all_items[0].crs)
        else:
            combined = gpd.GeoDataFrame()
        return combined

    elif file_type == "failure":
        # Combine all dicts into a DataFrame
        df = pd.DataFrame(all_items)
        return df

    else:
        raise ValueError("file_type must be 'success' or 'failure'")
    
#%% load failures
fail_df = load_pickle_file(r"d:\Paper2\output\shortestPath_OSMway_final\failure_sample_u.pkl", file_type="failure")
fail_df.head()
#%%
fail_df.error.unique()
#%%
success_gdf = load_pickle_file(r"d:\Paper2\output\shortestPath_OSMway_final\success_sample_u.pkl", file_type="success")
success_gdf.head()

#%% look at one shortest path
sp_w = success_gdf[success_gdf['odid']== success_gdf.odid.unique()[2]]
sp_w


#%% ok also look at origin destination
import geopandas as gpd

# Base map: shortest path lines colored by 'id'
sp_w['id_str'] = sp_w['id'].astype(str)

m = sp_w.explore(
    column="id_str",   # treat each id as a distinct category
    cmap="tab20",      # will assign distinct colors
    tooltip=True,
    popup=True,
    tiles="CartoDB positron",
    legend=True
)

# Plot origin points
gpd.GeoDataFrame(geometry=sp_w['orig']).explore(
    m=m,
    color='green',
    popup=False,
    marker_type='circle',
    radius=1,
    legend=True           # no separate legend for points
)

# Plot destination points
gpd.GeoDataFrame(geometry=sp_w['dest']).explore(
    m=m,
    color='red',
    tooltip=False,
    popup=False,
    marker_type='circle',
    radius=1,
    legend=True           # no separate legend for points
)

# Save and open
output_file = "sp_w_map.html"
m.save(output_file)

import webbrowser
webbrowser.open(output_file)
