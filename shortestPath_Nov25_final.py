#%% COMMENT 12 Jan
# this is the final shortest path code
# things to improve on:
# key, attr = list(edge_dicts.items())[0] - problematic if there are multiple parallel edges between u and v (e.g., opposite directions), as only picking the first one!
# instead find the shortest edge:
# key, attr = min(edge_dicts.items(), key=lambda item: item[1].get("length", float("inf")))


#################################


#%% load data
import geopandas as gpd
from joblib import load
import networkx as nx
import osmnx as ox

from shapely.geometry import LineString

import pickle
import pandas as pd
from pathlib import Path

#%%
G = load(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath\graph.joblib")
nodes = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/nodes.parquet")
edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")

#%%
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
    

fail_df1 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM1_failure_sample_u.pkl", file_type="failure")
fail_df2 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM2_failure_sample_u.pkl", file_type="failure")
fail_df3 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM3_failure_sample_u.pkl", file_type="failure")
fail_df4 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM4_failure_sample_u.pkl", file_type="failure")

fail_df = pd.concat([fail_df1, fail_df2, fail_df3, fail_df4])

#%%
success_gdf1 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM1_success_sample_u.pkl", file_type="success")
success_gdf2 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM2_success_sample_u.pkl", file_type="success")
success_gdf3 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM3_success_sample_u.pkl", file_type="success")
success_gdf4 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\output\od_VM4_success_sample_u.pkl", file_type="success")

success_gdf = pd.concat([success_gdf1, success_gdf2, success_gdf3, success_gdf4])
success_gdf.head()
#%% one gdf
od_gdf = pd.concat([fail_df, success_gdf])
od_gdf.head()

#%% worker function
# 1️⃣ Find nearest nodes in the graph
def nearest_node(G, lon, lat):
    # Simple linear search; for large graphs use KDTree for speed
    nearest = min(
        G.nodes,
        key=lambda n: (G.nodes[n]["x"] - lon)**2 + (G.nodes[n]["y"] - lat)**2
    )
    return nearest



# %% final code, writing to parquet in chunks
import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString
from tqdm import tqdm
import networkx as nx

def process_od_rows(df, G, output_dir, chunk_size=500):
    """
    Process OD pairs in chunks, create segmented shortest paths,
    save each chunk to parquet to avoid memory issues.
    """
    os.makedirs(output_dir, exist_ok=True)

    all_segments = []
    failed_routes = []
    chunk_counter = 0

    for start in range(0, len(df), chunk_size):
        end = start + chunk_size
        chunk = df.iloc[start:end]

        for row in tqdm(chunk.itertuples(), total=len(chunk), desc=f"Processing rows {start}-{end}"):
            try:
                orig = row.orig
                dest = row.dest
                odid = row.odid
                uid  = row.uid

                # Find nearest nodes
                u_node = nearest_node(G, orig.x, orig.y)
                v_node = nearest_node(G, dest.x, dest.y)

                if u_node == v_node:
                    # origin and destination snap to same node
                    failed_routes.append({
                        "status": "same_node",
                        "reason": "Origin and destination snap to the same node",
                        "odid": odid,
                        "uid": uid,
                        "orig_x": orig.x,
                        "orig_y": orig.y,
                        "dest_x": dest.x,
                        "dest_y": dest.y
                    })
                    continue

                # Compute shortest path
                path_nodes = nx.shortest_path(G, u_node, v_node, weight="length")

                # Stitch edges
                segments = []
                for u, v in zip(path_nodes[:-1], path_nodes[1:]):
                    edge_dicts = G.get_edge_data(u, v)
                    if edge_dicts is None:
                        failed_routes.append({
                            "status": "fail",
                            "reason": f"Missing edge {u}->{v}",
                            "odid": odid,
                            "uid": uid,
                            "orig_x": orig.x,
                            "orig_y": orig.y,
                            "dest_x": dest.x,
                            "dest_y": dest.y
                        })
                        segments = []
                        break  # skip to next row

                    key, attr = list(edge_dicts.items())[0]

                    if "geometry" in attr:
                        geom = attr["geometry"]
                        geom_type = "osm_edge"
                    else:
                        geom = LineString([
                            (G.nodes[u]["x"], G.nodes[u]["y"]),
                            (G.nodes[v]["x"], G.nodes[v]["y"])
                        ])
                        geom_type = "straight_line"

                    segments.append({
                        "u": u,
                        "v": v,
                        "id": attr.get("id") or attr.get("osmid"),
                        "length": attr.get("length"),
                        "highway": attr.get("highway"),
                        "oneway": attr.get("oneway"),
                        "geometry": geom,
                        "edge_type": geom_type,
                        "odid": odid,
                        "uid": uid,
                        "orig_x": orig.x,
                        "orig_y": orig.y,
                        "dest_x": dest.x,
                        "dest_y": dest.y
                    })

                if segments:
                    all_segments.extend(segments)

            except Exception as e:
                failed_routes.append({
                    "status": "fail",
                    "reason": str(e),
                    "odid": row.odid,
                    "uid": row.uid,
                    "orig_x": orig.x,
                    "orig_y": orig.y,
                    "dest_x": dest.x,
                    "dest_y": dest.y
                })

        # Write the current chunk to parquet
        chunk_counter += 1

        if all_segments:
            edges_gdf = gpd.GeoDataFrame(all_segments, geometry="geometry", crs="EPSG:4326")
            edges_gdf.to_parquet(
                os.path.join(output_dir, f"segments_chunk_{chunk_counter}.parquet"),
                index=False
            )
            all_segments = []  # clear memory

        if failed_routes:
            failed_df = pd.DataFrame(failed_routes)
            failed_df.to_parquet(
                os.path.join(output_dir, f"failed_routes_chunk_{chunk_counter}.parquet"),
                index=False
            )
            failed_routes = []  # clear memory


#%%
output_folder = r"D:\paper2\Data\shortestpath_output"
process_od_rows(df=od_gdf, G=G, output_dir=output_folder, chunk_size=500)
# started at 6:20pm on 28 Nov. 15GB/128 RAM in use

# done when logging in at 9:30am on Nov 30th

#%% load fails - same node is acceptable
import glob
import pandas as pd

folder = 'D:\paper2\Data\shortestpath_output'
files = glob.glob(f"{folder}/failed_routes_chunk*.parquet")
failed_routes = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)

