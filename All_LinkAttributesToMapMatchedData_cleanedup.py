#%% import libraries and data
import os
import pickle
import geopandas as gpd
from shapely.geometry import Point
import pandas as pd

#%%
# Path to folder with pickle files
pickle_folder = '//tsclient/R/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie/output_Maike/linux/Ranui_mapmatching/pickle'

# List to hold GeoDataFrames
gdfs = []

# Loop through all files in the folder
for filename in os.listdir(pickle_folder):
    if filename.endswith('.pkl') or 'dict_mapmatched' in filename:
        filepath = os.path.join(pickle_folder, filename)
        try:
            with open(filepath, 'rb') as f:
                data = pickle.load(f)

            # Clean invalid geometries
            cleaned_geoms = [
                g if isinstance(g, Point) else None
                for g in data.get('match_geometry', [])
            ]

            # Build DataFrame
            df = {
                'point_id': data['point_id'],
                'tid': [data['tid']] * len(data['filter_xy_tuple']),
                'filter_xy_tuple': data['filter_xy_tuple'],
                'match_xy_tuple': data.get('match_xy_tuple', []) + [None] * (len(data['filter_xy_tuple']) - len(data.get('match_xy_tuple', []))),
                'is_matched': data.get('is_matched', [None] * len(data['filter_xy_tuple'])),
                'match_geometry': cleaned_geoms + [None] * (len(data['filter_xy_tuple']) - len(cleaned_geoms)),
                'match_roadname': data.get('match_roadname', [None] * len(data['filter_xy_tuple'])),
                'match_distance': data.get('match_distance', [None] * len(data['filter_xy_tuple']))
            }

            gdf = gpd.GeoDataFrame(df, geometry='match_geometry', crs="EPSG:4326")
            gdfs.append(gdf)

        except Exception as e:
            print(f"Failed to process {filename}: {e}")

# Combine all into a single GeoDataFrame
Ranui_mapmatched_gdf = pd.concat(gdfs, ignore_index=True)
Ranui_mapmatched_gdf.head()


#%% look at map matching success
df_counts = Ranui_mapmatched_gdf.groupby("is_matched").size().reset_index(name="n")
df_counts['percentage'] = round((df_counts['n'] / df_counts['n'].sum()) * 100, 2)
df_counts



#%% add attributes back to the mapmatched trajectory points based on filter_xy tuple which are the original coordinates
# (1) split the filter_xy_tuple into latitude and longitude to get the raw latitude and longitude values 
Ranui_mapmatched_gdf['LONGITUDE_raw'], Ranui_mapmatched_gdf['LATITUDE_raw'] = zip(*Ranui_mapmatched_gdf['filter_xy_tuple'])
# look at points which have not been matched
Ranui_mapmatched_gdf[Ranui_mapmatched_gdf['is_matched'] == False]

#%% (2) load raw trajectroeis with all attributes
df_orig = gpd.read_file("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/t_Ranui_cloaked.geojson")
# add a filter_xy_tuple to matched_data based on the LONGITUDE AND LATITUDE COLUMN (allow for joining dataframes later)
df_orig["filter_xy_tuple"] = list(zip(df_orig["lng_4326"],df_orig["lat_4326"])) # technically not needed as point_id attributed is mainted while map matching but good for double checking

# (2a) prep data for merging
print(len(df_orig)) # 162680
print(df_orig.point_id.nunique()) # 162575
# --> point id is not unique

#%% (2a1) check for duplicates based on the merge keys
duplicates_in_orig = df_orig[df_orig.duplicated(subset=['point_id', 'filter_xy_tuple', 'tid'], keep=False)]
duplicates_in_orig # 6 rows, duplicates of two --> 3 duplicate entries based on point id, fiöter xy and tid

duplicate_key_counts = duplicates_in_orig.groupby(['point_id', 'filter_xy_tuple', 'tid']).size()
print(duplicate_key_counts[duplicate_key_counts > 1])

df_orig_deduped = df_orig.drop_duplicates(subset=['point_id', 'filter_xy_tuple', 'tid'], keep='first')
print('len before:', len(df_orig))              
print('len after', len(df_orig_deduped))     

#%% (2a2) look at Ranui_mapmatched_gdf for duplicates
duplicates_combined = Ranui_mapmatched_gdf.duplicated(subset=['point_id', 'filter_xy_tuple', 'tid'], keep=False)
print(Ranui_mapmatched_gdf[duplicates_combined].shape)

Ranui_mapmatched_gdf_deduped = Ranui_mapmatched_gdf.drop_duplicates(subset=['point_id', 'filter_xy_tuple', 'tid'], keep='first')

print('len before:', len(Ranui_mapmatched_gdf))              
print('len after', len(Ranui_mapmatched_gdf_deduped))   

#%% (2b) join mapmatched_data_gdf and matched_data on filter_xy_tuple
print(len(df_orig_deduped))
print(len(Ranui_mapmatched_gdf_deduped))

gdf_orig_mapmatched = df_orig_deduped.merge(Ranui_mapmatched_gdf_deduped, on=['point_id', 'filter_xy_tuple', 'tid'], how='left')

print(len(gdf_orig_mapmatched)) 

#%% (2b1) update geometry to map-matched geomery
print('len original df', len(gdf_orig_mapmatched))
print('len mapmatched df', len(Ranui_mapmatched_gdf_deduped))
print('lost some tids because they could not be mapmatched')

print('len original df with mapmatching attributes', len(gdf_orig_mapmatched))  
print('number of points not map matched:', gdf_orig_mapmatched['match_geometry'].isna().sum())  

# setting geometry to map_matched geometry
gdf_orig_mapmatched = gpd.GeoDataFrame(gdf_orig_mapmatched, geometry='match_geometry', crs=4326)

# look at points without a geometry
missing_geometry = gdf_orig_mapmatched['match_geometry'].isna().sum()
print(f"Rows without geometry: {missing_geometry}") # 27,048 - both full tid's that have not been map matched and indiviual points that were not matched
# same as number of points that were not map matched - good
round((missing_geometry / (len(gdf_orig_mapmatched))) * 100,2) # 16.63% do not have a geometry

pd.set_option('display.max_columns', None)
gdf_orig_mapmatched.head()
# cloaking, gap_label, is_matched



#%% (2c) look at is_matched NaN
print(len(df_orig_deduped))
print(len(gdf_orig_mapmatched))

print(gdf_orig_mapmatched['is_matched'].unique()) # why Nan

gdf_orig_mapmatched['is_matched'].value_counts(dropna=False) # 28 missing value --> are these the consecutive duplicates?
# True 135,629
# missing 18,573
# False 8,475

#%% (2c1) fill mapmatching data for points that are consecutive duplicates and have hence been dropped while map matching
gdf_orig_mapmatched = gdf_orig_mapmatched.sort_values(by='unix_timestamp').reset_index(drop=True)

columns_to_fill = [
    'match_xy_tuple',
    'match_geometry',
    'match_roadname',
    'match_distance',
    'LONGITUDE_raw',
    'LATITUDE_raw'
]

# Iterate through the DataFrame
for idx in range(1, len(gdf_orig_mapmatched)):
    if pd.isna(gdf_orig_mapmatched.loc[idx, 'is_matched']):  # current row is missing match info
        # First fill from previous row
        for col in columns_to_fill:
            gdf_orig_mapmatched.at[idx, col] = gdf_orig_mapmatched.loc[idx - 1, col]
        
        # Check match status of previous row
        prev_status = gdf_orig_mapmatched.loc[idx - 1, 'is_matched']

        # replace NaN        
        if prev_status is True or prev_status == 'True':
            gdf_orig_mapmatched.at[idx, 'is_matched'] = 'TRUE consecutive duplicate'
        elif prev_status is False or prev_status == 'False':
            gdf_orig_mapmatched.at[idx, 'is_matched'] = 'FALSE consecutive duplicate'

gdf_orig_mapmatched['is_matched'].value_counts(dropna=False) # 28 missing value --> are these the consecutive duplicates?
# True 135,629
# consecutive duplicates 18,573 - all 'missing values' are now consecutive duplicates, i.e., if data has is_matched = True or = consectuivbe duplicate it should have a geometry
# False 8,475 - only 8475 should have no match geometry

# now we have
# True consecutive duplicates, i.e., points where map matching was succesful
# False consecutive duplicates, i.e, map matching was not succesful
# missing values - points not matched, can't explain why at the moment

#%% create a final is_matched column
gdf_orig_mapmatched['final_is_matched'] = gdf_orig_mapmatched['is_matched'].isin([True, 'TRUE consecutive duplicate'])
print(gdf_orig_mapmatched['final_is_matched'].value_counts())


#%% (2d) fix geometries
# BUT, 11779 have no geometry, not 8475 
# look at points without a geometry
missing_geometry = gdf_orig_mapmatched['match_geometry'].isna().sum()
print(f"Rows without geometry: {missing_geometry}") # 11779
round((missing_geometry / (len(gdf_orig_mapmatched))) * 100,2) # 7.23%

# why is that not the same as final_is_matched False
# 11,779 vs 
# False 16,582

# --> some False columns must actually have a match_geometry. look at those
m_false = gdf_orig_mapmatched[gdf_orig_mapmatched['final_is_matched'] == False]
m_false_has_geom = m_false[m_false['match_geometry'].notna()] # is_matched is Nan but has a geomery!!
print(m_false_has_geom.is_matched.unique()) # all NaN

# if there is a match_geometry, is_matched should not be NAN
# update final_is_macthed, investiage why later
mask = gdf_orig_mapmatched['match_geometry'].notna() & gdf_orig_mapmatched['is_matched'].isna()
gdf_orig_mapmatched.loc[mask, 'final_is_matched'] = True

print(gdf_orig_mapmatched['final_is_matched'].value_counts(dropna=False))

missing_geometry = gdf_orig_mapmatched['match_geometry'].isna().sum()
print('')
print(f"Rows without geometry: {missing_geometry}") # 11779

# number of False is the same, good


#count again once sensitive points are removed, ultimately also remove points without a valid mapmatched geometry


#%% (2e) look at sensitive points (i.e., remove)
gdf_orig_mapmatched.cloaking.unique() # array([None, 'sensitive'], dtype=object)



#%% (3) look for points to connect - must be mapmatched
print(gdf_orig_mapmatched.gap_label.unique()) # array([None, 'last', 'first'], dtype=object)
fl = gdf_orig_mapmatched[gdf_orig_mapmatched["gap_label"].notna()]
fl['final_is_matched'].unique() # only True and False - should be True only
# --> first and last must have a map-matched geometry

#%% (3a) gap_label_working should be nan if point does not have a gap_label
import numpy as np

def compute_gap_label_working(row):
    if pd.isna(row['gap_label']):
        return np.nan
    elif row['final_is_matched'] == False:
        return False
    else:
        return True

