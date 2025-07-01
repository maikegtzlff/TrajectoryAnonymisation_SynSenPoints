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


    # update actual number of points lost
    #u_traj_gdf.loc[mask, 'diff'] = u_traj_gdf.loc[mask, 'diff'] - 1  # do not count yourself
    # only of interest if not 0
    #u_traj_gdf.loc[mask & (u_traj_gdf['diff'] == 0), 'diff'] = np.nan 


    # (5) return cloaked trajectories, with first and last points labelled for shortest path algorithm
    return(u_traj_gdf, u_mcp_info_cloaking_geom)


#%% test function
u_c_i_test, u_cloakinggeom_test = get_cloaked_id(u_t_akl, 2, range(400,500))
u_c_i_test.head()

#%%
print(u_c_i_test['gap_label'].value_counts(dropna=False))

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



#%% look at these in qgis
geom_cols = [col for col in u_c_i_test_fshrtstpth_tid.columns if u_c_i_test_fshrtstpth_tid[col].dtype.name == 'geometry']
print(geom_cols)
#%%
gdf = u_c_i_test_tid.drop(columns=['mcp_geometry_raw', 'mcp_geometry_poi_rmvd'])
gdf.explore()
#%%
gdf_lastFirst = u_c_i_test_tid.drop(columns=['mcp_geometry_raw', 'mcp_geometry_poi_rmvd'])


#%%
print(print(os.getcwd()))
gdf.to_file("C:/Users/Maike/u_c_i_test_tid_min2e.gpkg", driver="GPKG")
gdf_lastFirst.to_file("C:/Users/Maike/firstLast_min2e.gpkg", driver="GPKG")

#%% raw tid
u_t_akl_tid = u_t_akl[u_t_akl['tid'] == u_c_i_test.tid.unique()[0]] # '20190106_53d2729719dbdd937dc6ce9785d507034fc5ade0'
geom_cols = [col for col in u_t_akl_tid.columns if u_t_akl_tid[col].dtype.name == 'geometry']
print(geom_cols)
u_t_akl_tid = u_t_akl_tid.drop(columns=['mcp_geometry_raw', 'mcp_geometry_poi_rmvd'])

u_t_akl_tid.to_file("C:/Users/Maike/rawtid_min2e.gpkg", driver="GPKG")

#%%
geom_cols = [col for col in u_cloakinggeom_test.columns if u_cloakinggeom_test[col].dtype.name == 'geometry']
print(geom_cols)
u_cloakinggeom_test = u_cloakinggeom_test.drop(columns=['mcp_geometry', 'densified_geometry', 'longestline', 'mcp_centroid_geometry', 'randPoint_MCP'])
#%%
u_cloakinggeom_test.to_file("C:/Users/Maike/u_cloakinggeom_test_min2e.gpkg", driver="GPKG")


#%% #################################################################
def fill_cloaked_t(cloadked_t_gdf, mob_roadnetwork):
    # (1) find shortest path between first and last trajectory point before/after the cloaking zone

    # (2) add trajectory points to shortest path - based on median movement behaviour