#%%
failed_routes.head()
#%%
failed_routes.status.unique()




#%% read in sucesses to calculate shares of fail
from shapely import wkb

files = glob.glob(f"{folder}/segments_chunk*.parquet")
shortestpath_df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
shortestpath_df["geometry"] = shortestpath_df["geometry"].apply(wkb.loads)
shortestpath_gdf = gpd.GeoDataFrame(shortestpath_df, geometry="geometry", crs="EPSG:4326")
shortestpath_gdf.head()

#%%
failed = failed_routes.odid.nunique()
success = shortestpath_gdf.odid.nunique()

print(failed) # 3615
print(success) # 32,454

total = failed + success
print(total)
percentage = failed / total * 100

print(f"{percentage:.2f}%")

#%% for each odid, drop duplicates
# Count duplicate rows per odid
duplicates_per_odid = (
    shortestpath_gdf
    .groupby('odid')
    .apply(lambda x: x.duplicated(keep=False).sum())
    .reset_index(name='num_duplicate_rows')
)

print(duplicates_per_odid)

#%% not all of them have duplicates
(duplicates_per_odid['num_duplicate_rows'] > 0).sum() # 6082 - same number as "broken" odid before

#%% drop the duplicates anyways
# Drop duplicate rows considering all columns, but keep the first per odid
shortestpath_gdf_cleaned = shortestpath_gdf.drop_duplicates(subset=shortestpath_gdf.columns, keep='first')
print(shortestpath_gdf_cleaned)


#%% look for missing edges on shortest path
# add a segment id to keep df sortedt
shortestpath_gdf_cleaned["segment"] = shortestpath_gdf_cleaned.groupby("odid").cumcount()
shortestpath_gdf_cleaned["odid_segmentid"] = shortestpath_gdf_cleaned["segment"].astype(str) + "_odid_" + shortestpath_gdf_cleaned["odid"].astype(str)
shortestpath_gdf_cleaned.head()


#%% now compare v with next u
# for each odid, shift u up to compare with  v
shortestpath_gdf_cleaned["next_u"] = shortestpath_gdf_cleaned.groupby("odid")["u"].shift(-1) # if there is no next row next_u becomes NaN
# and ignore the NaN
shortestpath_gdf_cleaned["noSegmentMissing"] = (
    shortestpath_gdf_cleaned["v"] == shortestpath_gdf_cleaned["next_u"]
) | shortestpath_gdf_cleaned["next_u"].isna()
# results
shortestpath_gdf_cleaned["noSegmentMissing"].unique() # only expected True