gdf_orig_mapmatched['gap_label_working'] = gdf_orig_mapmatched.apply(compute_gap_label_working, axis=1)
gdf_orig_mapmatched['gap_label_working'].value_counts(dropna=False)

# True 3,182
# FALSE 405 - must find alternative valid point for these
# NaN 159,090 - does not apply to these points

#%%
#gdf_orig_mapmatched_backup = gdf_orig_mapmatched.copy()
#print(gdf_orig_mapmatched_backup.crs) # has crs


#%% (3b) point ids for gap labels are tid specifc, so run code for each tid
# find the nearest valid point - must look at the full df for this user to find the nearest valid point, valid point will not be included in gaplabel_false df
# / not the full data set, those with valid geometries only to make things easier
# but filtering out invalid geometries would mean filtering out the problematic gap labels...
# can also not only look at gap_labels because we do need data with valid geometries (and no gap labels) to replace the invalid gap labels


    # if the gap_label_working column is wrong, look at the next/previous row where final_is_matched is True OR match_geometry is not nan
    # the way gap labels work: 
    # 'last' for the last point before a cloaking geometry - i.e., earlier in time
    # 'first' for the first points after a cloaking geometry - later time stamp
    # --> logic to find nearest valid point
    # look at the PREVIOUS point if the gap_label is last
    # look at the NEXT point if the gap_label is first
    # previous/nect point must have valid match_geometry

    # ADD THAT NEW POINT CAN ALSO NOT BE cloaking == sensitive

# TURN THIS INTO A FUNCTION
# ADD THE NEXT TO STEPS OF 
# (1) SETTING THE CRS TO THE FINAL MATCHED GEOMETRY AND
# (2) UPDATING THE GAP_LABEL

# prep df before loop
gdf_orig_mapmatched['nearest_valid_point_id_t'] = None
gdf_orig_mapmatched['nearest_valid_point_id'] = None
gdf_orig_mapmatched['nearest_valid_geometry'] = None
gdf_orig_mapmatched['reason_no_nearest_valid_point_id_t'] = None  # New column

# loop over each trajectory
for tid, group in gdf_orig_mapmatched.groupby("tid"):
    group = group.sort_values("point_id_t").copy()
    point_ids = group['point_id_t'].tolist()

    # only consider rows with incorrect gap label
    gaplabel_false = group[group['gap_label_working'] == False]

    for idx, row in gaplabel_false.iterrows():
        label = row['gap_label']
        point_id = row['point_id_t']

        if label == 'first':
            # search for later points
            search_space = group[
                (group['point_id_t'] > point_id) &
                (group['cloaking'] != 'sensitive')  # exclude cloaking sensitive
            ]
            direction = "forward"
            is_edge_case = point_id == max(point_ids)
        elif label == 'last':
            # search for earlier points
            search_space = group[
                (group['point_id_t'] < point_id) &
                (group['cloaking'] != 'sensitive')  # exclude cloaking sensitive
            ].sort_values('point_id_t', ascending=False)
            direction = "backward"
            is_edge_case = point_id == min(point_ids)
        else:
            continue  

        # find the first matched point in the search space
        next_valid = search_space[search_space['final_is_matched'] == True].head(1)

        if not next_valid.empty:
            valid_row = next_valid.iloc[0]
            gdf_orig_mapmatched.at[idx, 'nearest_valid_point_id_t'] = valid_row['point_id_t']
            gdf_orig_mapmatched.at[idx, 'nearest_valid_point_id'] = valid_row['point_id']
            gdf_orig_mapmatched.at[idx, 'nearest_valid_geometry'] = valid_row['match_geometry']
            gdf_orig_mapmatched.at[idx, 'reason_no_nearest_valid_point_id_t'] = None  
        else:
            # set reason if no match is found
            if is_edge_case:
                gdf_orig_mapmatched.at[idx, 'reason_no_nearest_valid_point_id_t'] = 'edge-case'
            else:
                gdf_orig_mapmatched.at[idx, 'reason_no_nearest_valid_point_id_t'] = 'no valid geometry'

print(gdf_orig_mapmatched.crs) # has crs
gdf_orig_mapmatched


#%% (3c) simply update the geometry column to nearest_valid_geometry if needed
# no need for complex merges etc
gdf_orig_mapmatched['final_match_geometry'] = np.where(
    (gdf_orig_mapmatched['gap_label_working'] == False) & gdf_orig_mapmatched['nearest_valid_geometry'].notna(),
    gdf_orig_mapmatched['nearest_valid_geometry'],
    gdf_orig_mapmatched['match_geometry']
)

# set goemetry to new final column
gdf_orig_mapmatched['final_match_geometry'].crs = gdf_orig_mapmatched.crs
gdf_orig_mapmatched.set_geometry('final_match_geometry', inplace=True) # losing crs info here?
print(gdf_orig_mapmatched.crs) # has crs

# there will be some points with no geometry but that is ok (for now)


#%% update gap_label_working column 
gdf_orig_mapmatched['final_gap_label_working'] = np.where(
    (gdf_orig_mapmatched['gap_label_working'] == False) & (gdf_orig_mapmatched['final_match_geometry'].notna()),
    True,
    gdf_orig_mapmatched['gap_label_working']
)
gdf_orig_mapmatched['final_gap_label_working'].value_counts(dropna=False)


#%% export gdf so that i can shelve VM and save credits
#gdf_orig_mapmatched_p = gdf_orig_mapmatched.copy()
#gdf_orig_mapmatched_p["is_matched"] = gdf_orig_mapmatched_p["is_matched"].astype(str)
#gdf_orig_mapmatched_p["match_roadname"] = gdf_orig_mapmatched_p["match_roadname"].astype(str)

#from shapely.wkt import dumps
#gdf_orig_mapmatched_p["nearest_valid_geometry"] = gdf_orig_mapmatched_p["nearest_valid_geometry"].apply(lambda x: dumps(x) if x else None)
gdf_orig_mapmatched_p.to_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/output/Ranui/Ranui_mapmatched_trajectoryattributeslinked/Ranui_attributes_all_mapmatched_final_Aug12.parquet")

#%% and load again 
#import geopandas as gpd
#gdf_orig_mapmatched = gpd.read_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/output/Ranui/Ranui_mapmatched_trajectoryattributeslinked/Ranui_attributes_all_mapmatched_final_Aug12.parquet")






#%%###################### connect points ######################

#%% (1a) function to get odpairs
# ignoring invaild geometries etc in the df
# ensure all point ids are integer, not float

def get_valid_od(tgdf):
    '''
    returns input for shortest path function, i.e., df with valid od pairs to cover cloaking geometries

    '''

    # work with origin destination intead of first/last
    tgdf['origin_destination'] = np.where(
        tgdf['final_gap_label_working'] == True, # ensures that only gap labels with valid geometries are being taken into account
        np.where(
            tgdf['gap_label'] == 'last', 'origin',
            np.where(tgdf['gap_label'] == 'first', 'destination', np.nan)
        ),
        np.nan
    )

    # cleaning up point ids for origin destination id
    tgdf[["next_point", "prev_point"]] = tgdf[["next_point", "prev_point"]].astype("Int64")

    # get od id based on point_id_t, next_point and prev_point (both based on pointd_id_t, aka only unique per tid)
    # adding the tid to the odid should make it unique
    tgdf["odid"] = np.where(
        tgdf["origin_destination"] == "origin",
        tgdf["point_id_t"].astype(str) + "_" + tgdf["next_point"].astype(str) + "_" + tgdf["tid"].astype(str),
        np.where(
            tgdf["origin_destination"] == "destination",
            tgdf["prev_point"].astype(str) + "_" + tgdf["point_id_t"].astype(str) + "_" + tgdf["tid"].astype(str),
            np.nan
        )
    )

    # only return the origin destination pair 
    od_df = tgdf[tgdf["odid"].notna()].copy()
    
    # requirements for valid origin destination 
    # (1) both origin and destination must have valid geometries
    #od_df_geom = od_df[od_df['final_gap_label_working'] == True] # handled above
    # Number and percentage of invalid geometries
    #num_invalid_geom = len(od_df) - len(od_df_geom)
    #pct_invalid_geom = (num_invalid_geom / len(od_df)) * 100
    #print(f'Number of origin or destinations with invalid geometries: {num_invalid_geom} ({pct_invalid_geom:.2f}%)')


    # (2) origin and destination must be a pair, cannot have a origin without a destination and vice versa
    # (2a) counting odids, must appear twice to be a pair
    odid_counts = od_df['odid'].value_counts()
    valid_odids = odid_counts[odid_counts == 2].index
    # (2b) only keep rows with those odids
    valid_odids_df = od_df[od_df['odid'].isin(valid_odids)] 

    # Number and percentage of unmatched pairs
    num_unmatched_pairs = len(od_df) - len(valid_odids_df)
    pct_unmatched_pairs = (num_unmatched_pairs / len(od_df)) * 100
    print(f'Number of origin or destinations not as a pair: {num_unmatched_pairs} ({pct_unmatched_pairs:.2f}%)')

    
    # add info on valid odids to df
    tgdf['origin_destination_valid'] = tgdf['odid'].isin(valid_odids).where(tgdf['odid'].notna())


    return(tgdf, valid_odids_df)

   
#%% (1b) apply function
gdf_orig_mapmatched_od, od_df = get_valid_od(gdf_orig_mapmatched)
gdf_orig_mapmatched_od[gdf_orig_mapmatched_od['odid'].notna()]


