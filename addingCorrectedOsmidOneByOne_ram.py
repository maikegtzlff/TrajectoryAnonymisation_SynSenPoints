#%% adding corrected osmid one by one
import geopandas as gpd

#mapmatched_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/mapmatched_150kmh_onOsmid.parquet')
cloaked_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/cloaked_150kmh_onOsmid.parquet')
#filled_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/filled_150kmh_onOsmid.parquet')



#%% adjust osmid assignment
mm_osmidCorrected = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\debugging\mapmatchedPoints_osmidCorrected.gpkg')
#c_osmidCorrected = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\debugging\filledPoints_osmidCorrected.gpkg')

# reduce columns
mm_osmidCorrected = mm_osmidCorrected[['point_id', 'osmid_best', 'osmid_final']].copy()
#c_osmidCorrected = c_osmidCorrected[['orig_point_id', 'point_id', 'osmid_best', 'osmid_final']].copy()

# create final osmid column for these subsets, then merge back to full dfs
mm_osmidCorrected['osmid_final'] = mm_osmidCorrected['osmid_final'].fillna(mm_osmidCorrected['osmid_best'])
#c_osmidCorrected['osmid_final'] = c_osmidCorrected['osmid_final'].fillna(c_osmidCorrected['osmid_best'])

mm_osmidCorrected = mm_osmidCorrected.drop(columns="osmid_best")
#c_osmidCorrected = c_osmidCorrected.drop(columns=["osmid_best", "point_id"])

#%% now add  these back to the full df
# do not forget about cloaked osmids
#mapmatched_points_assigned = mapmatched_points_assigned.merge(mm_osmidCorrected, on='point_id', how='left')
cloaked_points_assigned = cloaked_points_assigned.merge(mm_osmidCorrected, on='point_id', how='left')
#filled_points_assigned = filled_points_assigned.merge(c_osmidCorrected, on='orig_point_id', how='left')


# no fill nan with osmids
#mapmatched_points_assigned['osmid_final'] = mapmatched_points_assigned['osmid_final'].fillna(mapmatched_points_assigned['osmid_best'])
cloaked_points_assigned['osmid_final'] = cloaked_points_assigned['osmid_final'].fillna(cloaked_points_assigned['osmid_best'])
#filled_points_assigned['osmid_final'] = filled_points_assigned['osmid_final'].fillna(filled_points_assigned['osmid_best'])



#%%
mapmatched_points_assigned["osmid_best"] = mapmatched_points_assigned["osmid_best"].astype(int)
mapmatched_points_assigned["osmid_final"] = mapmatched_points_assigned["osmid_final"].astype(int)
mapmatched_points_assigned.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/mapmatchedTraj_roadSegments_finalOSMID.parquet')