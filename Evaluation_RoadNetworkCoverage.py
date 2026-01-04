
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
edges_dissolved = gpd.read_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_anotated_mapmatched\OriginDestination_CloakingAreas\NetworkShortestPath/edges_dissolved.parquet")

#%% find trajectory points on these roads to calculate speed
# which columns of edges dissolved are of intered?
edges_dissolved.columns # reduced already
#%% trajectory points and edges must have the same crs
print(edges_dissolved.crs)
print(gdf.crs)
#%%
edges_dissolved.to_crs(2193, inplace=True) 
gdf.to_crs(2193, inplace=True)
print(edges_dissolved.crs)
print(gdf.crs)

#%% find nearest edge instead
%%time
neareste = gpd.sjoin_nearest(gdf, edges_dissolved, how='left',  distance_col='dist_to_edge') # keep all columns from edges_dissolved and keep track of the (euclidean) distance between point and assigned edge
# could also limit the search radius
# neareste = gpd.sjoin_nearest(traj_mm, edges_dissolved, how='left',  distance_col='dist_to_edge', max_distance=10) # distances are in CRS units
neareste.head()

#%% look at max dist to edge
print(neareste.dist_to_edge.median()) # 0.16m - perfect
print(neareste.dist_to_edge.max()) # 23249m -- too far
# BUT all of these points are mapmatched...
# accept that some cannot be assigned to an edge? assign the remaining ones manually?

#%% check geometry of trajectory points
gdf.geometry # match_geometry column is the active geometry
#%%
print(len(neareste))
large_dist_to_edge = neareste[neareste.dist_to_edge>100] # 91157 out of 6803630 --> 1.34%
print(len(large_dist_to_edge))

# previous ANSWER: EDGES (AND NODES) D) NOT COVER ALL OF AUCKLAND, but points do (?)












#%%(v)    Changes in ROAD NETWORK COVERAGE - by road segment


#%% (vi) CHANGES IN SPEED ON ROAD NETWORK