#%% (2) run shortest path between first and last point
#%% (2a) Function that gives back the shortest path. It can have many origins and destinations
# include egde attributes in output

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
    origin = od_df[od_df['origin_destination'] == 'origin']
    destination = od_df[od_df['origin_destination'] == 'destination']
    # store odid info
    odid = od_df['odid'].unique()[0]
    uid_bckup = origin['uid'].unique()[0]
    tid_bckup = origin['tid'].unique()[0]
    #print(f'processing {odid}')
    
    
    # Reproject all data
    origin_proj = origin.to_crs(crs=local_crs)
    destination_proj = destination.to_crs(crs=local_crs)

    # after creating destination_proj
    if destination_proj.empty or destination_proj.geometry.is_empty.any() or destination_proj.geometry.isna().any():
        print("Warning: Destination GeoDataFrame has empty or missing geometries!")
        print(destination_proj)
        return None  # skip this OD pair
    if destination_proj.geometry.x.isna().any() or destination_proj.geometry.y.isna().any():
        print("Warning: Destination geometry contains NaNs in x or y coordinates!")
        return None

    

    
    
    # nodes from the graph
    nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    # get nearest nodes
    closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
    closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]
    # find shortest routes between nodes
    # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    if route[0] == route[-1]:
        print(f"Origin and destination are the same node for od pair {odid}! Skipping.")
        return None  # for now

    # extract the edges along the route for more attributes
    edge_data = []
    for u, v in zip(route[:-1], route[1:]):
        edge_dict = graph_proj.get_edge_data(u, v)
        edge = edge_dict[0] if isinstance(edge_dict, dict) else edge_dict

        if 'geometry' in edge:
            geom = edge['geometry']
        else:
            geom = LineString([(graph_proj.nodes[u]['x'], graph_proj.nodes[u]['y']),
                            (graph_proj.nodes[v]['x'], graph_proj.nodes[v]['y'])])

        edge_data.append({
            'uid' : uid_bckup,
            'tid' : tid_bckup,
            'shortest_path_id_od': odid,
            'u_start_node': u,
            'v_end_node': v,
            'osmid': edge.get('osmid'),
            'name': edge.get('name'),
            'length': edge.get('length'),
            'maxspeed': edge.get('maxspeed'),
            'geometry': geom
        })
    edge_gdf = gpd.GeoDataFrame(edge_data, geometry='geometry', crs=graph_proj.graph['crs'])

    # Create a LineString out of the route
    path = LineString(list(route_nodes.geometry.values))
    
    # result into  GeoDataFrame
    shortest_route = gpd.GeoDataFrame({'geometry': [path]}, geometry='geometry', crs=route_nodes.crs)  # or 'EPSG:2193' if in meters, # FINAL SHORTEST PATH
    
    # add attributes of points to connect
    shortest_route['uid'] = origin['uid'].unique()[0]
    shortest_route['tid'] = origin['tid'].unique()[0]

    shortest_route['shortest_path_id_od'] = odid
    shortest_route['origin_timestamp'] = origin['unix_timestamp'].unique()[0]
    shortest_route['destination_timestamp'] = destination['unix_timestamp'].unique()[0]

    
    shortest_route['origin_match_geometry'] = origin['final_match_geometry'].unique()[0]
    shortest_route['destination_match_geometry'] = destination['final_match_geometry'].unique()[0]

    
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
    
    return(shortest_route, edge_gdf) 


#%% (2b) apply function to find shortest path between origin and destination of sensitive points
%%time


routes_l = []
edges_l = []

failed_odids = []

l = od_df['odid'].nunique()
n = 0

for odid, group in od_df.groupby('odid'):
    n = n + 1
    result = shortest_path(group)
    if result is not None:
        route, edge = result
        
        routes_l.append(route)
        edges_l.append(edge)
    
    else:
        failed_odids.append(odid)
    
    print(f"Processed {n} ODIDs out of {l}") # otherwise the skipping statements are confusing as they might indidcate that all od pairs are being skipped
        

routes_gdf = gpd.GeoDataFrame(pd.concat(routes_l, ignore_index=True), crs=routes_l[0].crs)
edges_gdf = gpd.GeoDataFrame(pd.concat(edges_l, ignore_index=True), crs=edges_l[0].crs)

#%% (2b1) look at routes
routes_gdf.head()
#%% (2b2) look at edges
edges_gdf.head()

#%% (2b3) export data
routes_gdf.to_file(
    "D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath\Ranui_cloakedareas_shortestpath_routes/Ranui_cloakedareas_shortestpath_routes_Aug12.gpkg",
    layer="routes",
    driver="GPKG"
)

edges_gdf.to_file(
    "D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath/Ranui_cloakedareas_shortestpath_edges/Ranui_cloakedareas_shortestpath_edges_Aug12.gpkg",
    layer="edges",
    driver="GPKG"
)

#%%
# edges_gdf.explore(tiles='CartoDB Positron')

#%%
total_odids = od_df['odid'].nunique()
failed_count = len(failed_odids)
failed_percentage = (failed_count / total_odids) * 100

print("Total unique odids:", total_odids) #1406
print("Number of failed odids:", failed_count) # 252
print(f"Percentage of failed odids (same osm node for both origin and destination): {failed_percentage:.2f}%") # 17.92%


#%%
len(routes_gdf) # do I want to keep record of the ones that did not produce a shortest path?

#%% store detailed infor on odids witouth shortest path
failed_odids_df = pd.DataFrame(failed_odids, columns=['odid'])  
failed_odids_df['shortest_path_id_od'] = np.nan
failed_odids_df['sp_fail_comment'] = 'od have same osm node'
failed_odids_df.head() # leave this here for now

###########################
# STOPPED REVIEWING CODE HERE
###########################


#%% add points to the shortest path - or the edges? 
# add some info to the shortest path line
# length of shortest path
print(routes_gdf_sample.crs) # must be in m
routes_gdf_sample['shortestpath_m'] = routes_gdf_sample.length

#%%timestamps of origin destination --> calculate time difference
routes_gdf_sample[['origin_point_id_t', 'destination_point_id_t']] = routes_gdf_sample['shortest_path_id_od'].str.split('_', expand=True)[[0, 1]]
routes_gdf_sample.head()
# number of point ids cloaked is not of interest becuase the number could be high due to the points being clustered
# i.e., difference in points on road vs points in a cluster 


#%% want info on origin destination time stamps and point id t on the edge df
# seconds 'spent' on shortest route.
routes_gdf_sample['time_sec_on_shortest_path'] = routes_gdf_sample['destination_timestamp'] - routes_gdf_sample['origin_timestamp']
routes_gdf_sample.head()



#%% look at edges for one shortest_path
shortest_path_sample = edges_gdf_sample[edges_gdf_sample['shortest_path_id_od'] == edges_gdf_sample.shortest_path_id_od.unique()[0]].copy()
shortest_path_sample.explore(tiles = 'CartoDB positron', column = 'osmid', categorical=True, legend=True, 
                             tooltip=['osmid', 'length', 'maxspeed']) #, 'shortest_path_id_od'])

# not all road segments have information on speed

#%% did i not save the edges and shortest path??

########################################################################################


#%% functions are in p2_syn_functions.py
# no useful function for after shortest path has been found
# functions are in LinkAttributesToMapMatchedData.py


########################################################################################


#%% add speed to raw trajectories
# load 'raw' trajectories (not map matched) and clip to Ranui
import geopandas as gpd
print(gpd.__version__)
t_Ranui = gpd.read_file('D:\paper2\Data\Output\Ranui_cloaked_2sig100150/t_Ranui_cloaked.geojson')

# 5 users

# calculate speed for non stop segments only
t_Ranui_nostops = t_Ranui[t_Ranui['stop_id_bckp'].isna()]
t_Ranui_nostops


#%% calculate speed in movingpandas
import movingpandas as mpd
traj_collection_ns = mpd.TrajectoryCollection(t_Ranui_nostops, traj_id_col='tid', t='datetime_loc_tz')

#%% calculating speed etc for teh full trajCollection results in different speeds than when calculating speed for each trajectory
# the manual speed calculation aligns with the speed calculation in a for loop
# therefore calculate speed for each tid in a for loop and not for the full traj collections
#traj_collection_ns.add_distance(overwrite=True)
#traj_collection_ns.add_speed(overwrite=True)
#traj_collection_ns.add_acceleration(overwrite=True)
#traj_collection_ns.add_direction(overwrite=True)
#traj_collection_ns.add_timedelta(overwrite=True)

#%% use for loop to calculate speed
import numpy as np

for traj in traj_collection_ns.trajectories:
    #print(f"Trajectory ID: {traj.id}")
    traj.add_distance(overwrite=True, name='distance_m')
    traj.add_speed(overwrite=True, name='speed_kmh', units=('km', 'h'))

    traj.add_acceleration(overwrite=True, name='acceleration')
    traj.add_direction(overwrite=True, name='direction')
    traj.add_timedelta(overwrite=True, name='timedelta')
    
    # moving pandas calculates speed, direction etc in relation to the previous point
    # therefore, the first point of a trajectory should not have a speed value
    # moving pandas, however, copy and pastes the value from the second to the first point to the first point
    # can force the first speed to be nan:
    traj.df['speed_kmkh_nan'] = traj.df['speed_kmh']  # copy existing speed
    traj.df.loc[traj.df.index[0], 'speed_kmkh_nan'] = np.nan  # set first to NaN

traj_collection_ns

# export mpd traj to gdf
t_Ranui_speednostops = traj_collection_ns.to_point_gdf()
t_Ranui_speednostops = t_Ranui_speednostops.reset_index()

t_Ranui_speednostops.head(10)



#%% adding notes on first and last points to check on speed  visually
import numpy as np
import pandas as pd

# Example: your dataframe 'df' has a 'tid' column and is indexed by time or something else

def mark_first_last(group):
    result = pd.Series(index=group.index, dtype=object)
    result.iloc[0] = 'first'
    result.iloc[-1] = 'last'
    # Other rows remain NaN/None
    return result

t_Ranui_speednostops['traj_first_last'] = t_Ranui_speednostops.groupby('tid').apply(mark_first_last).droplevel(0)

print(t_Ranui_speednostops[['tid', 'traj_first_last']].head(10))
t_Ranui_speednostops.head(10)

#%% useful code for synthetic traj?
# calculate speed manually
t_Ranui_speednostops['time_diff_s'] = t_Ranui_speednostops['timedelta'].dt.total_seconds()
t_Ranui_speednostops['speed_kmh_manual'] = t_Ranui_speednostops['distance_m'] / t_Ranui_speednostops['time_diff_s'] * 3.6

t_Ranui_speednostops.head(10) 





#%% export data
t_Ranui_speednostops.to_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/output/Ranui/t_ranui_speed/t_Ranui_cloaked_speed.parquet")
#t_Ranui_speednostops = t_Ranui_speednostops.drop(columns=["timedelta"])
#t_Ranui_speednostops.to_file("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/t_Ranui_cloaked_speed.geojson", driver="GeoJSON")


#%% load data again
import geopandas as gpd

t_Ranui_speednostops = gpd.read_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/output/Ranui/t_ranui_speed/t_Ranui_cloaked_speed.parquet")
print(t_Ranui_speednostops.crs) 
t_Ranui_speednostops.head()



#%% add a note on the previous point id, the one that the speed is calculated for
t_Ranui_speednostops["prev_point_id"] = (
    t_Ranui_speednostops
    .groupby("tid")["point_id"]
    .shift(1)
    .fillna("first point")
)

t_Ranui_speednostops

#%% add a speed_id
t_Ranui_speednostops['speed_id'] = (
    t_Ranui_speednostops['prev_point_id'].astype(str) + "_" + t_Ranui_speednostops['point_id'].astype(str)
)
t_Ranui_speednostops

#%% look at speeds of interests for synthetic trajectories
#%% only look at map matched trajectory points
# load map-matched points
gdf_orig_mapmatched = gpd.read_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/debugging/Ranui_attributes_all_mapmatched_final.parquet")

#%% only look at points with valid geometry and 
# only keep the point_id and match_geometry column 
print(len(gdf_orig_mapmatched)) # 162677
gdf_orig_mapmatched = gdf_orig_mapmatched[['point_id', 'final_match_geometry']].dropna(subset=['final_match_geometry'])
print(len(gdf_orig_mapmatched)) # 151104
# 11,573 (7.1%) were were not map matched
gdf_orig_mapmatched


