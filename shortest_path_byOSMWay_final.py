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
df = gpd.read_parquet(r"d:\Paper2\splitD_redoOriginalsplit1A\od_restructured_redColumns_split2.parquet")
odid_shortestpaths = gpd.read_parquet(r"D:\Paper2\output\odid_shortestPath_final/shortestPath_cloakedAreas.parquet") # odid that have a working shortest path

# select shortest path that works
matches = df['odid'][df['odid'].isin(odid_shortestpaths.odid.unique())]
matches = df['odid'][df['odid'].isin(odid_shortestpaths.odid.unique())]

if not matches.empty:
    # pick up to 3 random matches (or fewer if less than 3 exist)
    three_values = matches.sample(
        n=min(3, len(matches)),     # never sample more than available
        random_state=None           # optional: set a seed if you need reproducible results
    ).unique()                      # .unique() to avoid accidental duplicates
    print(three_values)

    # filter df to only those three
    sp = df[df['odid'].isin(three_values)]
else:
    print("No match found")
sp




#%% functions
def shortest_path_nodes(row):
    # ensure origin and destination nodes are different 
    if row['orig_node'] == row['dest_node']:
        print(f"Warning: origin and destination snapped to the same node {row['orig_node']}")
        return None
    return nx.shortest_path(G, row['orig_node'], row['dest_node'], weight='length')

def nodes_to_edges(node_list, edges_gdf):
    rows = []
    for u, v in zip(node_list[:-1], node_list[1:]):
        # edges are stored oneway so look at both directions
        candidates = edges_gdf[
            ((edges_gdf['u']==u) & (edges_gdf['v']==v)) |
            ((edges_gdf['u']==v) & (edges_gdf['v']==u))
        ]
        if not candidates.empty:
            rows.append(candidates.iloc[0])
        else:
            print(f"No match for pair ({u}, {v})")
    return gpd.GeoDataFrame(rows, crs=edges_gdf.crs)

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

#%% prep data
# extract coordinates
sp['orig'] = sp['geometry'].apply(lambda geom: geom.geoms[0])
sp['dest'] = sp['geometry'].apply(lambda geom: geom.geoms[1])



# takes a while, parallelise from here on
#%% get shortest path along nodes
# snap origin destintaion to nearest node
sp['orig_node'] = sp['orig'].apply(lambda pt: ox.distance.nearest_nodes(G, pt.x, pt.y))
sp['dest_node'] = sp['dest'].apply(lambda pt: ox.distance.nearest_nodes(G, pt.x, pt.y))

# compute shortest path on the graph - list of nodes along the shortest path
sp['path_error'] = sp.apply(lambda row: row['orig_node'] == row['dest_node'], axis=1)
sp['path_nodes'] = sp.apply(shortest_path_nodes, axis=1) # path_nodes is a list of node IDs forming the shortest path

# must filter for valid shortest paths
sp_paths = sp[sp['path_nodes'].notna()] # valid shortest path if not empty

#%% get edges along shortest path
# Example for first row
edges_path = nodes_to_edges(sp.iloc[0]['path_nodes'], edges)
print(edges_path.empty) # should not be empty
# add odid key back
edges_path['odid'] = sp.iloc[0]['odid']
edges_path

   

#%% now segment by osm way id
segmented_path = segment_path_by_way(edges_path, way_id_col='id')
# check crs is present
segmented_path.crs

#%% Now each row is one OSM way and we have the odid key
segmented_path.head()
