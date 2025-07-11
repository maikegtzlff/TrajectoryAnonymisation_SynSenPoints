#%%
#def shortest_path(od_df, network = 'drive'):
    '''
    origin and destination <geodataframe> crs 4326, network <str> drive, bike, walk
    return shortest path <GeoDataFrame>
    '''
#%%
origindestination_l[1]
#%%
origindestination_l[1].geometry # match_geometry

#%%
origindestination_l[1].explore(tiles='CartoDB positron')
#%%
convex = origindestination_l[1].unary_union.convex_hull
convex
#%%
type(convex)
#%%  
graph_extent = convex.buffer(0.02)
   
# fetching graph
graph = ox.graph_from_polygon(graph_extent, network_type= 'drive')
    
# Reproject the graph
graph_proj = ox.project_graph(graph)
    
# Get the GeoDataFrame
edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
# Get CRS info UTM
CRS = edges.crs

edges
#%%
edges.explore()
#%%
origindestination_l[1]  # origin and destination in the OriginDestination column  
#%%
# sepearte origin destination pair into their own df
origin = origindestination_l[1][origindestination_l[1]['OriginDestination'] == 'origin']
destination = origindestination_l[1][origindestination_l[1]['OriginDestination'] == 'destination']

origin # origin

#%%
destination # destination, different point geometry than origin


#%%
print(origin.crs) # 4326
print(destination.crs)
# Reproject all data
origin_proj = origin.to_crs(crs=CRS)
destination_proj = destination.to_crs(crs=CRS)

print(origin_proj.crs) # 32760
print(destination_proj.crs)
#%%    
# routes of shortest path
#routes = gpd.GeoDataFrame()
# update to include crs
routes = gpd.GeoDataFrame(columns=['geometry'], crs='EPSG:4326') # routses is in 4326, data is in 32760
routes = routes.set_geometry('geometry')

routes

#%%
# Get nodes from the graph
nodes = ox.graph_to_gdfs(graph_proj, edges=False)
nodes

#%%
print(nodes.crs) # 32760
print(origin_proj.crs) # 32760
print(destination_proj.crs)

m = nodes.explore(tiles='CartoDB positron')
origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6})
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6})


#%%
origin_proj.geometry # match_geometry
#%%
destination_proj.geometry # match_geometry in updated crs
#%%
print(origin_proj.geometry.x)
print(origin_proj.geometry.y) # here in updated crs or match geography, in for loop in 4326 for raw data

print('target')
print(destination_proj.geometry.x)
print(destination_proj.geometry.y)

#%% plot those and look at nodes
nodes.head()
#%%
n = nodes.loc[[258945763]] # debugging: closest_origin_node 258945763, closest_target_node 258945763

m = nodes.explore(tiles='CartoDB positron')
n.explore(m=m,  color='red') # NOT THE NEAREST NODE
origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6})
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6})

#%% manuallly get nearest node
closest_origin_node_m = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)
closest_origin_node_m # different id, 3113546193, but based on same graph. which means the problem is the origin_proj and itterrows/ which ever column it sees as geometry

#%%
n_m = nodes.loc[[closest_origin_node_m[0]]] # debugging: closest_origin_node 258945763, closest_target_node 258945763

m = nodes.explore(tiles='CartoDB positron')
n_m.explore(m=m,  color='red') # NOT THE NEAREST NODE
origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6})
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6})


#%%
closest_destination_node_m = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)
closest_destination_node_m # different id, 3113546193, but based on same graph. which means the problem is the origin_proj and itterrows/ which ever column it sees as geometry

#%%
nd_m = nodes.loc[[closest_destination_node_m[0]]] # debugging: closest_origin_node 258945763, closest_target_node 258945763

m = nodes.explore(tiles='CartoDB positron')
nd_m.explore(m=m,  color='red') # NOT THE NEAREST NODE
origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6})
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6})




#%% find shortest routes between nodes
#%% debugging
print(closest_origin_node_m in graph_proj)
print(closest_destination_node_m in graph_proj) # should not return false

print(graph_proj.graph['crs'])
print(origin_proj.crs)
print(destination_proj.crs)

#%%
closest_destination_node_m = closest_destination_node_m[0]
print(closest_destination_node_m in graph_proj.nodes)  # should now be True

print(closest_destination_node_m)           # Should be int like 75180682
print(type(closest_destination_node_m))     # <class 'int'>
print(closest_destination_node_m in graph_proj.nodes)  # True


#%%
closest_origin_node_m = closest_origin_node_m[0]
print(closest_origin_node_m in graph_proj.nodes)  # should now be True

print(closest_origin_node_m)           # Should be int like 75180682
print(type(closest_origin_node_m))     # <class 'int'>
print(closest_origin_node_m in graph_proj.nodes)  # True

#%%
route = nx.shortest_path(graph_proj, source=closest_origin_node_m, target=closest_destination_node_m, weight='length')
route

#%%
# Extract the nodes of the route
route_nodes = nodes.loc[route]
print(type(route_nodes))
route_nodes
#%%
m = route_nodes.explore(tiles='CartoDB positron') # nodes along shortest path

origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # origin
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # destination

closest_origin_node_m_raw = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)
closest_destination_node_m_raw= ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)

n_o = nodes.loc[[closest_origin_node_m_raw[0]]] 
n_o.explore(m=m, color='red') # origin

n_d = nodes.loc[[closest_destination_node_m_raw[0]]] 
n_d.explore(m=m, color='red') # destination


#%%
# Create a LineString out of the route
path = LineString(list(route_nodes.geometry.values))
path
#%%     
# Append the result into the GeoDataFrame
# routes = routes.append([[path]], ignore_index=True)
# updated to use concat instead of append
new_row = gpd.GeoDataFrame([[path]], columns=['geometry'], geometry='geometry', crs=routes.crs)
routes = pd.concat([routes, new_row], ignore_index=True)
routes # SHORTEST PATH

#%%
m = routes.explore(tiles='CartoDB positron')

route_nodes.explore(m=m) # nodes along shortest path

origin_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # origin
destination_proj.explore(m=m, color='black', marker_kwds={'radius': 6}) # destination

n_o.explore(m=m, color='red') # origin

n_d.explore(m=m, color='red') # destination


#%%
routes.head() # only a geometry column - can/ should I add origin destination points and nodes?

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