#%% merge the speed info to the map matched gdf
print(len(gdf_orig_mapmatched)) # 15,1104
print(len(t_Ranui_speednostops)) # 58,990
t_Ranui_speednostops_matched = gdf_orig_mapmatched.merge(t_Ranui_speednostops, on='point_id', how='inner')
print(len(t_Ranui_speednostops_matched)) # 54,412
print('points not map matched: ', len(t_Ranui_speednostops)-len(t_Ranui_speednostops_matched)) # 4,578


#%% trajectoires with valid speeds
print(len(t_Ranui_speednostops_matched)) # 54,412
t_Ranui_speednostops_matched_o5 = t_Ranui_speednostops_matched[t_Ranui_speednostops_matched['speed_kmh'] >5].copy() # 5 for walking
print(len(t_Ranui_speednostops_matched_o5)) # 33,227 

t_Ranui_speednostops_matched_o5  

#%% are all prev points in this df? i.e. where the speed is caluclated to 
#prev_point_id_l = t_Ranui_speednostops_matched_o5['prev_point_id'].unique()
#t_Ranui_speednostops_matched_o5['point_id'].isin(prev_point_id_l).sum() == len(prev_point_id_l) 

# false, not all in column - i.e., speed to prevoiurs point of previous point is under 5,
# but we want the geometry of that point, not the speed
#%%
#point_id_vspeed = set(t_Ranui_speednostops_matched_o5['point_id'].unique())
#missing = [v for v in prev_point_id_l if v not in point_id_vspeed]
#print(len(missing)) # 11365

#%%
#missing_df = t_Ranui_speednostops_matched[t_Ranui_speednostops_matched['point_id'].isin(missing)][['point_id', 'final_match_geometry', 'speed_kmh']].copy()
#print(len(missing_df)) #10458, i.e., not all points were map matched 
#missing_df

#%% add missing points to df
#missing_df = missing_df.rename(columns={
#    'point_id': 'missing_prev_point_id',
#    'final_match_geometry': 'prev_point_id_geometry',
#    'speed_kmh': 'missing_speed_kmh'
#})
#missing_df

#%% don't think all of this was needed. just add the geometry of the prev_point_id
t_Ranui_speednostops_matched_o5.head()
#%% only add geometries that are map matched, if nan remove point
t_Ranui_speednostops_matched.head() # only interested in point_id and final_match_geometry
t_Ranui_speednostops_matched_prev_points = t_Ranui_speednostops_matched[['point_id', 'final_match_geometry']].rename(columns={'final_match_geometry': 'prev_point_matchedgeom'}).copy()
t_Ranui_speednostops_matched_prev_points = gpd.GeoDataFrame(
    t_Ranui_speednostops_matched_prev_points,
    geometry='prev_point_matchedgeom',
    crs=2193
)
t_Ranui_speednostops_matched_prev_points.geometry
#%% add info on prev point geometry to df
print(len(t_Ranui_speednostops_matched_o5))
merged_df = t_Ranui_speednostops_matched_o5.merge(t_Ranui_speednostops_matched_prev_points, on='point_id', how='left')
print(len(merged_df))
merged_df

#%% must have duplicate point_ids because merge added 4 rowa
duplicates = t_Ranui_speednostops_matched_o5['point_id'].duplicated(keep=False)
d = t_Ranui_speednostops_matched_o5[duplicates].sort_values('point_id')
print(d.point_id.unique())
#['3d461f850b9b0b6e2af0124803217a74e9ad6b99_1580973100'
# '3d461f850b9b0b6e2af0124803217a74e9ad6b99_1601447097'] 
# each have the same unix timetsamp and the same lat lng coordinates
d
#%% drop duplicates before merge
t_Ranui_speednostops_matched_o5 = t_Ranui_speednostops_matched_o5.drop_duplicates(subset='point_id')
t_Ranui_speednostops_matched_prev_points = t_Ranui_speednostops_matched_prev_points.drop_duplicates(subset='point_id', keep='first')

# add info on prev point geometry to df
print(len(t_Ranui_speednostops_matched_o5))
t_Ranui_speednostops_matched_o5_inclprev = t_Ranui_speednostops_matched_o5.merge(t_Ranui_speednostops_matched_prev_points, on='point_id', how='left')
print(len(t_Ranui_speednostops_matched_o5_inclprev))
t_Ranui_speednostops_matched_o5_inclprev



#%% try shortest path instead
# add a OriginDestination column
# these are all destination points, the speed is calculated to the origin, aka the prev point
t_Ranui_speednostops_matched_o5_inclprev['OriginDestination'] = 'destination'
print(t_Ranui_speednostops_matched_o5_inclprev.crs)
t_Ranui_speednostops_matched_o5_inclprev.head()
#%% need two seperate rows per speed_id for shortest_path function to work,
# one df per speed_id, all dfs stored in a list to loop over
# split df, then concat, must rename columns
t_Ranui_speednostops_matched_o5_inclprev_origin = t_Ranui_speednostops_matched_o5_inclprev[['prev_point_id', 'speed_id', 'prev_point_matchedgeom', 'OriginDestination']].copy()
t_Ranui_speednostops_matched_o5_inclprev_origin['OriginDestination'] = 'origin'
t_Ranui_speednostops_matched_o5_inclprev_origin.rename(columns={
    'prev_point_id': 'point_id',
    'prev_point_matchedgeom': 'final_match_geometry',
}, inplace=True)

t_Ranui_speednostops_matched_o5_inclprev_origin.set_geometry('final_match_geometry', inplace=True)
print(t_Ranui_speednostops_matched_o5_inclprev_origin.crs)
t_Ranui_speednostops_matched_o5_inclprev_origin = t_Ranui_speednostops_matched_o5_inclprev_origin.set_crs(epsg=4326, allow_override=True)
print(t_Ranui_speednostops_matched_o5_inclprev_origin.crs)
t_Ranui_speednostops_matched_o5_inclprev_origin = t_Ranui_speednostops_matched_o5_inclprev_origin.to_crs(epsg=2193)
print(t_Ranui_speednostops_matched_o5_inclprev_origin.crs)
t_Ranui_speednostops_matched_o5_inclprev_origin.head() # better!

#%% add back to df
import pandas as pd
print(t_Ranui_speednostops_matched_o5_inclprev.crs)
t_Ranui_speednostops_matched_o5_inclprev = t_Ranui_speednostops_matched_o5_inclprev.to_crs(epsg=2193)
print(t_Ranui_speednostops_matched_o5_inclprev.crs)

print(t_Ranui_speednostops_matched_o5_inclprev_origin.crs)

Ranui_speed_od = pd.concat([t_Ranui_speednostops_matched_o5_inclprev, t_Ranui_speednostops_matched_o5_inclprev_origin], ignore_index=True)
print(Ranui_speed_od.geometry)
print(Ranui_speed_od.crs)
Ranui_speed_od


#%% fix geomerty for shortest path
# List all geometry columns
geom_cols = [col for col in Ranui_speed_od.columns if Ranui_speed_od[col].dtype.name == 'geometry']

# Drop all geometry columns except 'final_match_geometry'
cols_to_drop = [col for col in geom_cols if col != 'final_match_geometry' and col in Ranui_speed_od.columns]
Ranui_speed_od = Ranui_speed_od.drop(columns=cols_to_drop)

# Set 'final_match_geometry' as the active geometry
Ranui_speed_od = Ranui_speed_od.rename(columns={'final_match_geometry': 'geometry'})
Ranui_speed_od = Ranui_speed_od.set_geometry('geometry')

#%% try 4326 for shortest path instead
Ranui_speed_od = Ranui_speed_od.to_crs(epsg=4326)
Ranui_speed_od.head()



#%% prev point assignment worked
t_Ranui_speednostops[['point_id', 'prev_point_id']]
#%% get 'origin destination pairs' again
# really only interested in point_id's that have a prev_point
# and their geometry as this is the destination geometry
print(t_Ranui_speednostops['prev_point_id'].isna().any()) 
# False, so drop columns with 'first point
t_Ranui_speednostops_prep = t_Ranui_speednostops[t_Ranui_speednostops["prev_point_id"] != "first point"].copy()
# for now: only keep columns of interest
#t_Ranui_speednostops_prep = t_Ranui_speednostops_prep[['point_id', 'speed_kmh', 'geometry', 'prev_point_id']].copy()
t_Ranui_speednostops_prep = t_Ranui_speednostops_prep[['uid', 'tid', 'point_id', 'geometry', 'prev_point_id', 'speed_kmh', 'unix_timestamp', 'time_diff_s', 'distance_m', 'acceleration']].copy()

t_Ranui_speednostops_prep.crs

#%% now get geometry of prev_point
prev_point = t_Ranui_speednostops_prep['prev_point_id'].copy()
prev_point.head()

#%% df of geometries
point_geom_df = t_Ranui_speednostops[['point_id', 'geometry', 'unix_timestamp']].copy()
point_geom_df
#%% merge to prev_point
print(len(prev_point))
prev_point_geom = pd.merge(prev_point, point_geom_df, how="left", left_on="prev_point_id", right_on="point_id")
prev_point_geom = prev_point_geom.drop(columns=["point_id"])
print(len(prev_point_geom)) # same length

prev_point_geom.head()
#%% rename geometry column 
print(type(prev_point_geom)) # not a gdf anymore

prev_point_geom = prev_point_geom.rename(columns={"geometry": "prev_point_geometry", "unix_timestamp": "prev_point_unix"})
prev_point_geom = gpd.GeoDataFrame(prev_point_geom, geometry="prev_point_geometry", crs=2193)

print(prev_point_geom.crs)
print(prev_point_geom.geometry)

print(t_Ranui_speednostops_prep.crs)
print(t_Ranui_speednostops_prep.geometry)

t_Ranui_speednostops_prep = t_Ranui_speednostops_prep.set_crs(2193, allow_override=True)
print(t_Ranui_speednostops_prep.crs)


#%% add geom back to df
t_Ranui_speednostops_od = pd.merge(t_Ranui_speednostops_prep, prev_point_geom, how="left", on="prev_point_id")
t_Ranui_speednostops_od.head()
#%% check geometries
t_Ranui_speednostops_od['geoms_equal'] = t_Ranui_speednostops_od.apply(lambda row: row['geometry'].equals(row['prev_point_geometry']), axis=1)
# also check point_id
t_Ranui_speednostops_od['id_equal'] = t_Ranui_speednostops_od['point_id'] == t_Ranui_speednostops_od['prev_point_id']

t_Ranui_speednostops_od.head(10)

#%% not all, but some geoms are equal
t_Ranui_speednostops_od['geoms_equal'].value_counts()
# 2,380 have the same origin destination point
# 55,436 do not

#%% need info on speed! to filter out speeds under 5kmh
t_Ranui_speednostops_od_o5 = t_Ranui_speednostops_od[t_Ranui_speednostops_od['speed_kmh']>=5].copy()
print(t_Ranui_speednostops_od_o5['geoms_equal'].value_counts()) # now all are false, i.e. we should get a valid distance between the points
t_Ranui_speednostops_od_o5.head()

