
#%%
import geopandas as gpd

def assign_best_osmid(points_gdf, roads_gdf, 
                      point_id_col='point_id', 
                      road_name_point_col=None, 
                      road_name_road_col='road_name', 
                      distance_col='dist_to_edge',
                      max_dist =100):
    """
    Assigns exactly one osmid per point based on nearest road and optional road name matching.
    Assign exactly one osmid per point if within max_dist (meters).
    Points farther away remain unassigned (NaN).
    
    Parameters
    ----------
    points_gdf : GeoDataFrame
        Points to assign osmid.
    roads_gdf : GeoDataFrame
        Road segments with osmid and road_name columns.
    point_id_col : str
        Column name for unique point identifiers.
    road_name_point_col : str or None
        Column in points_gdf with preferred road name. If None, only distance is used.
    road_name_road_col : str
        Column in roads_gdf with road name.
    distance_col : str
        Name for distance column from sjoin_nearest.
    
    Returns
    -------
    GeoDataFrame
        Original points_gdf with new 'osmid_best' column assigned.
    """
    
    # Step 1: sjoin_nearest
    nearest = gpd.sjoin_nearest(
        points_gdf, roads_gdf,
        distance_col=distance_col,
        how='left', 
        max_distance= max_dist
    )

    # Step 2: optional road name match
    if road_name_point_col:
        nearest['name_match'] = nearest[road_name_road_col] == nearest[road_name_point_col]
    else:
        nearest['name_match'] = True  # all candidates equal if no name preference

    # Step 3: sort for deterministic choice
    # prioritize name match, then smallest distance, then smallest osmid
    nearest_sorted = nearest.sort_values(
        [point_id_col, 'name_match', distance_col, 'osm_id'], 
        ascending=[True, False, True, True]
    )

    # Step 4: pick the first candidate per point
    best_match = nearest_sorted.groupby(point_id_col, as_index=False).first()

    # Step 5: merge back to original points
    result = points_gdf.merge(
        best_match[[point_id_col, 'osm_id', distance_col]],
        on=point_id_col,
        how='left'
    ).rename(columns={'osm_id':'osmid_best'})
    
    return result

