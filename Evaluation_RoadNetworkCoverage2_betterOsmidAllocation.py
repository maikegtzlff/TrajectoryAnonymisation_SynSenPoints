#%% load data
import geopandas as gpd

# roads
osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')

#%% trajectories
import geopandas as gpd

mapmatched_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/mapmatched_150kmh_onOsmid.parquet')
cloaked_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/cloaked_150kmh_onOsmid.parquet')
filled_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/filled_150kmh_onOsmid.parquet')


#%% compare point_id and osm id assignemnt
# point_id and osmid
import pandas as pd

# keep only relevant columns
# i know that map_matched and cloaked have been assigned the same points, so only look at filled compared to mapmatched
d1 = mapmatched_points_assigned[['point_id', 'osmid_best']].copy()
d2 = filled_points_assigned[['orig_point_id', 'osmid_best']].copy()
d2 = d2.rename(columns={"orig_point_id": "point_id"})

# merge on point_id
m = d1.merge(
    d2,
    on='point_id',
    how='inner', # only keeping matching point_ids
    suffixes=('_mm', '_f')
)

# find inconsistencies
inconsistent = m[m['osmid_best_mm'] != m['osmid_best_f']]
inconsistent.empty # False! points have NOT been assigned the same osmid!!!

#%%
inconsistent # but only 30 rows have different osmid! - better than before
# look at these in qgis?
# should keep the osmid from map-matched points, as this is the one that matches cloaking -i.e., would be consistent

#%% inconsistent df has no geometry
mm_c_osmids = inconsistent.osmid_best_mm.unique()
f_osmids = inconsistent.osmid_best_f.unique()
pid = inconsistent.point_id.unique()

# select these points from the gdfs
mapmatched_points_assigned[mapmatched_points_assigned['point_id'].isin(pid)].to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\debugging/mapmatchedPoints.parquet')
filled_points_assigned[filled_points_assigned['orig_point_id'].isin(pid)].to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\debugging/filledPoints.parquet')

# also select these osmids from the edges df
osm_roads_akl[osm_roads_akl['osm_id'].isin(mm_c_osmids)].to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\debugging/mapmatchedEdges.parquet')
osm_roads_akl[osm_roads_akl['osm_id'].isin(f_osmids)].to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\debugging/filledEdges.parquet')




#%% adjust osmid assignment
mm_osmidCorrected = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\debugging\mapmatchedPoints_osmidCorrected.gpkg')
c_osmidCorrected = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\debugging\filledPoints_osmidCorrected.gpkg')

# reduce columns
mm_osmidCorrected = mm_osmidCorrected[['point_id', 'osmid_best', 'osmid_final']].copy()
c_osmidCorrected = c_osmidCorrected[['orig_point_id', 'point_id', 'osmid_best', 'osmid_final']].copy()

# create final osmid column for these subsets, then merge back to full dfs
mm_osmidCorrected['osmid_final'] = mm_osmidCorrected['osmid_final'].fillna(mm_osmidCorrected['osmid_best'])
c_osmidCorrected['osmid_final'] = c_osmidCorrected['osmid_final'].fillna(c_osmidCorrected['osmid_best'])

mm_osmidCorrected = mm_osmidCorrected.drop(columns="osmid_best")
c_osmidCorrected = c_osmidCorrected.drop(columns=["osmid_best", "point_id"])

#%% now add  these back to the full df
# do not forget about cloaked osmids
mapmatched_points_assigned = mapmatched_points_assigned.merge(mm_osmidCorrected, on='point_id', how='left')
cloaked_points_assigned = cloaked_points_assigned.merge(mm_osmidCorrected, on='point_id', how='left')
filled_points_assigned = filled_points_assigned.merge(c_osmidCorrected, on='orig_point_id', how='left')

 

# no fill nan with osmids
mapmatched_points_assigned['osmid_final'] = mapmatched_points_assigned['osmid_final'].fillna(mapmatched_points_assigned['osmid_best'])
cloaked_points_assigned['osmid_final'] = cloaked_points_assigned['osmid_final'].fillna(cloaked_points_assigned['osmid_best'])
filled_points_assigned['osmid_final'] = filled_points_assigned['osmid_final'].fillna(filled_points_assigned['osmid_best'])


#%% clip data to central Auckland

#%% now create figures

#%% (1) RAW number of points per road segment

#%% (2)