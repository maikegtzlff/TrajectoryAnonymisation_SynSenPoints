
#%%

#%%
################ ROAD NETWORK BASED METRICS ################
#%% load data
import geopandas as gpd
import pandas as pd

#mapmatched_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\mapomatched_traj_speed.parquet')
gdf = gpd.read_parquet(r'e:\paper2\Figures\dfs\cloaked_traj_speed.parquet')
#filled_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\filled_traj_speed.parquet')
#filled_traj_speed['speed_kmh'] = filled_traj_speed['speed'] * 3.6

# must be in 2193 for spatialjoin and calculations in m
gdf.to_crs(2193, inplace=True)
print(gdf.crs)

# noise filtering: remove points over 150km/h
#mapmatched_traj_speed = mapmatched_traj_speed[mapmatched_traj_speed['speed_kmh'] <= 150].copy()
gdf = gdf[gdf['speed_kmh'] <= 150].copy()
#filled_traj_speed = filled_traj_speed[filled_traj_speed['speed_kmh'] <= 150].copy()

# adding speed classifications
#filled_traj_speed['hour'] = pd.to_datetime(filled_traj_speed['unix_timestamp'], unit='s', utc=True).dt.tz_convert('Pacific/Auckland').dt.hour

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

#mapmatched_traj_speed['time_period'] = mapmatched_traj_speed['hour'].apply(classify_hour)
gdf['time_period'] = gdf['hour'].apply(classify_hour)
#filled_traj_speed['time_period'] = filled_traj_speed['hour'].apply(classify_hour)



#%% must align point to road segment - spatial join to edges. 
#import geopandas as gpd
# all edges or only edges on shortest path?
#edges = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges.parquet")

#print(edges.id.nunique())   # 121,922
#print(len(edges))           # 701,583

# must disolve edges by edge id
# keep track of starting u and ending v
#%% or work with edge_u_v as unique id
#edges['edge_u_v'] = (
#    edges['id'].astype(str) + '_' +
#    edges['u'].astype(str) + '_' +
#    edges['v'].astype(str)
#)
#print(edges.edge_u_v.nunique()) # 701583, same as len(edges)

#%% but speeds for synthteic trajectroies are based on dissolved edges
# this is the file of dissolved edges
# from https://github.com/maikegtzlff/syntsenpts/commit/29d7a6c85a4d80fcc6578781c33e5efaa0edb149
#edges_dissolved = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges_dissolved.parquet")

#%% edges does not cover all of Auckland, so look at OSM network for NZ instead
import geopandas as gpd
osm_roads = gpd.read_file( r"d:\paper2\Data\extraData\Geofabrik\new-zealand-latest-free.shp\gis_osm_roads_free_1.shp")
osm_roads.to_crs(2193, inplace=True) 

print(osm_roads.head())
print(osm_roads.crs)

#%% find trajectory points on these roads 
gdf = gdf.reset_index(drop=True)

# --- Step 1: preserve original index as a column ---
gdf["orig_index"] = gdf.index

# --- Step 2: restrict to routing roads ---
#routing_classes = ["motorway","trunk","primary","secondary", "tertiary","unclassified","residential","service"]
#osm_routing = osm_roads[osm_roads["fclass"].isin(routing_classes)].copy()
osm_roads = osm_roads.rename(columns={"osm_id":"osmid"})

# --- Step 3: nearest neighbor join ---
nearest_r = gpd.sjoin_nearest(
    gdf,
    osm_roads,
    how="left",
    distance_col="dist_to_edge",
    max_distance=100
)

# pick closest point
# Step 1: remove NaNs in distance
nearest_valid = nearest_r[nearest_r["dist_to_edge"].notna()]

# Step 2: pick the row with minimum distance per orig_index
nearest_min = nearest_valid.sort_values("dist_to_edge").drop_duplicates(subset="orig_index", keep="first")

# debugging
# assert nearest_min["orig_index"].is_unique, "orig_index still has duplicates!"

final_gdf = gdf.copy()
final_gdf["osmid"] = None
final_gdf["dist_to_edge"] = None

# Step 4: assign safely using .map()
final_gdf["osmid"] = final_gdf["orig_index"].map(nearest_min.set_index("orig_index")["osmid"])
final_gdf["dist_to_edge"] = final_gdf["orig_index"].map(nearest_min.set_index("orig_index")["dist_to_edge"])

print(len(final_gdf), len(gdf))  # should match exactly

#%%
print(final_gdf["dist_to_edge"].median()) # 0.02
print(final_gdf["dist_to_edge"].max()) # 99m becuase search radius is set to 100m

#%%
#%% flag points with over 30m distance to road
final_gdf["osmid_confident"] = final_gdf["dist_to_edge"] <= 30
final_gdf["osmid_confident"].value_counts(normalize=True).mul(100).round(2)
# 98.77% are under 30m, 1.23% over (including the ones that have not been assigned any road)
#%%
col = "dist_to_edge"
nan_pct = final_gdf[col].isna().mean() * 100
notna_pct = final_gdf[col].notna().mean() * 100

print(f"{col}: {notna_pct:.2f}% not NaN, {nan_pct:.2f}% NaN")

#%% explore unmatched points in qgis
final_gdf[final_gdf["dist_to_edge"].isna()].to_parquet(r'E:\paper2\Data\debugging/CloakedPointsNOtOnRoadAfterJoin_FullNetwork.parquet')

#%% only keep points that have been assigned, i.e. nearest_min
nearest_min.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/claokedTraj_roadSegments.parquet')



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

#%% count trajectory points per road segment
n_edge_cloaked_osm = (
    cloaked_osm["osmid"]
    .value_counts()
    .rename("n_cloaked")
    .reset_index()
    .rename(columns={"osmid": "osm_id"})
)

n_edge_cloaked_osm.head()
#%% add counts to road geometry
n_edge_cloaked_osm_geom = osm_roads_akl.merge(n_edge_cloaked_osm, on='osm_id', how='left')# left because we want all roads
n_edge_cloaked_osm_geom.head()
#%% out of all the road segments in auckland, how many have a trajectory point on it?

#%% (vi) CHANGES IN SPEED ON ROAD NETWORK



