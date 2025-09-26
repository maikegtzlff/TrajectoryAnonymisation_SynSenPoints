#%% function to load data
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
    
#%% open all failures (for later)
fail_df1 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM1_failure_sample_u.pkl", file_type="failure")
fail_df2 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM2_failure_sample_u.pkl", file_type="failure")
fail_df3 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM3_failure_sample_u.pkl", file_type="failure")
fail_df4 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM4_failure_sample_u.pkl", file_type="failure")

fail_df = pd.concat([fail_df1, fail_df2, fail_df3, fail_df4])

fail_df.head()
#%%
vc = fail_df.error.value_counts()
pct = fail_df.error.value_counts(normalize=True) * 100

result = pd.DataFrame({
    'count': vc,
    'percent': pct.round(2)  # round to 2 decimals if you like
})
print(result)


#%% open all success
success_gdf1 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM1_success_sample_u.pkl", file_type="success")
success_gdf2 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM2_success_sample_u.pkl", file_type="success")
success_gdf3 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM3_success_sample_u.pkl", file_type="success")
success_gdf4 = load_pickle_file(r"d:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\od_VM4_success_sample_u.pkl", file_type="success")
#%%
success_gdf = pd.concat([success_gdf1, success_gdf2, success_gdf3, success_gdf4])
success_gdf.head()

#%%
success_gdf.odid.nunique() # only 24.4% of odid have found a shortest path



#%% failure rate is too high. look into these again
#Routing: nx.shortest_path already respected one-way tags when it built the graph.
#If it gives you a node list, it is legally traversable.
#The reverse lookup fails only because the GeoDataFrame stores geometry in the
#“from OSM” direction, not the travel direction.

#edges_gdf is just a GeoDataFrame representation of the OSM geometry.
#OSMnx typically stores one row per physical street segment,
#with its geometry drawn in the OSM editing direction—
#not necessarily the direction you travelled.

#A two-way street often appears once, with u and v taken from OSM’s
#node order, say (A,B), even though you can legally drive B→A too.

#%%
fail_df_nodes = fail_df[fail_df['error'] == 'Missing edges in node path']
fail_df_nodes

#%%
import pickle
import os
import geopandas as gpd
from shapely.ops import linemerge

# ----- optional segment function -----
def segment_path_by_way(edges_path, way_id_col='id'):
    geometry_grouped = edges_path.groupby(way_id_col)['geometry'] \
        .apply(lambda g: linemerge(list(g))) \
        .rename('geometry')
    other_attrs = edges_path.drop(columns='geometry').drop_duplicates(subset=[way_id_col])
    segmented_path = other_attrs.merge(geometry_grouped, on=way_id_col)
    return gpd.GeoDataFrame(segmented_path, geometry='geometry', crs=edges_path.crs)

# ----- main loop writing to pickle immediately -----
output_file = r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final\failure_rerun/failure_rerun.pkl"
os.makedirs(os.path.dirname(output_file), exist_ok=True)

with open(output_file, 'wb') as f:  # overwrite/create new file
    for idx, row in fail_df_nodes.iterrows():
        try:
            edges_found = []

            for u, v in row['missing_edges']:
                # try forward direction
                candidates = edges[(edges['u'] == u) & (edges['v'] == v)]
                if not candidates.empty:
                    edges_found.append(candidates.iloc[0])
                else:
                    # try reversed
                    candidates = edges[(edges['u'] == v) & (edges['v'] == u)]
                    if not candidates.empty:
                        row_copy = candidates.iloc[0].copy()
                        row_copy['reversed'] = True
                        edges_found.append(row_copy)
                    else:
                        # edge missing in both directions
                        edges_found.append({'u': u, 'v': v, 'error': 'Missing edge'})

            # convert to GeoDataFrame
            edges_gdf = gpd.GeoDataFrame(edges_found, geometry='geometry', crs='EPSG:4326')

            # segment edges by OSM way ID
            segmented_path = segment_path_by_way(edges_gdf, way_id_col='id')

            # prepare record
            rec = {
                'uid': row['uid'],
                'odid': row['odid'],
                'edges_gdf': edges_gdf,
                'segmented_path': segmented_path
            }

        except Exception as e:
            rec = {
                'uid': row['uid'],
                'odid': row['odid'],
                'error': str(e)
            }

        # write result immediately
        pickle.dump(rec, f)

#%%
records = []
with open(output_file, 'rb') as f:
    while True:
        try:
            records.append(pickle.load(f))
        except EOFError:
            break
#%%
len(records)
#%%
print(records[0]['uid'])
print(records[0]['odid'])
print(records[0]['edges_gdf'].head())      # GeoDataFrame of edges along path
print(records[0]['segmented_path'].head())  # GeoDataFrame merged by way ID
print(records[0].get('error'))       # if something went wrong

#%% look for errors in entire pickle
errors = [r.get('error') for r in records if r.get('error') is not None]
print(errors) # errors, all processed as expected

#%%
records[0]['segmented_path'] # missing odid info (that's the most important one)

#%% add odid and uid to gdf
for rec in records:
    uid = rec.get('uid')
    odid = rec.get('odid')

    if 'segmented_path' in rec and rec['segmented_path'] is not None:
        rec['segmented_path']['uid'] = uid
        rec['segmented_path']['odid'] = odid

#%%
records[0]['segmented_path'].head()

#%%
import pandas as pd
import geopandas as gpd

# Collect all non-empty segmented_path GeoDataFrames
gdfs = [r['segmented_path'] for r in records if 'segmented_path' in r and r['segmented_path'] is not None]

# Concatenate into a single GeoDataFrame
all_segmented_paths = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), crs='EPSG:4326')

all_segmented_paths.head()

#%% add these to the success files
success_gdf_final = pd.concat([success_gdf, all_segmented_paths])
success_gdf_final.head()

#%%
print(success_gdf_final.odid.nunique())

#%%
from shapely.geometry import Point

success_gdf_final['orig_wkt'] = success_gdf_final['orig'].apply(
    lambda p: p.wkt if isinstance(p, Point) else None
)
success_gdf_final['dest_wkt'] = success_gdf_final['dest'].apply(
    lambda p: p.wkt if isinstance(p, Point) else None
)

success_gdf_final = success_gdf_final.drop(columns=['orig', 'dest'])

success_gdf_final.to_parquet(r"D:\Paper2_shortestpath_osmways\shortestpath_osmways_output_final/shortestpath_osmways_output_final.parquet")