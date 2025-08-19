#%% link to other functions
import geopandas as gpd
import numpy as np

os.chdir('D:/')
import s_stopdetection as stpdt # stop detection code from D drive
import s_clustering as clst
import c_mcp as mcp
import c_cloaking as clk



from importlib import reload
#reload(stpdt)
#reload(clst)

#%% load data

t = gpd.read_parquet("//tsclient/R/AdvancedCloaking/data/UberMedia/traj_gdf_nf_active_desc_stps_senpts_rmvd.parquet") # not clipped to Auckland! 

# one user, not clipped to Auckland
u_t = t[t['uid'] =='53d2729719dbdd937dc6ce9785d507034fc5ade0'].copy() 
u_t.drop(columns=['stop_id'], inplace=True)

# clip to Auckland
import osmnx as ox
auckland_boundary = ox.geocode_to_gdf("Auckland, New Zealand")
auckland_boundary.to_crs(u_t.crs, inplace=True)
u_t_akl = gpd.clip(u_t, auckland_boundary) # clipping trajectories of one user to Auckland boundary

#%% helper function to get previous and next valid point_id_t
def get_prev_point(sub_df):
    result = []
    prev_valid = None
    for idx, row in sub_df.iterrows():
        result.append(prev_valid)
        if row['cloaking'] != 'sensitive':
            prev_valid = row['point_id_t']
    return pd.Series(result, index=sub_df.index)

def get_next_point(sub_df):
    result = []
    next_valid = None
    for idx, row in sub_df[::-1].iterrows():
        result.insert(0, next_valid)
        if row['cloaking'] != 'sensitive':
            next_valid = row['point_id_t']
    return pd.Series(result, index=sub_df.index)

#%% function returning first and last point before/after cloaking geometry -  for one trajectory and one cluster only.
#  has to be rerun after every cloaking, as cloaking geometry is random
# --> inherently linked to cloaking, i.e., an update/addition to the existing cloaking function

# need specific point ids
# then identify gaps in point ids after cloaking