#%% add lines connecting od
#from shapely.geometry import LineString
#t_Ranui_speednostops_od_o5['speed_line'] = t_Ranui_speednostops_od_o5.apply(lambda row: LineString([row['geometry'], row['prev_point_geometry']]), axis=1)
#t_Ranui_speednostops_od_o5['speed_line_m'] = t_Ranui_speednostops_od_o5['speed_line'].length
#t_Ranui_speednostops_od_o5 = t_Ranui_speednostops_od_o5.set_geometry('speed_line')
#print(t_Ranui_speednostops_od_o5.crs)
#print(t_Ranui_speednostops_od_o5.head()) # lines are not 0 anymore
#t_Ranui_speednostops_od_o5.head().plot() # and they do show up

#%%
t_Ranui_speednostops_od_o5 = t_Ranui_speednostops_od_o5.set_crs(2193, allow_override=True)
print(t_Ranui_speednostops_od_o5.crs)

#%% too look at the lines
#t_Ranui_speednostops_od_o5_gpkg = t_Ranui_speednostops_od_o5.drop(columns=["geometry", "prev_point_geometry"])
#print(t_Ranui_speednostops_od_o5_gpkg.geometry)
#print(t_Ranui_speednostops_od_o5_gpkg.crs)
#t_Ranui_speednostops_od_o5_gpkg.to_file("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/ranui_speed_lines/t_Ranui_speednostops_od_o5_lines.gpkg", driver="GPKG")







#%% now that geometries are fixed, try shortest path again. because lines are not aligned with roads.
# also is there speed attached to the lines?
t_Ranui_speednostops_od_o5.head() # yes, have speed info. but didn't keep speed id 
#%% might be easier to just add a new speed_id
t_Ranui_speednostops_od_o5['speed_id'] = t_Ranui_speednostops_od_o5['point_id'] + '_to_' + t_Ranui_speednostops_od_o5['prev_point_id']
t_Ranui_speednostops_od_o5.head()

#%% shortest routes requires a df with two rows, one for origin, one destination 
t_Ranui_speednostops_od_o5_origin = t_Ranui_speednostops_od_o5.copy()

print(t_Ranui_speednostops_od_o5_origin.crs)
print(t_Ranui_speednostops_od_o5_origin.geometry)

# update geometry
t_Ranui_speednostops_od_o5_origin = t_Ranui_speednostops_od_o5_origin.set_geometry("geometry")
print(t_Ranui_speednostops_od_o5_origin.crs)
print(t_Ranui_speednostops_od_o5_origin.geometry)

# clean df
t_Ranui_speednostops_od_o5_origin = t_Ranui_speednostops_od_o5_origin.drop(columns=["prev_point_id", "prev_point_geometry", "geoms_equal", "id_equal", "prev_point_unix"]) #"speed_line", "speed_line_m"])
# add OriginDestination column - point aka origin of speed calc
t_Ranui_speednostops_od_o5_origin['OriginDestination'] = 'origin'

t_Ranui_speednostops_od_o5_origin.head()



#%%
t_Ranui_speednostops_od_o5_destination = t_Ranui_speednostops_od_o5.copy()
print(t_Ranui_speednostops_od_o5_destination.columns)

t_Ranui_speednostops_od_o5_destination = t_Ranui_speednostops_od_o5_destination.drop(columns=["point_id", "geometry", "unix_timestamp", "geoms_equal", "id_equal"]) #, "speed_line", "speed_line_m"])

t_Ranui_speednostops_od_o5_destination = t_Ranui_speednostops_od_o5_destination.rename(columns={"prev_point_geometry": "geometry", "prev_point_unix": "unix_timestamp"})
t_Ranui_speednostops_od_o5_destination = t_Ranui_speednostops_od_o5_destination.set_geometry("geometry")
print(t_Ranui_speednostops_od_o5_destination.crs)
print(t_Ranui_speednostops_od_o5_destination.geometry)

#%% now i have two df, one with the geometry of the destination and one of the origin geometry
# prep destination df for concat
# add OriginDestination column - prev point aka destination of speed calc
t_Ranui_speednostops_od_o5_destination['OriginDestination'] = 'destination'
# unify column names
t_Ranui_speednostops_od_o5_destination = t_Ranui_speednostops_od_o5_destination.rename(columns={"prev_point_id": "point_id"})

t_Ranui_speednostops_od_o5_destination.head()


#%% combine the dfs again - concat
t_Ranui_speednostops_od_o5_final = pd.concat([t_Ranui_speednostops_od_o5_origin, t_Ranui_speednostops_od_o5_destination], ignore_index=True)
t_Ranui_speednostops_od_o5_final = t_Ranui_speednostops_od_o5_final.sort_values(by='speed_id').reset_index(drop=True)
t_Ranui_speednostops_od_o5_final.head()

#%% export for later
t_Ranui_speednostops_od_o5_final.to_parquet("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/t_Ranui_speednostops_od_o5_forShortestPath.parquet")

#%% then split by speed_id and store dfs in list
t_Ranui_speednostops_od_o5_final_l = [group_df for _, group_df in t_Ranui_speednostops_od_o5_final.groupby('speed_id')]
t_Ranui_speednostops_od_o5_final_l[0]

#%% shortest path should return a road segment with speed attribute 
# look at function to ensure speed_id / speed_kmh column are maintained

# use shortest_path function from this py file as it inclused edge data
#%% update function for this scenario
def shortest_path_speed(od_df, network = 'drive', local_crs = 2193):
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
    origin = od_df[od_df['origin_destination'] == 'origin']
    destination = od_df[od_df['origin_destination'] == 'destination']
    # store odid info
    odid = od_df['odid'].unique()[0]
    uid_bckup = origin['uid'].unique()[0]
    tid_bckup = origin['tid'].unique()[0]
    #print(f'processing {odid}')

    # speed relevant
    speed_kmh = od_df['speed_kmh'].unique()[0]
    acceleration = od_df['acceleration'].unique()[0]
    distance_m = od_df['distance_m'].unique()[0]
    time_diff_s = od_df['time_diff_s'].unique()[0]
    unix_origin = origin['unix_timestamp'].unique()[0]
    unix_destination = origin['unix_timestamp'].unique()[0]

    
    
    # Reproject all data
    origin_proj = origin.to_crs(crs=local_crs)
    destination_proj = destination.to_crs(crs=local_crs)

    # after creating destination_proj
    if destination_proj.empty or destination_proj.geometry.is_empty.any() or destination_proj.geometry.isna().any():
        print("Warning: Destination GeoDataFrame has empty or missing geometries!")
        print(destination_proj)
        return None  # skip this OD pair
    if destination_proj.geometry.x.isna().any() or destination_proj.geometry.y.isna().any():
        print("Warning: Destination geometry contains NaNs in x or y coordinates!")
        return None

    

    
    
    # nodes from the graph
    nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    # get nearest nodes
    closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
    closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]
    # find shortest routes between nodes
    # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    if route[0] == route[-1]:
        print(f"Origin and destination are the same node for od pair {odid}! Skipping.")
        return None  # for now

    # extract the edges along the route for more attributes
    edge_data = []
    for u, v in zip(route[:-1], route[1:]):
        edge_dict = graph_proj.get_edge_data(u, v)
        edge = edge_dict[0] if isinstance(edge_dict, dict) else edge_dict

        if 'geometry' in edge:
            geom = edge['geometry']
        else:
            geom = LineString([(graph_proj.nodes[u]['x'], graph_proj.nodes[u]['y']),
                            (graph_proj.nodes[v]['x'], graph_proj.nodes[v]['y'])])

        edge_data.append({
            'uid' : uid_bckup,
            'tid' : tid_bckup,
            'speed_kmh' : speed_kmh, 
            'acceleration' : acceleration, 
            'distance_m' : distance_m, 
            'time_diff_s' : time_diff_s, 
            'unix_origin' : unix_origin, 
            'unix_destination' : unix_destination,
            'shortest_path_id_od': odid,
            'u_start_node': u,
            'v_end_node': v,
            'osmid': edge.get('osmid'),
            'name': edge.get('name'),
            'length': edge.get('length'),
            'maxspeed': edge.get('maxspeed'),
            'geometry': geom
        })
    edge_gdf = gpd.GeoDataFrame(edge_data, geometry='geometry', crs=graph_proj.graph['crs'])

    # Create a LineString out of the route
    path = LineString(list(route_nodes.geometry.values))
    
    # result into  GeoDataFrame
    shortest_route = gpd.GeoDataFrame({'geometry': [path]}, geometry='geometry', crs=route_nodes.crs)  # or 'EPSG:2193' if in meters, # FINAL SHORTEST PATH
    
    # add attributes of points to connect
    shortest_route['uid'] = origin['uid'].unique()[0]
    shortest_route['tid'] = origin['tid'].unique()[0]

    shortest_route['shortest_path_id_od'] = odid
    shortest_route['speed_kmh'] = speed_kmh

    shortest_route['acceleration'] = acceleration
    shortest_route['distance_m'] = distance_m
    shortest_route['time_diff_s'] = time_diff_s
    shortest_route['unix_origin'] = unix_origin
    shortest_route['unix_destination'] = unix_destination

    #shortest_route['origin_timestamp'] = origin['unix_timestamp'].unique()[0]
    #shortest_route['destination_timestamp'] = destination['unix_timestamp'].unique()[0]

    
    #shortest_route['origin_match_geometry'] = origin['final_match_geometry'].unique()[0]
    #shortest_route['destination_match_geometry'] = destination['final_match_geometry'].unique()[0]

    
    # add attributes of closest node
    shortest_route['osmid_closest_origin_node'] = closest_origin_node
    shortest_route['lon_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lon'].unique()[0]
    shortest_route['lat_closest_origin_node'] = nodes.loc[[closest_origin_node]]['lat'].unique()[0]
    # want geometry in 4326
    nodes = nodes.to_crs(4326)
    #shortest_route['geom4326_closest_origin_node'] = nodes.loc[[closest_origin_node]]['geometry'].unique()[0]
    
    shortest_route['osmid_closest_destination_node'] = closest_destination_node
    shortest_route['lon_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lon'].unique()[0]
    shortest_route['lat_closest_destination_node'] = nodes.loc[[closest_destination_node]]['lat'].unique()[0]
    #shortest_route['geom4326_closest_destination_node'] = nodes.loc[[closest_destination_node]]['geometry'].unique()[0]
    
    return(shortest_route, edge_gdf) 



#%% run fo all points
t_Ranui_speednostops_od_o5_final_wgs = t_Ranui_speednostops_od_o5_final.to_crs(epsg=4326)
t_Ranui_speednostops_od_o5_final_wgs = t_Ranui_speednostops_od_o5_final_wgs.rename(columns={"OriginDestination": "origin_destination", "speed_id": "odid"})
# split df into list of dfs by speed id
t_Ranui_speednostops_od_o5_final_wgs_l = [group_df for _, group_df in t_Ranui_speednostops_od_o5_final_wgs.groupby('odid')]




