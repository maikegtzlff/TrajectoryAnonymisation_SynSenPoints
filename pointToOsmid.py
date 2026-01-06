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
import geopandas as gpd

def assign_best_osmid(points_gdf, roads_gdf, 
                      point_id_col='point_id', 
                      road_name_point_col=None, 
                      road_name_road_col='road_name', 
                      distance_col='dist_to_edge'):
    """
    Assigns exactly one osmid per point based on nearest road and optional road name matching.
    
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
        how='left'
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
        best_match[[point_id_col, 'osm_id']],
        on=point_id_col,
        how='left'
    ).rename(columns={'osm_id':'osmid_best'})
    
    return result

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