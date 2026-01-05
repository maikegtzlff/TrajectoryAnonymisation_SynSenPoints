
#%%

#%%
################ ROAD NETWORK BASED METRICS ################
#%% load data
import geopandas as gpd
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



#%% must align point to road segment - spatial join to edges. 
#%%  speeds for synthteic trajectroies are based on dissolved edges
# edges does not cover all of Auckland, so look at OSM network for NZ instead
import geopandas as gpd
osm_roads = gpd.read_file( r"d:\paper2\Data\extraData\Geofabrik\new-zealand-latest-free.shp\gis_osm_roads_free_1.shp")
osm_roads.to_crs(2193, inplace=True) 

print(osm_roads.head())
print(osm_roads.crs)

#%% find trajectory points on these roads 
# must reset index to keep track of index
gdf = gdf.reset_index(drop=True)
gdf["orig_index"] = gdf.index

osm_roads = osm_roads.rename(columns={"osm_id":"osmid"})

# find nearest edge for each point
nearest_r = gpd.sjoin_nearest(
    gdf,
    osm_roads,
    how="left",
    distance_col="dist_to_edge",
    max_distance=100
)

# pick closest point
# (a): remove points  not assigned to any edge
nearest_valid = nearest_r[nearest_r["dist_to_edge"].notna()]

# (b) pick the row with minimum distance per orig_index
nearest_min = nearest_valid.sort_values("dist_to_edge").drop_duplicates(subset="orig_index", keep="first")

# debugging
# assert nearest_min["orig_index"].is_unique, "orig_index still has duplicates!"

# (c) one df for all points - assigned and unassigned
final_gdf = gdf.copy()
final_gdf["osmid"] = None
final_gdf["dist_to_edge"] = None

# Step 4: assign safely using .map()
final_gdf["osmid"] = final_gdf["orig_index"].map(nearest_min.set_index("orig_index")["osmid"])
final_gdf["dist_to_edge"] = final_gdf["orig_index"].map(nearest_min.set_index("orig_index")["dist_to_edge"])

print(len(final_gdf), len(gdf))  # should match exactly

#%%
print(final_gdf["dist_to_edge"].median()) 
print(final_gdf["dist_to_edge"].max()) # 99m because search radius is set to 100m

# cloaking: median 0.02m
#%%
#%% flag points with over 30m distance to road
final_gdf["osmid_confident"] = final_gdf["dist_to_edge"] <= 30
final_gdf["osmid_confident"].value_counts(normalize=True).mul(100).round(2)

# cloaking
# 98.77% are under 30m, 1.23% over (including the ones that have not been assigned any road)

#%%
col = "dist_to_edge"
nan_pct = final_gdf[col].isna().mean() * 100
notna_pct = final_gdf[col].notna().mean() * 100

print(f"{col}: {notna_pct:.2f}% not NaN, {nan_pct:.2f}% NaN")

#%% explore unmatched points in qgis
#final_gdf[final_gdf["dist_to_edge"].isna()].to_parquet(r'E:\paper2\Data\debugging/CloakedPointsNOtOnRoadAfterJoin_FullNetwork.parquet')
# unmatched because of ferry roads
# could've clipped points to landmass first

#%% only keep points that have been assigned, i.e. nearest_min
nearest_min.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/mapmatchedTraj_roadSegments.parquet')
#nearest_min.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/claokedTraj_roadSegments.parquet')



#%%(v)    Changes in ROAD NETWORK COVERAGE - by road segment
# take geofabrik shapefile and clip it to Auckland
#akl_boundary = gpd.read_file(r'e:\paper2\Data\Geometries\AucklandCouncilBoundary\AucklandCouncil.shp')
#akl_boundary.to_crs(2193, inplace=True) 

#osm_roads_akl = gpd.clip(osm_roads, akl_boundary)
#print(len(osm_roads))
#print(len(osm_roads_akl))

# did this in Qgis, much faster
import geopandas as gpd
osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')

#%% load data
cloaked_osm = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/claokedTraj_roadSegments.parquet')
mapmatched_osm = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/mapmatchedTraj_roadSegments.parquet')
filled_osm

#%% count trajectory points per road segment
n_edge_mapmatched_osm = (
    cloaked_osm["osmid"]
    .value_counts()
    .rename("n_mapmatched")
    .reset_index()
    .rename(columns={"osmid": "osm_id"})
)

n_edge_cloaked_osm = (
    cloaked_osm["osmid"]
    .value_counts()
    .rename("n_cloaked")
    .reset_index()
    .rename(columns={"osmid": "osm_id"})
)

n_edge_filled_osm = (
    filled_osm["osmid"]
    .value_counts()
    .rename("n_filled")
    .reset_index()
    .rename(columns={"osmid": "osm_id"})
)


#%% add counts to road geometry
n_edge_cloaked_osm_geom = osm_roads_akl.merge(n_edge_cloaked_osm, on='osm_id', how='left')# left because we want all roads
n_edge_cloaked_osm_geom.head()


#%% map 1: counts per road segment for each trajectory release version

#%% map 2: % change in counts per road segment for each trajectory release version 



#%% out of all the road segments in auckland, how many have a trajectory point on it?

#%% (vi) CHANGES IN SPEED ON ROAD NETWORK