#%% actuall run the shortest path 

routes_list = []
edges_list = []

fail_same_od_list =[]

for i, df in enumerate(t_Ranui_speednostops_od_o5_final_wgs_l):
    print(f"Processing DataFrame {i+1}/{len(t_Ranui_speednostops_od_o5_final_wgs_l)}")
    speed_id = df.odid.unique()[0]
    
    result = shortest_path_speed(df)
    
    if result is None:
        print(f"Skipped speed_id {speed_id} due to same origin and destination.")
        fail_same_od_list.append(speed_id)
        continue  # skip to next iteration
    
    route, edge = result

    # write to parquet - will take time but needed as a backup
    route.to_parquet(f"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/ranui_speed_shortestpath/routes/Ranui_speedo5_routes_{speed_id}.parquet")

    # prepping edge for export to parquet
    edge['osmid'] = edge['osmid'].apply(
            lambda x: '_'.join(map(str, x)) if isinstance(x, list) else str(x)
        )
    edge.to_parquet(f"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/ranui_speed_shortestpath/edges/Ranui_speedo5_edges_{speed_id}.parquet")

    routes_list.append(route)
    edges_list.append(edge)



#%% multi threaded approach
# based on https://github.com/bryanvallejo16/shortest-path-osm/blob/main/shortest_path_osm_updated_example.ipynb

import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point
import osmnx  as ox
import networkx as nx
import matplotlib.pyplot as plt

import warnings
warnings.filterwarnings('ignore')



import os
import gc
from concurrent.futures import ThreadPoolExecutor  # or ProcessPoolExecutor
import pandas as pd

max_workers = os.cpu_count()

def process_single_df(df):
    try:
        speed_id = df.odid.unique()[0]
        print(f"Processing speed_id {speed_id}")

        result = shortest_path_speed(df)
        if result is None:
            print(f"Skipped speed_id {speed_id} due to same origin and destination.")
            return ('fail', speed_id, None, None)

        route, edge = result

        # Prepare edge
        edge['osmid'] = edge['osmid'].apply(
            lambda x: '_'.join(map(str, x)) if isinstance(x, list) else str(x)
        )

        # Write to parquet
        route.to_parquet(f"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/ranui_speed_shortestpath/routes/Ranui_speedo5_routes_{speed_id}.parquet")
        edge.to_parquet(f"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_speed/ranui_speed_shortestpath/edges/Ranui_speedo5_edges_{speed_id}.parquet")

        # Free memory
        gc.collect()

        return ('success', speed_id, route, edge)

    except Exception as e:
        print(f"Error processing speed_id {speed_id}: {e}")
        return ('error', speed_id, None, None)


def process_all_dfs_concurrently(df_list):
    routes_list = []
    edges_list = []
    fail_same_od_list = []
    error_list = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(process_single_df, df) for df in df_list]

        for future in futures:
            status, speed_id, route, edge = future.result()
            if status == 'success':
                routes_list.append(route)
                edges_list.append(edge)
            elif status == 'fail':
                fail_same_od_list.append(speed_id)
            else:
                error_list.append(speed_id)

    return routes_list, edges_list, fail_same_od_list, error_list


# Usage example:
routes, edges, failed, errors = process_all_dfs_concurrently(t_Ranui_speednostops_od_o5_final_wgs_l)

print(f"Processed {len(routes)} routes successfully.")
print(f"Skipped {len(failed)} due to same origin/destination.")
print(f"Errors in {len(errors)} speed_ids.")



# started running 16:32 on 11 Aug
# 140 at 5:15
#' still at 140 1t 5:29, wounder if it got stuck', only 139 edges - MUST LOOK AT D DRIVE NOT R
# 5.9k routes at 11:15 on 12 Aug. out of 35k (some will be skipped dur to same origin destination node)
# 6.1k at 12
# 6.4k at 1pm
# 7.5k at 5pm 12 Aug. stopped to use VM for something else

# not as many esges as routes

# only interested in osmids and speed (and timestamps, and tid and uid) really
# so no need to export edges themselves

# when origin and destination have the same node: can we find the osmid of the edges along the node?
# to assign the speed instead of skippingu?  

#%% DO NOT RUN FOR ALL TRAJECTORY POINTS, ONLY FOR POINTS ON SENSITIVE ROAD SEGMENTS
edges_gdf.head() # sensitive road segments
# would really like to see this on a map:
# first two roads habe the same osmid. but different start and end notes

#%%

#%%
#import folium

# transform to 4326 for folium to work
edges_4326 = edges_gdf.to_crs(epsg=4326)
od_df_4326 = od_df[['odid', 'origin_destination', 'final_match_geometry']].copy()
print(od_df_4326.crs)

center = [edges_4326.geometry.centroid.y.mean(), edges_4326.geometry.centroid.x.mean()]
m = folium.Map(location=center, zoom_start=12, tiles='CartoDB Positron')
folium.GeoJson(edges_4326).add_to(m)
#folium.GeoJson(od_df_4326).add_to(m)
folium.GeoJson(
    od_df_4326,
    name='Points',
    marker=folium.CircleMarker(radius=6, color='blue', fill=True, fill_color='blue')
).add_to(m)


m.save("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/maps/edges_sensitive_incl_od.html")  # Saves to a file

#%% add ranui to map
suburbs = gpd.read_file('D:/paper2/Data/extraData/suburbs/nz-suburbs-and-localities.shp')
suburbs = suburbs[suburbs['name']=='Ranui']
print(suburbs.crs) # 2193
#%%
#import folium
#import branca.colormap as cm


suburbs_4326 = suburbs.to_crs(4326)

# Unique values for your line attribute
unique_ids = edges_4326['shortest_path_id_od'].unique()

# Create a colormap for lines (categorical colors)
colors = cm.linear.Set1_09.scale(0, len(unique_ids))
color_dict = {k: colors(i) for i, k in enumerate(unique_ids)}

