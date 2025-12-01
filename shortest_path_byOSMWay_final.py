#%% load libraries
from joblib import load

import networkx as nx
import osmnx as ox

import geopandas as gpd
from shapely.ops import linemerge

#%%
#from pyrosm import OSM, get_data
#import osmnx as ox
#import geopandas as gpd
#import networkx as nx
#from shapely.geometry import Point, LineString
#from tqdm import tqdm


#output_path = "D:/paper2/Data/Output/cloaking_2sig_100150/traj_cloaked_anotated_mapmatched/OriginDestination_CloakingAreas"
#gdf = gpd.read_parquet(f"{output_path}/od_restructured_redColumns.parquet")
#gdf['uid'] = gdf['odid'].str.split('_').str.get(3)

# Get the boundary polygon of Auckland, NZ
#gdf = gdf[['odid','geometry']]
#bbox = gdf.total_bounds  # (minx, miny, maxx, maxy)
#print("Auckland BBOX:", tuple(bbox))

# Get akl network from pbf file
#bbox_list = [float(x) for x in bbox]
#akl = OSM(r"D:\paper2\Data\extraData\Geofabrik/new-zealand-250916.osm.pbf", bounding_box=bbox_list)
#nodes, edges = akl.get_network(network_type="driving", nodes=True)

#print(f"Edges for driving: {edges.shape}")
#print(f"Nodes for driving: {nodes.shape}")

#G = akl.to_graph(nodes, edges, graph_type="networkx")

# save graph and nodes etc
#nodes.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet", index=False)
#edges.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet", index=False)
#graph_file = r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath\graph.joblib"
#dump(G, graph_file)


#%% load data to split over 4 machines
#df1 = gpd.read_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\shortestPaths_progress_19sep1700\od_restructured_redColumns_split1.parquet")
#df2 = gpd.read_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\shortestPaths_progress_19sep1700\od_restructured_redColumns_split2.parquet")
#df = pd.concat([df1, df2])
#print(df.uid.nunique()) # 95 users = all data
#print(df.odid.nunique()) # 36,069 odids

# prep data: extract coordinates
#df['orig'] = df['geometry'].apply(lambda geom: geom.geoms[0])
#df['dest'] = df['geometry'].apply(lambda geom: geom.geoms[1]) # assumes that multipoint only has two points - which is the case
# could also do this instead, to take the last point as destination
# df['dest'] = df['geometry'].apply(lambda geom: geom.geoms[-1])
#%% split gdf in 4 to run on 4 VMs
#import geopandas as gpd
# (1) Approx memory per user
#user_mem = df.groupby('uid').apply(lambda x: x.memory_usage(index=True, deep=True).sum())

# (2) Sort users by memory (largest first)
#user_mem_sorted = user_mem.sort_values(ascending=False)

# (3) Prepare 4 groups
#groups_users = [[] for _ in range(4)]
#groups_mem   = [0] * 4

# (4) Greedy assignment: always put next heaviest user into the lightest group
#for uid, mem in user_mem_sorted.items():
#    idx = min(range(4), key=lambda i: groups_mem[i])
#    groups_users[idx].append(uid)
#    groups_mem[idx] += mem

# (5) Build 4 GeoDataFrames
#gdfs = []
#for i in range(4):
#    gdf_i = df[df['uid'].isin(groups_users[i])].copy()
#    gdf_i = gpd.GeoDataFrame(gdf_i, geometry='geometry', crs=df.crs)
#    gdfs.append(gdf_i)
#    print(f"GDF{i+1}: {len(gdf_i)} rows, approx {groups_mem[i]/1e9:.2f} GB")

#from pathlib import Path
#out_dir = Path(r"D:\Paper2\OD_parquets_final")
#out_dir.mkdir(parents=True, exist_ok=True)   # create folder tree if needed

#gdfs[0].to_parquet(out_dir / "od_VM1.parquet", index=False)
#gdfs[1].to_parquet(out_dir / "od_VM2.parquet", index=False)
#gdfs[2].to_parquet(out_dir / "od_VM3.parquet", index=False)
#gdfs[3].to_parquet(out_dir / "od_VM4.parquet", index=False)




#%% split this df over 4 to run on four different machines
# load data
G = load(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath\graph.joblib")
#nodes = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet")
edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")

#%% OD data
#sp = gpd.read_parquet(r"d:\Paper2\OD_parquets_final\od_VM1.parquet")
sp = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\OD_parquets_final\od_VM2.parquet")
#sp = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\OD_parquets_final\od_VM3.parquet")
#sp = gpd.read_parquet(r"D:\Paper2_shortestpath_osmways\OD_parquets_final_VM4.parquet")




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

from pathlib import Path

# (new) output folder
out_dir = Path(r"D:\Paper2_shortestpath_osmways")
out_dir.mkdir(parents=True, exist_ok=True)  

success_file = out_dir / "success_sample_u.pkl"
failure_file = out_dir / "failure_sample_u.pkl"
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
sp_w = success_gdf[success_gdf['odid']== success_gdf.odid.unique()[2]] # 793_816_20200311_7a8c10d03f5ca2e03cbc957771307b3d8af253c7_5032
sp_w


#%% ok also look at origin destination
import geopandas as gpd

# Base map: shortest path lines colored by 'id'
sp_w['osm_way_id'] = sp_w['id'].astype(str)

m = sp_w.explore(
    column="osm_way_id",   
    cmap="tab20",      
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
    legend=True           
)

# Plot destination points
gpd.GeoDataFrame(geometry=sp_w['dest']).explore(
    m=m,
    color='red',
    tooltip=False,
    popup=False,
    marker_type='circle',
    radius=1,
    legend=True           
)

# Save and open
output_file = "sp_w_map.html"
m.save(output_file)

import webbrowser
webbrowser.open(output_file)