def get_cloaked_id(u_traj_gdf, sig_loc, cloaking_range, crs_stoppts=4326, crs_mcp = 2193,
                   stay_lenght_s=180, stay_diameter_m=65, 
                   cluster_r = 0.06, cluster_minpts = 4,
                   mcp_level = 95, n_iteration = 500, m_increase=51, cluster_id = 'cluster_id',
                   mpts=2):
    # (0) check input crs 
    if u_traj_gdf.crs != crs_stoppts:
        print('trajectories must be in epsg 4326 (radians) because of epsilon, otherwise we only get noisy clusters')
        u_traj_gdf.to_crs(crs_stoppts, inplace=True)
    
    if mpts < 1:
        raise ValueError("minimum number of 'missing' points after cloaking must be at least 1, ideally 2.")

    # (1) get stop points
    # must be 4326, CRS impacts stop detecion, which in trun impacts clustering. e.g., less stops detected in 4326, and only noisy clusters with parameters settings and epsg 2193
    traj_stop_points, lng_stops_lines, traj_gdf_nf_active_desc_stps = stpdt.get_mpd_stop_points(df=u_traj_gdf, stay_lenght_s=stay_lenght_s, stay_diameter_m=stay_diameter_m)
    # don't think lines and traj_gdf_nf_active_desc_stps are needed... - so why calculate them

    # (2) cluster stop points to identify significant locations
    rank_clustered_stppts= clst.get_ranked_clusters(traj_stop_points, cluster_r, cluster_minpts)

    # (3) cloaking
    # (3a) based on sig_loc, identify clusters to be cloaked
    rank_clustered_stppts_sigLoc = rank_clustered_stppts[rank_clustered_stppts['rank']<= sig_loc]
    # (3b) generate cloaking geometry for sig_loc of interest
    # crs must be in meters
    if rank_clustered_stppts_sigLoc.crs != crs_mcp:
        print('trajectories must be in epsg 2193 (meters) otherwise mcp is way too large')
        rank_clustered_stppts_sigLoc.to_crs(crs_mcp, inplace=True)

    u_mcp_info_cloaking_geom = clk.get_cloaking_geom_mcp(rank_clustered_stppts_sigLoc, mcp_level, cloaking_range, crs_mcp, n_iteration, m_increase, cluster_id)
    # (3c)
    #u_traj_gdf['point_id_t'] = u_traj_gdf.groupby('tid')['unix_timestamp'].rank(method='first').astype(int) # add new point_id to identify gaps in trajectory due to cloaking
    u_traj_gdf.sort_values(['tid', 'unix_timestamp'], inplace=True)
    u_traj_gdf['point_id_t'] = u_traj_gdf.groupby('tid').cumcount() + 1

    ### debugging - gaps in point_id_t?
    gaps = u_traj_gdf.groupby('tid')['point_id_t'].apply(lambda x: (x.diff().fillna(1) != 1).any())
    gapped_tids = gaps[gaps].index.tolist()

    if gapped_tids:
        raise ValueError(f"gaps found in point_id_t sequences for the following tid(s): {gapped_tids}")

    ###

    u_mcp_info_cloaking_geom.to_crs(u_traj_gdf.crs, inplace=True) # must have same crs
    points_intersect = gpd.sjoin(u_traj_gdf, u_mcp_info_cloaking_geom, predicate='intersects') 
    # removing points from trajectory
    # u_cloaked_t = u_traj_gdf[~u_traj_gdf.point_id.isin(points_intersect.point_id.unique())]
    # label points as sensitive
    u_traj_gdf['cloaking'] = np.nan  
    u_traj_gdf.loc[u_traj_gdf['point_id'].isin(points_intersect['point_id'].unique()), 'cloaking'] = 'sensitive'

    # (4) find id's of cloaked trajectory points
    u_traj_gdf = u_traj_gdf.sort_values(by=['tid', 'point_id_t'])

    # look at points remaining after cloaking only
    mask = u_traj_gdf['cloaking'].notna() # notna, akaka 'sensitive'
    # get number of points lost
    #u_cloaked_t['diff'] = u_cloaked_t.groupby('tid')['point_id_t'].diff()
    # only look at rows where mask is ture, i.e., trajectory points that are not sensitive
    # grouping the filtered rows by tid and calculating the difference between consecutive point_id_t values for each tid
    u_traj_gdf.loc[mask, 'diff'] = u_traj_gdf.loc[mask].groupby('tid')['point_id_t'].diff()

    # compare point_id_t within each tid
    # u_cloaked_t['prev_point'] = u_cloaked_t.groupby('tid')['point_id_t'].shift(1)
    # u_cloaked_t['next_point'] = u_cloaked_t.groupby('tid')['point_id_t'].shift(-1)
    u_traj_gdf.loc[mask, 'prev_point'] = u_traj_gdf.loc[mask].groupby('tid')['point_id_t'].shift(1)
    u_traj_gdf.loc[mask, 'next_point'] = u_traj_gdf.loc[mask].groupby('tid')['point_id_t'].shift(-1)

    # Identify where a gap exists before (first) or after (last) - find gaps due to cloaking/ sensitive points
    u_traj_gdf = u_traj_gdf.sort_values(by=['tid', 'point_id_t'])

    u_traj_gdf['prev_point'] = u_traj_gdf.groupby('tid', group_keys=False).apply(get_prev_point)
    u_traj_gdf['next_point'] = u_traj_gdf.groupby('tid', group_keys=False).apply(get_next_point)   

    # label first and last point before cloaked trajectory point
    u_traj_gdf['gap_label'] = None

    u_traj_gdf.loc[
        (u_traj_gdf['point_id_t'] - u_traj_gdf['prev_point'] > mpts) &
        (u_traj_gdf['cloaking'] != 'sensitive'),
        'gap_label'
    ] = 'first'

    u_traj_gdf.loc[
        (u_traj_gdf['next_point'] - u_traj_gdf['point_id_t'] > mpts) &
        (u_traj_gdf['cloaking'] != 'sensitive'),
        'gap_label'
    ] = 'last'

    # all point_ids should be represented as integers, not text
    u_traj_gdf[['prev_point', 'next_point']] = u_traj_gdf[['prev_point', 'next_point']].astype('Int64') 


    # update actual number of points lost
    #u_traj_gdf.loc[mask, 'diff'] = u_traj_gdf.loc[mask, 'diff'] - 1  # do not count yourself
    # only of interest if not 0
    #u_traj_gdf.loc[mask & (u_traj_gdf['diff'] == 0), 'diff'] = np.nan 


    # (5) return cloaked trajectories, with first and last points labelled for shortest path algorithm
    return(u_traj_gdf, u_mcp_info_cloaking_geom)


#%% test function
u_c_i_test, u_cloakinggeom_test = get_cloaked_id(u_t_akl, 2, range(400,500))
u_c_i_test.head()

#%% show full trajectory, colour by first and last
u_c_i_test_tid = u_c_i_test[u_c_i_test['tid'] == u_c_i_test.tid.unique()[0]]

cols_to_show = ['point_id_t', 'gap_label', 'geometry', 'cloaking']
gdf_subset = u_c_i_test_tid[cols_to_show]

m = u_cloakinggeom_test.explore(tiles='CartoDB positron',  popup=False, tooltip=False)

gdf_subset.explore(m=m, 
    popup=True,
    column='gap_label',  
    cmap='Set1'          
)




#%% #################################################################
def fill_cloaked_t(cloadked_t_gdf, mob_roadnetwork):
    '''
    cloadked_t_gdf should be mapmatched already
    '''
    # (0) remove original sensitive trajectory points

    # (1) find shortest path between first and last trajectory point before/after the cloaking zone
    # (1a) get the trajectory points you want to connect as point geometries

    # what if there is multiple gaps to fill?
    origin = ct[ct['gap_label'] == 'last']
    destination = ct[ct['gap_label'] == 'first']

    origin.to_crs(4326, inplace=True)
    destination.to_crs(4326, inplace=True)

    destination['name'] = 'Start'
    origin['name'] = 'End'

    print(origin.crs)
    print(destination.crs)

    origin[['name', 'geometry']] # point geometry

    # (2) add trajectory points to shortest path - based on median movement behaviour