# Center the map
bounds = edges_4326.total_bounds  # [minx, miny, maxx, maxy]
center = [(bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2]
m = folium.Map(location=center, zoom_start=12, tiles='CartoDB Positron')

# Define style function for GeoJson
def style_function(feature):
    sp_id = feature['properties']['shortest_path_id_od']
    return {
        'color': color_dict.get(sp_id, 'black'),
        'weight': 3,
        'opacity': 0.2
    }

# Add GeoJson with style function (no explicit Python loop)
folium.GeoJson(
    edges_4326,
    style_function=style_function,
    tooltip=folium.GeoJsonTooltip(fields=['shortest_path_id_od'])
).add_to(m)

folium.GeoJson(suburbs_4326).add_to(m)

# Save map
m.save(r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150\maps\edges_colored_by_spid.html")

#%% now find trajectories on these road segments
# map matching trajectories only returns match_roadname and not for all points - would be a way to confirm points on road
speed_gdf  = gpd.read_file("D:\paper2\Data\Output\Ranui_cloaked_2sig100150/MapMatchFix_Ranui_attributes_all_mapmatched_final_Aug12_4326.gpkg")
print(speed_gdf.crs)

speed_gdf.geometry # automatically renamed final_match_geometry to geometry while exporting...


#%% map points on road
# transform to 4326 for folium to work
#edges_4326 = edges_gdf.to_crs(epsg=4326)

center = [edges_4326.geometry.centroid.y.mean(), edges_4326.geometry.centroid.x.mean()]
m = folium.Map(location=center, zoom_start=12, tiles='CartoDB Positron')
folium.GeoJson(edges_4326).add_to(m)
folium.GeoJson(
    speed_gdf,
    name='Points',
    marker=folium.CircleMarker(radius=2, color='blue', fill=True, fill_color='blue')
).add_to(m)


m.save("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/maps/edges_sensitive_incl_speed.html")  # Saves to a file



#%% find speed points on edges of interest
print(len(edges_gdf)) # 5537
edges_gdf.shortest_path_id_od.nunique() # 1154 
# 1.154 origin destination pairs connected by more than one edge eache (5,537)

#%%
# Treat NaN and empty strings as empty
empty_count = ((speed_gdf['match_roadname'].isna()) | (speed_gdf['match_roadname'] == "")).sum()
non_empty_count = len(speed_gdf) - empty_count

print(f"Non-empty: {non_empty_count}") # 60241
print(f"Empty: {empty_count}") # 3371 - most are actually not empy!

# but one road_name can consist of many edges, as the same road name has many osmids in edges_gdf

#%% (1) now identify map matched points with valid speeds on these road segments
# be safe and buffer point slighlty to make instersect easier
# Buffer points by 0.5 meters
speed_gdf = speed_gdf.to_crs(2193)
print(speed_gdf.crs)
speed_gdf["buffer_geom"] = speed_gdf.geometry.buffer(0.5)
speed_gdf = speed_gdf.set_geometry("buffer_geom")
print(speed_gdf.crs)
print(speed_gdf.geometry)

#%%
print(edges_gdf.crs)
#%% add intersect info to points
speed_gdf["intersects_line"] = speed_gdf["buffer_geom"].intersects(edges_gdf.unary_union)
speed_gdf.head()
#%%
speed_gdf["intersects_line"].value_counts()
# True 53,432, same as when intersect is done manually
# only 10,180 points are on non-sensitive points


#%% visually explore intersect results
#speed_gdf_4326 = speed_gdf.to_crs(4326)
#speed_gdf_4326 = speed_gdf_4326.drop(columns=['geometry'])

gdf_true = speed_gdf_4326[speed_gdf_4326['intersects_line'] == True]
gdf_false = speed_gdf_4326[speed_gdf_4326['intersects_line'] == False]

#center = [
#    edges_4326.geometry.centroid.y.mean(),
#    edges_4326.geometry.centroid.x.mean()
#]

m = folium.Map(location=center, zoom_start=12, tiles='CartoDB Positron')

# Add line layer
folium.GeoJson(edges_4326, name='Edges').add_to(m)

# Add 'True' intersect polygons in green
folium.GeoJson(
    gdf_true,
    name='Intersect = True',
    style_function=lambda feature: {
        'fillColor': 'green',
        'color': 'green',
        'weight': 1,
        'fillOpacity': 0.6,
    },
    tooltip=folium.GeoJsonTooltip(fields=['intersects_line'])
).add_to(m)

# Add 'False' intersect polygons in red
folium.GeoJson(
    gdf_false,
    name='Intersect = False',
    style_function=lambda feature: {
        'fillColor': 'red',
        'color': 'red',
        'weight': 1,
        'fillOpacity': 0.6,
    },
    tooltip=folium.GeoJsonTooltip(fields=['intersects_line'])
).add_to(m)



m.save("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/maps/edges_sensitive_incl_speed_intersect.html")


#%%
# Keep only points whose buffers intersect with any line
print(len(speed_gdf)) # 63,612 
speed_onEdges_gdf = speed_gdf[speed_gdf["buffer_geom"].intersects(edges_gdf.unary_union)]
print(len(speed_onEdges_gdf)) # 53,432

#%% these must be valid od pairs, i.e. each speed_id must occur twice
print(len(speed_onEdges_gdf)) # 53,432
# Count how many times each speed_id occurs
counts = speed_onEdges_gdf['speed_id'].value_counts()

# Get the speed_ids that occur at least twice
valid_speed_ids = counts[counts >= 2].index

# Filter the GeoDataFrame to keep only those rows
speed_onEdges_gdf_validOD = speed_onEdges_gdf[speed_onEdges_gdf['speed_id'].isin(valid_speed_ids)].copy()
print(len(speed_onEdges_gdf_validOD)) # 50,050

#%% (2) then run shortest path inbetween these points only
# want point geometry again!
speed_onEdges_gdf_validOD = speed_onEdges_gdf_validOD.set_geometry('geometry')
print(speed_onEdges_gdf_validOD.geometry)
print(speed_onEdges_gdf_validOD.crs)
speed_onEdges_gdf_validOD = speed_onEdges_gdf_validOD.drop(columns=['buffer_geom'])

speed_onEdges_gdf_validOD.head()

#%% export these as backup
speed_onEdges_gdf_validOD
speed_onEdges_gdf_validOD.to_parquet('D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath/speed_onEdges_gdf_validOD_Aug12.parquet')


#%% (2a) only store edge info, not routes ---> update function 
def shortest_path_speed_edges(od_df, network = 'drive', local_crs = 2193):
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
    #edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
    # Get CRS info UTM
    #local_crs = edges.crs
    
    # sepearte origin destination pair into their own df
    origin = od_df[od_df['origin_destination'] == 'origin']
    destination = od_df[od_df['origin_destination'] == 'destination']
    # store odid info
    odid = od_df['odid'].unique()[0]
    uid_bckup = origin['uid'].unique()[0]
    tid_bckup = origin['tid'].unique()[0]
    #print(f'processing {odid}')

    # speed relevant
    speed_kmh = od_df['speed_kmh'].unique()[0]
    acceleration = od_df['acceleration'].unique()[0]
    distance_m = od_df['distance_m'].unique()[0]
    time_diff_s = od_df['time_diff_s'].unique()[0]
    unix_origin = origin['unix_timestamp'].unique()[0]
    unix_destination = destination['unix_timestamp'].unique()[0]
    
    # Reproject all data
    origin_proj = origin.to_crs(crs=local_crs)
    destination_proj = destination.to_crs(crs=local_crs)

    # after creating destination_proj
    if destination_proj.empty or destination_proj.geometry.is_empty.any() or destination_proj.geometry.isna().any():
        print("Warning: Destination GeoDataFrame has empty or missing geometries!")
        print(destination_proj)
        return None  # skip this OD pair
    if destination_proj.geometry.x.isna().any() or destination_proj.geometry.y.isna().any():
        print("Warning: Destination geometry contains NaNs in x or y coordinates!")
        return None

   
    
    # nodes from the graph
    #nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    # get nearest nodes
    closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
    closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]
    # find shortest routes between nodes
    # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    #route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    if route[0] == route[-1]:
        print(f"Origin and destination are the same node for od pair {odid}! Skipping.")
        return None  # for now

    # extract the edges along the route for more attributes
    edge_data = []
    for u, v in zip(route[:-1], route[1:]):
        edge_dict = graph_proj.get_edge_data(u, v)
        edge = edge_dict[0] if isinstance(edge_dict, dict) else edge_dict

        if 'geometry' in edge:
            geom = edge['geometry']
        else:
            geom = LineString([(graph_proj.nodes[u]['x'], graph_proj.nodes[u]['y']),
                            (graph_proj.nodes[v]['x'], graph_proj.nodes[v]['y'])])

        edge_data.append({
            'uid' : uid_bckup,
            'tid' : tid_bckup,
            'speed_kmh' : speed_kmh, 
            'acceleration' : acceleration, 
            'distance_m' : distance_m, 
            'time_diff_s' : time_diff_s, 
            'unix_origin' : unix_origin, 
            'unix_destination' : unix_destination,
            'shortest_path_id_od': odid,
            'u_start_node': u,
            'v_end_node': v,
            'osmid': edge.get('osmid'),
            'name': edge.get('name'),
            'length': edge.get('length'),
            'maxspeed': edge.get('maxspeed'),
            'geometry': geom
        })
    edge_gdf = gpd.GeoDataFrame(edge_data, geometry='geometry', crs=graph_proj.graph['crs'])
   
    return(edge_gdf) 



#%% want list of od df

# rename columns becuase function isn't updated and 
speed_onEdges_gdf_validOD = speed_onEdges_gdf_validOD.rename(columns={"OriginDestination": "origin_destination", "speed_id": "odid"})

# data should be in utm to start with 
speed_onEdges_gdf_validOD_wgs = speed_onEdges_gdf_validOD.to_crs(epsg=4326)

# list
speed_onEdges_gdf_validOD_wgs_l = [group for _, group in speed_onEdges_gdf_validOD_wgs.groupby('odid')]
print(len(speed_onEdges_gdf_validOD_wgs_l)) # 25,025 od pairs for speed shortest path

#%% multi threaded approach
# based on https://github.com/bryanvallejo16/shortest-path-osm/blob/main/shortest_path_osm_updated_example.ipynb

import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point
import osmnx  as ox
import networkx as nx
import matplotlib.pyplot as plt

import warnings
warnings.filterwarnings('ignore')



import os
import gc
from concurrent.futures import ThreadPoolExecutor  # or ProcessPoolExecutor
import pandas as pd

max_workers = os.cpu_count()

def process_single_df(df):
    try:
        speed_id = df.odid.unique()[0]
        print(f"Processing speed_id {speed_id}")

        edge = shortest_path_speed_edges(df)
        if edge is None:
            print(f"Skipped speed_id {speed_id} due to same origin and destination.")
            return ('fail', speed_id, None, None)

         # Prepare edge
        edge['osmid'] = edge['osmid'].apply(
            lambda x: '_'.join(map(str, x)) if isinstance(x, list) else (str(x) if pd.notnull(x) else '')
        )


        # Write to parquet
        edge.to_parquet(f"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath/Ranui_speed_cloakedareas_shortestpath_edges/Ranui_sen_speedo5_edges_{speed_id}.parquet")

        # Free memory
        gc.collect()

        return ('success', speed_id, edge)

    except Exception as e:
        print(f"Error processing speed_id {speed_id}: {e}")
        return ('error', speed_id, None, None)


def process_all_dfs_concurrently(df_list):
    edges_list = []
    fail_same_od_list = []
    error_list = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(process_single_df, df) for df in df_list]

        for future in futures:
            status, speed_id, route, edge = future.result()
            if status == 'success':
                edges_list.append(edge)
            elif status == 'fail':
                fail_same_od_list.append(speed_id)
            else:
                error_list.append(speed_id)

    return edges_list, fail_same_od_list, error_list


#%% apply function
edges, failed, errors = process_all_dfs_concurrently(speed_onEdges_gdf_validOD_wgs_l)

print(f"Processed {len(edges)} edges successfully.")
print(f"Skipped {len(failed)} due to same origin/destination.")
print(f"Errors in {len(errors)} speed_ids.")



#%% UPDATED TO USE PROCESSPOOLEXECTUR AS BETTER FOR SHORTEST PATH COMPETITION
import os
import gc
import pandas as pd

max_workers = os.cpu_count()

def process_single_df(df):
    try:
        speed_id = df.odid.unique()[0]
        print(f"Processing speed_id {speed_id}")

        edge = shortest_path_speed_edges(df)
        if edge is None:
            print(f"Skipped speed_id {speed_id} due to same origin and destination.")
            return ('fail', speed_id, None, None)

         # Prepare edge
        edge['osmid'] = edge['osmid'].apply(
            lambda x: '_'.join(map(str, x)) if isinstance(x, list) else (str(x) if pd.notnull(x) else '')
        )


        # Write to parquet
        edge.to_parquet(f"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath/Ranui_speed_cloakedareas_shortestpath_edges/Ranui_sen_speedo5_edges_{speed_id}.parquet")

        # Free memory
        gc.collect()

        return ('success', speed_id, edge)

    except Exception as e:
        print(f"Error processing speed_id {speed_id}: {e}")
        return ('error', speed_id, None, None)


from concurrent.futures import ProcessPoolExecutor, as_completed
from tqdm import tqdm

max_workers = os.cpu_count()

def process_all_dfs_concurrently(df_list):
    fail_same_od_list = []
    error_list = []

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_single_df, df): df for df in df_list}

        for future in tqdm(as_completed(futures), total=len(futures), desc="Processing OD pairs"):
            status, speed_id, _ = future.result()
            if status == 'fail':
                fail_same_od_list.append(speed_id)
            elif status == 'error':
                error_list.append(speed_id)

    return fail_same_od_list, error_list


#%% apply function
failed, errors = process_all_dfs_concurrently(speed_onEdges_gdf_validOD_wgs_l)










#%% update to function and data to be processed
# get list of speed_id (now odid for function)
speed_id_od = speed_onEdges_gdf_validOD_wgs.odid.unique()
len(speed_id_od)
#%% check for existing edges between points and copy them to a new folder
import os
import shutil
from tqdm import tqdm

# Paths
src_folder = r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150\Ranui_speed\ranui_speed_shortestpath\edges"
dst_folder = r"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath/Ranui_clakedareas_shortestpath_edges_fisrtrun"

os.makedirs(dst_folder, exist_ok=True)

# list of IDs
ids_list = speed_onEdges_gdf_validOD_wgs.odid.unique()
ids_set = set(ids_list)  # faster lookups
matched_ids = set()

# Loop through files in folder
for file_name in tqdm(os.listdir(src_folder), desc="Checking files"):
    if not file_name.endswith(".parquet"):
        continue
    
    # Extract the ID from the filename
    if file_name.startswith("Ranui_speedo5_edges_"):
        file_id = file_name.replace("Ranui_speedo5_edges_", "").replace(".parquet", "")
        
        if file_id in ids_set:
            matched_ids.add(file_id)
            
            # Copy file to new folder
            src_path = os.path.join(src_folder, file_name)
            dst_path = os.path.join(dst_folder, file_name)
            shutil.copy2(src_path, dst_path)

# Remove matched IDs from list
remaining_ids = list(ids_set - matched_ids)

print(F"original number of ids {len(ids_list)}")
print(f"Matched {len(matched_ids)} files, copied to {dst_folder}") # 4,233 points of interests already processed before (edges generated)
print(f"Remaining IDs: {len(remaining_ids)}") # 20,792 remaining