#%%
if __name__ == "__main__":
    #%%
    import geopandas as gpd
    osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
    osm_roads_akl.to_crs(2193, inplace=True) 

    print(osm_roads_akl.head())

    #%% load data
    import pandas as pd

    # mapmatched
    gdf = gpd.read_parquet(r'e:\paper2\Figures\dfs\mapomatched_traj_speed.parquet')

    # cloaked
    #gdf = gpd.read_parquet(r'e:\paper2\Figures\dfs\cloaked_traj_speed.parquet')

    # filled
    #gdf = gpd.read_parquet(r'e:\paper2\Figures\dfs\filled_traj_speed.parquet')
    #gdf['speed_kmh'] = gdf['speed'] * 3.6
    #gdf['hour'] = pd.to_datetime(gdf['unix_timestamp'], unit='s', utc=True).dt.tz_convert('Pacific/Auckland').dt.hour

    # must be in 2193 for spatialjoin and calculations in m
    gdf.to_crs(2193, inplace=True)
    print(gdf.crs)

    # noise filtering: remove points over 150km/h
    gdf = gdf[gdf['speed_kmh'] <= 150].copy()

    # adding speed classifications

    # classify time of day
    def classify_hour(h):
        if h >= 20 or h <= 6:
            return 'Nighttime'
        elif 7 <= h <= 9:
            return 'Morning Peak'
        elif 10 <= h <= 16:
            return 'Flat Peak'
        elif 17 <= h <= 19:
            return 'Evening Peak'

    gdf['time_period'] = gdf['hour'].apply(classify_hour)






    #%%
    points_assigned = assign_best_osmid(
        gdf,
        osm_roads_akl,
        point_id_col='point_id',
        road_name_point_col='match_roadname',  # filled df has no road name column (currently)
        road_name_road_col='name'        
    ) # finished after 38 minutes for the cloaked data
    # finished after 64 minutes for map-matched trajectories

    #%%
    points_assigned.head()

    #%% 
    points_assigned.to_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/mapmatched_150kmh_onOsmid.parquet')

    #%% are these the same for cloaked and map-matched? if so get road_name for filled trajectories and do the same
    # road  name (and osmid) for synthetic trajectories should be stored based on shortest path
    import geopandas as gpd
    mapmatched_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/mapmatched_150kmh_onOsmid.parquet')
    cloaked_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/cloaked_150kmh_onOsmid.parquet')

    #%%
    #%% compare point_id and osm id assignemnt
    # point_id and osmid
    import pandas as pd

    # keep only relevant columns
    mapmatched_points_assigned = mapmatched_points_assigned[['point_id', 'osmid_best']].copy()
    cloaked_points_assigned = cloaked_points_assigned[['point_id', 'osmid_best']].copy()

    # merge on point_id
    m = mapmatched_points_assigned.merge(
        cloaked_points_assigned,
        on='point_id',
        how='inner', # only keeping matching point_ids
        suffixes=('_mm', '_c')
    )

    # find inconsistencies
    inconsistent = m[m['osmid_best_mm'] != m['osmid_best_c']]
    inconsistent.empty # True! points have been assigned the same osmid!!!


    #%% must now get this osmid for the synthetic trajectories
    # requires synthetic trajectoires to have a road name column
    # (and ideally the original point_id, but not necesarrily)
    # look at this one, created 6 mins before the release version
    import geopandas as gpd
    filled_t = gpd.read_parquet(r'e:\paper2\Data\shortestpath_output\syntheticTrajPoints\traj_filled_baseline_ShiftedTimestamps_gapAware.parquet')
    filled_t.columns # has match_roadnmane and pointd_id

    # these trajectories do not hae a speed column yet. the speed_mps is for synthetic trajectories only

    #%% get osmid column first
    points_assigned = assign_best_osmid(
        filled_t,
        osm_roads_akl,
        point_id_col='point_id'#,
        #road_name_point_col='match_roadname',  
        #road_name_road_col='name'        
    ) # finished after 14 minutes!

    print(len(points_assigned))
    print(len(filled_t))
    #%% then update point_ids accordingly and keep track of original point_d
    #%% fill uid, lat and long are updated later
    # same tid_subid = same uid
    # could also seperate uid from tid
    points_assigned['uid'] = (
        points_assigned.groupby('tid_subid')['uid']
        .transform(lambda s: s.ffill().bfill())
    )
    print(points_assigned.uid.isna().any())

    #%% get final point id
    points_assigned['pt_seq'] = points_assigned.groupby('tid_subid').cumcount() + 1
    points_assigned['final_point_id'] = (
        points_assigned['uid'].astype(str)
        + '_'
        + points_assigned['unix_timestamp_final'].astype(str)
        + '_'
        + points_assigned['pt_seq'].astype(str)
    )

    #%% updating column names
    points_assigned = points_assigned.rename(columns={'point_id': 'orig_point_id', 'unix_timestamp': 'orig_unix_timestamp'})
    points_assigned = points_assigned.rename(columns={'final_point_id': 'point_id', 'unix_timestamp_final': 'unix_timestamp'})

    #%% reduce columns
    traj_filled_release = points_assigned[['uid', 'orig_unix_timestamp', 'unix_timestamp', 'orig_point_id', 'point_id', 'tid_subid', 'match_geometry', 'speed_mps', 'speed_source', 'unix_timestamp_shifted', 'overlap_time_gap_sec', 'match_roadname', 'osmid_best']].copy()

    #%% match_geometry - rename to geometry
    traj_filled_release = traj_filled_release.rename(columns={'match_geometry': 'geometry'})
    traj_filled_release = traj_filled_release.set_geometry('geometry')
    traj_filled_release.crs
    #%% update lat and lng columns
    traj_filled_release = traj_filled_release.to_crs(4326)
    print(traj_filled_release.crs)
    # these are the map-matched geometries!
    traj_filled_release['lng_4326'] = traj_filled_release.geometry.x 
    traj_filled_release['lat_4326'] = traj_filled_release.geometry.y
    traj_filled_release = traj_filled_release.to_crs(2193)
    print(traj_filled_release.crs)
    traj_filled_release.head()

    #%% export just in case
    traj_filled_release.to_parquet(r'E:\paper2\Data\shortestpath_output\syntheticTrajPoints/filled_origPointId.parquet')
    traj_filled_release.to_parquet(r'E:\paper2\Data\shortestpath_output\syntheticTrajPoints/filled_origPointId.parquet')



    #%% then calculate speed, remove points with speeds over 150kmh
    #prep df
    import pandas as pd

    import movingpandas as mpd
    import warnings
    warnings.filterwarnings("ignore")
    mpd.show_versions()

    # TrajectoryCollection requires CRS in meters and timestamp as datetime
    traj_filled_release['unix_timestamp_dt'] = pd.to_datetime(traj_filled_release['unix_timestamp'], unit='s')
    traj_filled_release['unix_timestamp_dt'] = traj_filled_release['unix_timestamp_dt'].dt.tz_localize('UTC').dt.tz_convert('Pacific/Auckland')


    #%%
    traj_collection = mpd.TrajectoryCollection(traj_filled_release, "tid_subid", t="unix_timestamp_dt")
    print(traj_collection) # TrajectoryCollection with 19021 trajectories 

    #%% calculate speed and length
    traj_collection.add_speed(
        overwrite=True,  # overwrite existing speed column if present
        col_name='filled_speed_mps'  # col name is still speed
    )

    #CPU times: total: 10min 15s
    #Wall time: 10min 25s
    #%%
    traj_filled_release_speed = traj_collection.to_point_gdf()
    traj_filled_release_speed = traj_filled_release_speed.reset_index()
    traj_filled_release_speed.head()

    #%% what is my median speed?
    print(traj_filled_release_speed.speed.median()) #6.9 = 25km/h
    print(traj_filled_release_speed.speed.min()) # 0
    print(traj_filled_release_speed.speed.max()) #9446 = 34,005.6 km/h

    #%% look at high speeds
    # Convert m/s → km/h
    traj_filled_release_speed['speed_kmh'] = traj_filled_release_speed['speed'] * 3.6

    traj_filled_release_speed[traj_filled_release_speed['speed_kmh']> 150] #24,328  rows

    #%% export as backup
    traj_filled_release_speed.to_parquet(r'E:\paper2\Figures\dfs/filled_traj_speed_osmid.parquet')




    #%% calculate trajectory length
    import pandas as pd

    traj_stats_filled = []

    for traj in traj_collection.trajectories:
        traj_stats_filled.append({
            'tid_subid': traj.id,      # trajectory ID (from obj_id_col)
            'filled_length_m': traj.get_length()  # total distance in meters
        })

    traj_lengths_df_filled = pd.DataFrame(traj_stats_filled)


    #%%
    traj_lengths_df_filled.to_parquet(r'E:\paper2\Figures\dfs/filled_traj_length_6Jan.parquet')


    #%% add length to traj df
    print(len(traj_filled_release_speed))
    traj_filled_release_speed_length = traj_filled_release_speed.merge(traj_lengths_df_filled, on='tid_subid')
    print(len(traj_filled_release_speed_length))

    #%% rename columns
    traj_filled_release_speed_length = traj_filled_release_speed_length.rename(columns={
        'length_m': 'filled_length_m',
        'speed': 'filled_speed',
        'speed_kmh': 'filled_speed_kmh'
    })
    traj_filled_release_speed_length.head()


    #%% look at high speeds again
    total_points = len(traj_filled_release_speed_length)
    points_over_150 = len(traj_filled_release_speed_length[traj_filled_release_speed_length['filled_speed_kmh'] > 150])

    percentage = (points_over_150 / total_points) * 100
    print(percentage) #0.33%

    #%%
    traj_filled_release_speed_length.to_parquet(r'E:\paper2\Figures\dfs/filled_traj_speedLength_osmid.parquet')

    #%% now only keep the ones under 150kmh
    traj_filled_release_speed_length150 = traj_filled_release_speed_length[traj_filled_release_speed_length['filled_speed_kmh']<= 150]
    traj_filled_release_speed_length150.to_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/filled_150kmh_onOsmid.parquet')