#%%
u_c_i_test_tid[u_c_i_test_tid['gap_label'].notna()]

#%% this might be tedious, but is the best approach I can come up with right now
import pandas as pd

def get_odpairs(df):
    """
    input df must be map-matched
    returns list of dfs, each containing an origin and its matching destination
    """
    lasts = df[df['gap_label'] == 'last'].copy()
    origin_destination_list = []

    for i in range(len(lasts)):
        origin = lasts.iloc[[i]].copy()
        origin['OriginDestination'] = 'origin'

        destination_id = origin['next_point'].values[0]
        destination = df[df['point_id_t'] == destination_id].copy()
        destination['OriginDestination'] = 'destination'

        #combined = pd.concat([origin, destination], ignore_index=True)
        origin_destination_list.append(combined)
      

    return origin_destination_list



#%%
origindestination_l = get_odpairs(u_c_i_test_tid)

origindestination_l[1]

#%%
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

def shortest_path(od_df, network = 'drive'):
    '''
    origin and destination <geodataframe> crs 4326, network <str> drive, bike, walk
    return shortest path <GeoDataFrame>
    '''

    convex = od_df.unary_union.convex_hull
    
    graph_extent = convex.buffer(0.02)
    
    # fetching graph
    graph = ox.graph_from_polygon(graph_extent, network_type= network)
    
    # Reproject the graph
    graph_proj = ox.project_graph(graph)
    
    # Get the GeoDataFrame
    edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
    # Get CRS info UTM
    CRS = edges.crs
    
    # sepearte origin destination pair into their own df
    origin = od_df[od_df['OriginDestination'] == 'origin']
    destination = od_df[od_df['OriginDestination'] == 'destination']

    # Reproject all data
    origin_proj = origin.to_crs(crs=CRS)
    destination_proj = destination.to_crs(crs=CRS)
    
    # routes of shortest path
    #routes = gpd.GeoDataFrame()
    # update to include crs
    routes = gpd.GeoDataFrame(columns=['geometry'], crs='EPSG:4326')
    routes = routes.set_geometry('geometry')
    
    # Get nodes from the graph
    nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    
    # Iterate over origins and destinations
    for oidx, orig in origin_proj.iterrows():
        
        # Find closest node from the graph --> point = (latitude, longitude)

        closest_origin_node = ox.nearest_nodes(G=graph_proj, X=orig.geometry.x, Y=orig.geometry.y)
        
        # Iterate over targets
        for tidx, target in destination_proj.iterrows():
            # Find closest node from the graph --> point = (latitude, longitude)

            closest_target_node = ox.nearest_nodes(graph_proj,  X=target.geometry.x, Y=target.geometry.y)

            # Check if origin and target nodes are the same --> if they are --> skip
            if closest_origin_node == closest_target_node:
                print("Same origin and destination node. Skipping ..")
                continue
            
            # Find the shortest path between the points
            route = nx.shortest_path(graph_proj, 
                                     source=closest_origin_node, 
                                     target=closest_target_node, weight='length')
        
            # Extract the nodes of the route
            route_nodes = nodes.loc[route]
        
            # Create a LineString out of the route
            path = LineString(list(route_nodes.geometry.values))
        
            # Append the result into the GeoDataFrame
            # routes = routes.append([[path]], ignore_index=True)
            # updated to use concat instead of append
            new_row = gpd.GeoDataFrame([[path]], columns=['geometry'], geometry='geometry', crs=routes.crs)
            routes = pd.concat([routes, new_row], ignore_index=True)


    # Add a column name
    routes.columns = ['geometry']        

    # Set geometry
    routes = routes.set_geometry('geometry')
    
    # Set coordinate reference system
    routes.crs = nodes.crs
    
    return routes  

routes = shortest_path(origindestination_l[1])
routes.head()
#%%

m = origindestination_l[1].explore(
    column='OriginDestination',                       
    tiles='CartoDB positron',                
    marker_kwds={'radius': 6})

routes.explore(
    m=m,
    color='black')



#%% place  points on line string
print(routes.crs)
routes.to_crs(2193, inplace=True)
print(routes.crs)

line = routes.loc[0, 'geometry']

from shapely.geometry import Point

num_points = 10
points = [line.interpolate(float(i) / (num_points - 1), normalized=True) for i in range(num_points)]

# Convert to GeoDataFrame
points_gdf = gpd.GeoDataFrame(geometry=points)
points_gdf.set_crs(routes.crs, inplace=True)
print(points_gdf.crs)

m = origindestination_l[1].explore(
    column='OriginDestination',                       
    tiles='CartoDB positron',                
    marker_kwds={'radius': 6})
routes.explore(
    m=m,
    color='black')
points_gdf.explore(m=m, color='black')