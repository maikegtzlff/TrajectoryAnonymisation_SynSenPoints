#%%
#def shortest_path(od_df, network = 'drive'):
    '''
    origin and destination <geodataframe> crs 4326 (crs gets updated), network <str> drive, bike, walk
    return shortest path <GeoDataFrame>
    '''

#%%
convex = origindestination_l[1].unary_union.convex_hull

graph_extent = convex.buffer(0.02)
   
# fetching graph
graph = ox.graph_from_polygon(graph_extent, network_type= 'drive')
print(graph.graph['crs'])    
# Reproject the graph
graph_proj = ox.project_graph(graph) # estimates projected crs, why not set it to 2193 instead
print(graph_proj.graph['crs'])
    
# Get the GeoDataFrame
edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
# Get CRS info UTM
CRS = edges.crs

# sepearte origin destination pair into their own df
origin = origindestination_l[1][origindestination_l[1]['OriginDestination'] == 'origin']
destination = origindestination_l[1][origindestination_l[1]['OriginDestination'] == 'destination']

print(origin.crs) 
print(destination.crs)

# Reproject all data
origin_proj = origin.to_crs(crs=CRS)
destination_proj = destination.to_crs(crs=CRS)

print(origin_proj.crs) # 32760
print(destination_proj.crs)


# Get nodes from the graph
nodes = ox.graph_to_gdfs(graph_proj, edges=False)


# get nearest nodes
closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]

# find shortest routes between nodes
# list of nodes along the shortest path
route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
# Extract the nodes of the route
route_nodes = nodes.loc[route] # gdf of nodes along the shortest path


# Create a LineString out of the route
path = LineString(list(route_nodes.geometry.values))

# result into  GeoDataFrame
routes = gpd.GeoDataFrame({'geometry': [path]}, geometry='geometry', crs=route_nodes.crs)  # or 'EPSG:2193' if in meters
routes # FINAL SHORTEST PATH

#%% add attributes to gdf of shortest path
# add attributes of points to connect

routes['uid'] = origin['uid'].unique()[0]
routes['origin_point_id_t'] = origin['point_id_t'].unique()[0]
routes['destination_point_id_t'] = destination['point_id_t'].unique()[0]
routes['origin_point_id'] = origin['point_id'].unique()[0]
routes['destination_point_id'] = origin['point_id'].unique()[0]

routes['uid'] = origin['uid'].unique()[0]


#routes['origin_raw_xy_tuple'] = origin['filter_xy_tuple'].unique()[0]
#routes['destination_raw_xy_tuple'] = destination['filter_xy_tuple'].unique()[0]

routes['origin_match_geometry'] = origin['match_geometry'].unique()[0]
routes['destination_match_geometry'] = destination['match_geometry'].unique()[0]



# add attributes of closest node
routes['osmid_closest_origin_node'] = closest_origin_node
routes['lon_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lon'].unique()[0]
routes['lat_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lat'].unique()[0]
# want geometry in 4326
nodes = nodes.to_crs(4326)
routes['geom4326_closest_origin_node'] = nodes.loc[[closest_origin_node]]['geometry'].unique()[0]

routes['osmid_closest_destination_node'] = closest_destination_node
routes['lon_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lon'].unique()[0]
routes['lat_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lat'].unique()[0]
routes['geom4326_closest_destination_node'] = nodes.loc[[closest_destination_node]]['geometry'].unique()[0]



routes.head() # only a geometry column - can/ should I add origin destination points and nodes?


# then get node details from nodes
# nodes.loc[[closest_origin_node]] # or join based on osmid? osmid is not a column name though





#%%
m = routes.explore(tiles='CartoDB positron')


route_nodes.explore(m=m) # nodes along shortest path

origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # origin
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # destination

n_o.explore(m=m, color='red') # origin
n_d.explore(m=m, color='red') # destination



#%%
# Add a column name
routes.columns = ['geometry']        
routes # don't see a difference

#%% 
print(routes.geometry) # already has a geometry set
print(routes.crs) # EPSG:32760, already has a crs


#%%
# Set geometry
routes = routes.set_geometry('geometry')
    
# Set coordinate reference system
routes.crs = nodes.crs
    
print(routes.geometry) # 
print(routes.crs) # same as before


