#%% adding corrected osmid one by one
import geopandas as gpd

#mapmatched_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/mapmatched_150kmh_onOsmid.parquet')
#cloaked_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/cloaked_150kmh_onOsmid.parquet')
#filled_points_assigned = gpd.read_parquet(r'E:\paper2\Data\trajectories\tpointsOnOsmid/filled_150kmh_onOsmid.parquet')

# had to clip points to landmasses because snearest join did not have a max distance set
#mapmatched_points_assigned = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\mapmatchedTraj150kmh_osmid_aklCouncilClip.gpkg')
#cloaked_points_assigned = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\CloakedTraj150kmh_osmid_aklCouncilClip.gpkg ')
filled_points_assigned = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\FilledTraj150kmh_osmid_aklCouncilClip.gpkg')


#%% adjust osmid assignment
#mm_osmidCorrected = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\debugging\mapmatchedPoints_osmidCorrected.gpkg')
f_osmidCorrected = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\debugging\filledPoints_osmidCorrected.gpkg')

# reduce columns
#mm_osmidCorrected = mm_osmidCorrected[['point_id', 'osmid_best', 'osmid_final']].copy()
f_osmidCorrected = f_osmidCorrected[['orig_point_id', 'point_id', 'osmid_best', 'osmid_final']].copy()

# create final osmid column for these subsets, then merge back to full dfs
#mm_osmidCorrected['osmid_final'] = mm_osmidCorrected['osmid_final'].fillna(mm_osmidCorrected['osmid_best'])
f_osmidCorrected['osmid_final'] = f_osmidCorrected['osmid_final'].fillna(f_osmidCorrected['osmid_best'])

#mm_osmidCorrected = mm_osmidCorrected.drop(columns="osmid_best")
f_osmidCorrected = f_osmidCorrected.drop(columns=["osmid_best", "point_id"])

#%% now add  these back to the full df
# do not forget about cloaked osmids
#mapmatched_points_assigned = mapmatched_points_assigned.merge(mm_osmidCorrected, on='point_id', how='left')
#cloaked_points_assigned = cloaked_points_assigned.merge(mm_osmidCorrected, on='point_id', how='left')
filled_points_assigned = filled_points_assigned.merge(f_osmidCorrected, on='orig_point_id', how='left')


# now fill nan with osmids
#mapmatched_points_assigned['osmid_final'] = mapmatched_points_assigned['osmid_final'].fillna(mapmatched_points_assigned['osmid_best'])
#cloaked_points_assigned['osmid_final'] = cloaked_points_assigned['osmid_final'].fillna(cloaked_points_assigned['osmid_best'])
filled_points_assigned['osmid_final'] = filled_points_assigned['osmid_final'].fillna(filled_points_assigned['osmid_best'])



#%%
filled_points_assigned["osmid_best"] = filled_points_assigned["osmid_best"].astype(int)
filled_points_assigned["osmid_final"] = filled_points_assigned["osmid_final"].astype(int)
filled_points_assigned.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')