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


#%% why does filled_points have na osmid and mapmatched and cloaked did not?
filled_points_assigned[
    filled_points_assigned["osmid_best"].isna() | filled_points_assigned["osmid_final"].isna()
] # 520,869 points! that is a lot
# out of 7218135
# match_roadname is none! these might be the synthetic trajectories - because all match_roadname are nan
# filled_points_assigned[filled_points_assigned["osmid_best"].isna() | filled_points_assigned["osmid_final"].isna()]['match_roadname'].notna().any()


#%% assign osmid for the missing ones
filled_points_assigned = filled_points_assigned.to_crs(2193)

# only look at the missing osmid ones
missingosmid_filled_points_assigned = filled_points_assigned[filled_points_assigned["osmid_best"].isna() | filled_points_assigned["osmid_final"].isna()]
missingosmid_filled_points_assigned = missingosmid_filled_points_assigned[['orig_point_id', 'point_id', 'unix_timestamp', 'geometry', 'osmid_best', 'osmid_final']].copy()
print(len(missingosmid_filled_points_assigned))
print(missingosmid_filled_points_assigned.orig_point_id.nunique()) # 0 - because all of these are new!
print(missingosmid_filled_points_assigned.point_id.nunique()) # same as length, so this is unique and can be used for merge

#%%
missingosmid_filled_points_assigned.drop(columns=['orig_point_id', 'unix_timestamp', 'osmid_best', 'osmid_final'], inplace=True)
missingosmid_filled_points_assigned.head()
#%% find osmid for these points
from pointToOsmid import assign_best_osmid

#missingosmid_filled_points_assigned = missingosmid_filled_points_assigned.drop(columns='osmid_best')
osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
osm_roads_akl.to_crs(2193, inplace=True) 

points_assigned = assign_best_osmid(
        missingosmid_filled_points_assigned,
        #syntraj_base_nodup,
        osm_roads_akl,
        point_id_col='point_id',
        road_name_road_col='road_name' 
)

points_assigned.head()

#%% are there nan?
points_assigned.reset_index(drop=True,inplace=True)
print(points_assigned['osmid_best'].isna().any()) # True
points_assigned[points_assigned['osmid_best'].isna()] # 162455 - too many, out of 520869
# runn on full roads df instead - all succesfully assigned - not on second run!

#%%
print(points_assigned.dist_to_edge.median())
print(points_assigned.dist_to_edge.max()) # 58 (was set to 100)

#%% update osmid_final to be consistent
points_assigned['osmid_final'] = points_assigned['osmid_best'].astype(int) 
points_assigned.head() 

#%% add point assignment to full df
# drop unecessary columns
points_assigned_red = points_assigned[['point_id','osmid_best', 'osmid_final', 'dist_to_edge']].copy()
 
print(len(filled_points_assigned))
points_assigned_red = points_assigned_red.rename(columns={'osmid_best': 'osmid_best_syn', 'osmid_final': 'osmid_final_syn'})

filled_points_assigned_final = filled_points_assigned.merge(points_assigned_red, on='point_id', how='left')
print(len(filled_points_assigned_final))
filled_points_assigned_final.head()

#%%
filled_points_assigned_final.drop(columns=['__index_level_0__'], inplace=True)
filled_points_assigned_final.head()

#%% fill nas with osmid_syn
print(filled_points_assigned_final['osmid_final'].isna().any())
print(filled_points_assigned_final['osmid_best'].isna().any())
filled_points_assigned_final['osmid_final'] = filled_points_assigned_final['osmid_final'].fillna(filled_points_assigned_final['osmid_final_syn'])
filled_points_assigned_final['osmid_best'] = filled_points_assigned_final['osmid_best'].fillna(filled_points_assigned_final['osmid_best_syn'])
print(filled_points_assigned_final['osmid_final'].isna().any())
print(filled_points_assigned_final['osmid_best'].isna().any())

#%% export asigned osmid
filled_points_assigned_final["osmid_best"] = filled_points_assigned_final["osmid_best"].astype(int)
filled_points_assigned_final["osmid_final"] = filled_points_assigned_final["osmid_final"].astype(int)
filled_points_assigned_final.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')

