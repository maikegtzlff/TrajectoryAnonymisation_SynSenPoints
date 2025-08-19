#%%
import os
import glob

import pandas as pd
import geopandas as gpd

#%%
folder_path = "R:/Paper2_LinkingTrajectories/Data/output/Ranui/Ranui_shortestPath"
gpkg_files = glob.glob(os.path.join(folder_path, "*.gpkg"))

s_sp_gdf = gpd.GeoDataFrame(
    pd.concat((gpd.read_file(f) for f in gpkg_files), ignore_index=True),
    crs=gpd.read_file(gpkg_files[0]).crs if gpkg_files else None
)

print(f"Loaded {len(gpkg_files)} files into one GeoDataFrame with {len(s_sp_gdf)} rows.")

#%%
s_sp_gdf.head(10).explore(tiles='CartoDB Positron', column='shortest_path_id_od')

#%%
s_sp_gdf.head()

#%% load map-matched speed information 
speed_gdf = gpd.read_parquet("R:/Paper2_LinkingTrajectories/Data/output/Ranui/Ranui_speed/t_Ranui_speednostops_od_o5_forShortestPath.parquet")

#%%
print(speed_gdf.crs)
speed_gdf = speed_gdf.set_crs(2193)
print(speed_gdf.crs)

speed_gdf.head() # checked timestamps, they are different for origin and destination (within each pair)

#%%
# s_sp_gdf # tid
# speed_gdf # tid, not necesariily on the same tid, as could path that road on a different day / a different user

# must assign points spatially to shortest paths

m = s_sp_gdf.head(10).explore(tiles='CartoDB Positron')
speed_gdf.head(500).explore(m=m) # not sure if these are map matched because i do see points off the road
# not being map-matched --> more difficult to assign to shortest path

#%% still have the point_id so comapre to map-matching df
# definitely usued final_match_geometry though...
gdf_orig_mapmatched = gpd.read_parquet("R:/Paper2_LinkingTrajectories/Data/debugging/Ranui_attributes_all_mapmatched_final.parquet")
print(len(gdf_orig_mapmatched)) # 162677
# look at all columns, maybe final_match_geometry is not the correct one to look at 
pd.set_option("display.max_columns", None)
gdf_orig_mapmatched.head() # or is final_match_geometry not the active geometry column? or is final_match geometry only for the first/last labels?

#%% 
print(gdf_orig_mapmatched.geometry) # final_match_geometry with some na
print(gdf_orig_mapmatched.crs) # wgs84

#%% is final_match_geometry nan when final_is_matched is False
# Select rows where final_is_matched is False
false_rows = gdf_orig_mapmatched[gdf_orig_mapmatched["final_is_matched"] == False]
# Check if all corresponding final_match_geometry are NaN
all_false_geom_nan = false_rows["final_match_geometry"].isna().all()
print("Is final_is_matched False only when final_match_geometry is NaN? ->", all_false_geom_nan)

geom_df = gdf_orig_mapmatched[
    (gdf_orig_mapmatched["final_is_matched"] == False) & 
    (gdf_orig_mapmatched["final_match_geometry"].notna())] # 206 rows

#match_xy_tuple
# they have a nearest valid geometry... must be shifted gap labels. not what we are interested in here. only look at the original geometries
# would be match_geometry instead of final_match_geometry. though duplicates would be ok?
#%% look at this in more depth
geom_df.is_matched.unique() # ['False', 'FALSE consecutive duplicate', 'nan']
# 'FALSE consecutive duplicate' would be ok
# nope, it would need to be 'TRUE consectuive ...', False is False

#%%
gdf_orig_mapmatched[['match_xy_tuple', 'match_geometry']].head()

#%%
gdf_orig_mapmatched.head(1000).explore(tiles='CartoDB Positron') # look map matched, others are not!!


#%%
gdf_orig_mapmatched = gdf_orig_mapmatched[['point_id', 'final_match_geometry', 'match_roadname']].dropna(subset=['final_match_geometry'])
print(len(gdf_orig_mapmatched)) # 151104
gdf_orig_mapmatched.head()

#%% update geometry to map-matched one (not sure what went wrong earlier)
# merge based on point_id, only keep left. compary geometry columns...
print(len(speed_gdf))
speed_gdf = speed_gdf.merge(gdf_orig_mapmatched, on='point_id', how='inner')
print(len(speed_gdf)) # lost some, aka not map-matched

#%% must ensure that origin destinations are still pairs
print(len(speed_gdf))

counts = speed_gdf['speed_id'].value_counts()
valid_speed_ids = counts[counts == 2].index

speed_gdf = speed_gdf[speed_gdf['speed_id'].isin(valid_speed_ids)].copy()

print(len(speed_gdf)) # again lost some, but now we only have valid map-matched points

#%% set geometry column and crs
speed_gdf = speed_gdf.set_geometry('final_match_geometry')
print(speed_gdf.geometry)
speed_gdf = speed_gdf.set_crs(4326, allow_override=True)  
print(speed_gdf.crs)
speed_gdf = speed_gdf.to_crs(2193)  
print(speed_gdf.crs)
#%%
print(speed_gdf.geometry)
speed_gdf = speed_gdf.to_crs(4326)  
print(speed_gdf.crs)
print(speed_gdf.geometry)

#%% export to match with edges
speed_gdf.to_parquet('R:\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_mapmatched_trajectoryattributeslinked/MapMatchFix_Ranui_attributes_all_mapmatched_final_Aug12_4326.parquet')
#%%
# Drop the current 'geometry' column (which is the active geometry)
speed_gdf = speed_gdf.drop(columns=['geometry'])
print(speed_gdf.geometry)
print(speed_gdf.crs)

# Now save to GeoPackage or GeoJSON
speed_gdf.to_file('R:\Paper2_LinkingTrajectories\Data\output\Ranui\Ranui_mapmatched_trajectoryattributeslinked/MapMatchFix_Ranui_attributes_all_mapmatched_final_Aug12_4326.gpkg', driver='GPKG')

#%%
import shapely.geometry

geom_cols = []
for col in speed_gdf.columns:
    # Check if any value in the column is a shapely geometry
    if speed_gdf[col].apply(lambda x: isinstance(x, shapely.geometry.base.BaseGeometry)).any():
        geom_cols.append(col)

print("Geometry columns:", geom_cols)



#%%
#%%
m = s_sp_gdf.head(1000).explore(tiles='CartoDB Positron', color='black') # shortest path does not always align perfectly with the road...
speed_gdf.head(1000).explore(m=m)

#%%
len(speed_gdf)


#%% (1) look at edges instead. only aim here: identify points that lie on sensitive road segments

# have some edges to work with!!! 

# must have a copy of edges somehgwere! - don't think I have egdes

# re-running code for edges

# let's assume the shortest path is edges and prep the code
# buffer the line - or the points?
speed_gdf.head() # no info on osm even though points are map matched...
#%%
gdf_orig_mapmatched.head()
# try assiging the points to the road first

# then buffer the remaining ones

#%% (2) only calculate the shortest path (for speed) between points that are on the 'sensitive roas'






#%% look at some edges to see what they look like on the map
edges_sample = gpd.read_file(r"R:\Paper2_LinkingTrajectories\Data\output\syntheticTrajectories\shortestPaths_edges.geojson")
edges_sample.head() # problem: list of osmids
#%%
edges_sample.explore(tiles='CartoDB Positron', column = 'osmid') 
# follows the road more nicely than the shortest path!
# are the edges in ranui? - no its just the edges for one shortest path!

