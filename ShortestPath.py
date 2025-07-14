#%%
# based on https://github.com/bryanvallejo16/shortest-path-osm/blob/main/shortest_path_osm_updated_example.ipynb

import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point
import osmnx  as ox
import networkx as nx
import matplotlib.pyplot as plt

import warnings
warnings.filterwarnings('ignore')




def shortest_path(od_df, network = 'drive', local_crs = 2193):
    '''
    origin and destination <geodataframe> crs 4326 (crs gets updated), --> one row for origin, one for destination, one df per origin destination pair
    network <str> drive, bike, walk
    return shortest path <GeoDataFrame>
    '''
    
    convex = od_df.unary_union.convex_hull
    graph_extent = convex.buffer(0.02)
    
    # fetching graph
    graph = ox.graph_from_polygon(graph_extent, network_type= network)
    # Reproject the graph
    # graph_proj = ox.project_graph(graph) # estimates projected crs, why not set it to 2193 instead
    graph_proj = ox.project_graph(graph, to_crs=local_crs)
    
    # Get the GeoDataFrame
    edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
    # Get CRS info UTM
    #local_crs = edges.crs
    
    # sepearte origin destination pair into their own df
    origin = od_df[od_df['OriginDestination'] == 'origin']
    destination = od_df[od_df['OriginDestination'] == 'destination']
    
    
    # Reproject all data
    origin_proj = origin.to_crs(crs=local_crs)
    destination_proj = destination.to_crs(crs=local_crs)
    
    
    # nodes from the graph
    nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    # get nearest nodes
    closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
    closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]
    # find shortest routes between nodes
    # # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    # Create a LineString out of the route
    path = LineString(list(route_nodes.geometry.values))
    
    # result into  GeoDataFrame
    shortest_route = gpd.GeoDataFrame({'geometry': [path]}, geometry='geometry', crs=route_nodes.crs)  # or 'EPSG:2193' if in meters, # FINAL SHORTEST PATH
    
    # add attributes of points to connect
    shortest_route['uid'] = origin['uid'].unique()[0]
    shortest_route['tid'] = origin['tid'].unique()[0]
    shortest_route['origin_point_id_t'] = origin['point_id_t'].unique()[0]
    shortest_route['destination_point_id_t'] = destination['point_id_t'].unique()[0]
    shortest_route['shortest_path_id_od'] = shortest_route['origin_point_id_t'].astype('str') + '_' + shortest_route['destination_point_id_t'].astype('str') + '_' + shortest_route['uid']
    shortest_route['origin_point_id'] = origin['point_id'].unique()[0]
    shortest_route['destination_point_id'] = origin['point_id'].unique()[0]
    
    shortest_route['origin_match_geometry'] = origin['match_geometry'].unique()[0]
    shortest_route['destination_match_geometry'] = destination['match_geometry'].unique()[0]
    
    # add attributes of closest node
    shortest_route['osmid_closest_origin_node'] = closest_origin_node
    shortest_route['lon_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lon'].unique()[0]
    shortest_route['lat_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lat'].unique()[0]
    # want geometry in 4326
    nodes = nodes.to_crs(4326)
    shortest_route['geom4326_closest_origin_node'] = nodes.loc[[closest_origin_node]]['geometry'].unique()[0]
    
    shortest_route['osmid_closest_destination_node'] = closest_destination_node
    shortest_route['lon_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lon'].unique()[0]
    shortest_route['lat_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lat'].unique()[0]
    shortest_route['geom4326_closest_destination_node'] = nodes.loc[[closest_destination_node]]['geometry'].unique()[0]
    
    return(shortest_route) 

#%% add attributes to gdf of shortest path
t_routes = shortest_path(origindestination_l[1])
print(t_routes.head())
t_routes.explore(tiles='CartoDB positron')


#%%
#m = routes.explore(tiles='CartoDB positron')

#route_nodes.explore(m=m) # nodes along shortest path

#origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # origin
#destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # destination

#n_o = nodes.loc[[closest_origin_node]]
#n_d = nodes.loc[[closest_destination_node]]
#n_o.explore(m=m, color='red') # origin
#n_d.explore(m=m, color='red') # destination


#%% apply function to multiple df
routes_l = []
for i in origindestination_l:
    route = shortest_path(i)
    routes_l.append(route)

len(routes_l)

#%%
routes_l[0].explore(tiles='CartoDB positron')
#%%
routes_l[1].explore(tiles='CartoDB positron')

#%%
import pandas as pd
shortest_path_df = pd.concat(routes_l) # tid
shortest_path_df