#%%
remaining_ids_set = set(remaining_ids) # set is faster
print(len(speed_onEdges_gdf_validOD_wgs)) # 50,050
speed_onEdges_gdf_validOD_wgs_filtered = speed_onEdges_gdf_validOD_wgs[speed_onEdges_gdf_validOD_wgs["odid"].isin(remaining_ids_set)].copy()
print(f"Filtered dataframe has {len(speed_onEdges_gdf_validOD_wgs_filtered)} rows") # 41,584 
print(speed_onEdges_gdf_validOD_wgs_filtered.geometry)
print(speed_onEdges_gdf_validOD_wgs_filtered.crs)
speed_onEdges_gdf_validOD_wgs_filtered.head()
#%% double check there is two records for each odid - should be the case
(speed_onEdges_gdf_validOD_wgs_filtered["odid"].value_counts().eq(2).all())

#%% split df into their own df files
import os

output_folder = r"D:/paper2/Data/Output/Ranui_cloaked_2sig100150/Ranui_cloakedareas_shortestpath/Ranui_speed_od_remaining" 
os.makedirs(output_folder, exist_ok=True)

for odid, df_group in speed_onEdges_gdf_validOD_wgs_filtered.groupby("odid"):
    file_path = os.path.join(output_folder, f"Ranui_speedo5_edges_{odid}.parquet")
    df_group.to_parquet(file_path, index=False)

#%% workinng with a list of df is faster but takes up more memory
# clear memory
# List all variable names in the current global namespace
list(globals().keys())
# only want to keep 
#speed_onEdges_gdf_validOD_wgs_filtered as a list

for name in ['pickle_folder', 'gdfs', 'cleaned_geoms', 'df', 'gdf', 'Ranui_mapmatched_gdf', 'df_counts', 'total',
 'df_orig', 'duplicates_in_orig', 'duplicate_key_counts', 'df_orig_deduped', 'duplicates_combined', 'Ranui_mapmatched_gdf_deduped',
 'df_orig_mapmatched', 'gdf_orig_mapmatched', 'missing_geometry', 'columns_to_fill', 'prev_status',
 'm_false', 'm_false_has_geom', 'mask', 'compute_gap_label_working', 'gdf_orig_mapmatched_backup', 'gaplabel_false',
 'row', 'label', 'point_id', 'search_space', 'direction', 'is_edge_case', 'next_valid', 'valid_row',
 'gdf_orig_mapmatched_p', 'dumps', 'get_valid_od', 'gdf_orig_mapmatched_od', 'od_df', 'LineString', 'shortest_path',
 'routes_l', 'edges_l', 'failed_odids', 'l', 'odid', 'result', 'route', 'edge', 'routes_gdf', 'edges_gdf',
 'total_odids', 'failed_count', 'failed_percentage', 'failed_odids_df', 'center', 'm', 'edges_4326',
 'od_df_4326', 'unique_ids', 'colors', 'color_dict', 'bounds', 'style_function', 'suburbs', 'suburbs_4326',
 'speed_gdf', 'speed_4326', 'speed_gdf_fix', 'mapping', 'shape', 'non_empty_count', 'empty_count',
 'speed_onEdges_gdf', 'point_style', 'speed_gdf_4326', 'non_polygons', 'gdf_true', 'gdf_false', 'valid_speed_ids',
 'speed_onEdges_gdf_validOD', 'shortest_path_speed_edges', 'speed_onEdges_gdf_validOD_l', 'speed_onEdges_gdf_validOD_wgs',
 'speed_onEdges_gdf_validOD_wgs_l', 'speed_id_od', 'matched_ids', 'remaining_ids', 'remaining_ids_set',
 'df_group']:
    if name in globals():
        del globals()[name] # hasnÄt changed RAM usage
#%% speed_onEdges_gdf_validOD_wgs_filtered as a list
speed_onEdges_gdf_validOD_wgs_filtered_l = [
    group for _, group in speed_onEdges_gdf_validOD_wgs_filtered.groupby("odid")
]
#%% check geometry
print(speed_onEdges_gdf_validOD_wgs_filtered_l[0].crs)  
print(speed_onEdges_gdf_validOD_wgs_filtered_l[0].geometry)  


#%% updated code
import os
#from concurrent.futures import ProcessPoolExecutor, as_completed # better for shortest path, but doesnt work with interactive windows
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

max_workers = os.cpu_count()

import traceback

# shortest path based on https://github.com/bryanvallejo16/shortest-path-osm/blob/main/shortest_path_osm_updated_example.ipynb

import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point
import osmnx  as ox
import networkx as nx
import matplotlib.pyplot as plt

import warnings
warnings.filterwarnings('ignore')

def shortest_path_speed_edges(od_df, network = 'drive', local_crs = 2193):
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
    #edges = ox.graph_to_gdfs(graph_proj, nodes=False)
    
    # Get CRS info UTM
    #local_crs = edges.crs
    
    # sepearte origin destination pair into their own df
    origin = od_df[od_df['origin_destination'] == 'origin']
    destination = od_df[od_df['origin_destination'] == 'destination']
    # store odid info
    odid = od_df['odid'].unique()[0]
    uid_bckup = origin['uid'].unique()[0]
    tid_bckup = origin['tid'].unique()[0]
    #print(f'processing {odid}')

    # speed relevant
    speed_kmh = od_df['speed_kmh'].unique()[0]
    acceleration = od_df['acceleration'].unique()[0]
    distance_m = od_df['distance_m'].unique()[0]
    time_diff_s = od_df['time_diff_s'].unique()[0]
    unix_origin = origin['unix_timestamp'].unique()[0]
    unix_destination = destination['unix_timestamp'].unique()[0]
    
    # Reproject all data
    origin_proj = origin.to_crs(crs=local_crs)
    destination_proj = destination.to_crs(crs=local_crs)

    # after creating destination_proj
    if destination_proj.empty or destination_proj.geometry.is_empty.any() or destination_proj.geometry.isna().any():
        print("Warning: Destination GeoDataFrame has empty or missing geometries!")
        print(destination_proj)
        return None  # skip this OD pair
    if destination_proj.geometry.x.isna().any() or destination_proj.geometry.y.isna().any():
        print("Warning: Destination geometry contains NaNs in x or y coordinates!")
        return None

   
    
    # nodes from the graph
    #nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    # get nearest nodes
    closest_origin_node = ox.nearest_nodes(G=graph_proj, X=origin_proj.geometry.x, Y=origin_proj.geometry.y)[0]
    closest_destination_node = ox.nearest_nodes(G=graph_proj, X=destination_proj.geometry.x, Y=destination_proj.geometry.y)[0]
    # find shortest routes between nodes
    # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    #route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    if route[0] == route[-1]:
        print(f"Origin and destination are the same node for od pair {odid}! Skipping.")
        return None  # for now

    # extract the edges along the route for more attributes
    edge_data = []
    for u, v in zip(route[:-1], route[1:]):
        edge_dict = graph_proj.get_edge_data(u, v)
        edge = edge_dict[0] if isinstance(edge_dict, dict) else edge_dict

        if 'geometry' in edge:
            geom = edge['geometry']
        else:
            geom = LineString([(graph_proj.nodes[u]['x'], graph_proj.nodes[u]['y']),
                            (graph_proj.nodes[v]['x'], graph_proj.nodes[v]['y'])])

        edge_data.append({
            'uid' : uid_bckup,
            'tid' : tid_bckup,
            'speed_kmh' : speed_kmh, 
            'acceleration' : acceleration, 
            'distance_m' : distance_m, 
            'time_diff_s' : time_diff_s, 
            'unix_origin' : unix_origin, 
            'unix_destination' : unix_destination,
            'shortest_path_id_od': odid,
            'u_start_node': u,
            'v_end_node': v,
            'osmid': edge.get('osmid'),
            'name': edge.get('name'),
            'length': edge.get('length'),
            'maxspeed': edge.get('maxspeed'),
            'geometry': geom
        })
    edge_gdf = gpd.GeoDataFrame(edge_data, geometry='geometry', crs=graph_proj.graph['crs'])
   
    return(edge_gdf) 

def process_single_df(df):
    try:
        speed_id = df.odid.unique()[0]
        edge = shortest_path_speed_edges(df)
        if edge is None:
            return ('fail', speed_id)

        edge['osmid'] = edge['osmid'].apply(
            lambda x: '_'.join(map(str, x)) if isinstance(x, list) else (str(x) if x is not None else '')
        )
        output_path = os.path.join(
            "D:", "paper2", "Data", "Output", "Ranui_cloaked_2sig100150",
            "Ranui_cloakedareas_shortestpath", "Ranui_speed_cloakedareas_shortestpath_edges",
            f"Ranui_speedo5_edges_{speed_id}.parquet"
        )
        edge.to_parquet(output_path)
        return ('success', speed_id)
    except Exception:
        print(f"Error processing odid {speed_id}:\n{traceback.format_exc()}")
        return ('error', speed_id if 'speed_id' in locals() else 'unknown')


def process_all_dfs(df_list):
    fails, errors = [], []
    #with ProcessPoolExecutor(max_workers=max_workers) as executor:
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_single_df, df): df for df in df_list}

        for future in tqdm(as_completed(futures), total=len(futures), desc="Processing DataFrames"):
            status, speed_id = future.result()
            if status == 'fail':
                fails.append(speed_id)
            elif status == 'error':
                errors.append(speed_id)

    return fails, errors

failed, errors = process_all_dfs(speed_onEdges_gdf_validOD_wgs_filtered_l)
print(f"Failed: {failed}")
print(f"Errors: {errors}") # started running 12:35pm 13 Aug

#%% running without multiprocessing - works
for df in speed_onEdges_gdf_validOD_wgs_filtered_l[:2]:
    try:
        status, speed_id = process_single_df(df)
        print(f"{status} - {speed_id}")
    except Exception as e:
        print(f"Error: {e}")










#%% link speed data from trajectory points to the roadnetwork
#%% load auckland roadnetwork with speed limit attributes
akl_speedlimits = gpd.read_file('D:/paper2/Data/extraData/akl_speedlimits/Speed_Limits.geojson')
print(akl_speedlimits.crs)

suburbs = gpd.read_file('D:/paper2/Data/extraData/suburbs/nz-suburbs-and-localities.shp')
suburbs = suburbs[suburbs['name']=='Ranui']
print(suburbs.crs) # 2193

# clip to Ranui
akl_speedlimits.to_crs(2193, inplace=True)
print(akl_speedlimits.crs)

akl_speedlimits = gpd.clip(akl_speedlimits, suburbs)
akl_speedlimits.explore() # only main roads?

#%% aim: get road segmemnt id for each point

# --> one row per point, each point has a road segment id assigned
# this allows to calculate the median speed on a road segment
# either by user or based on all users
# big question: should the median speed be calculated based on any speed present on the road
# or based on the speed between the first and the last point on a road segment


#%% how best to add all speed info to the road segments?
#  List or dictionary with points and their speeds on road segment. On top of median/mean/avergae speed per segment ??