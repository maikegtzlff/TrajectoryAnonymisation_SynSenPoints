#%%
import requests
from shapely.geometry import Point
import copy
import time
import os
import geopandas as gpd
import csv


#%%
'''
sudo docker run -t -i -p 5000:5000 -v "/Users/kad/osrm-docker:/data" osrm/osrm-backend osrm-routed --algorithm mld /data/new-zealand-latest.osrm --max-matching-size 20000
'''


#%%
import pandas as pd

#gps = pd.read_csv('/Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie/All_steps/Maike/mgat-Uoa_kroad_Ponsonby_Uoa_26-01-2024-gps_1.csv')
#gps = pd.read_parquet('//Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/Data/output/cloaked/onetid/u_c_i_test_tid.parquet')
#gps = pd.read_csv('//Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/Data/output/cloaked/onetid/u_c_i_test_tid.csv')
gps = pd.read_csv('u_c_i_test_tid.csv')  # If the script is in the same folder


gps_cleaned = gps.dropna(axis=1)  #removing columns with NA
#gps_cleaned.head()

#%%
gps_cleaned = gps_cleaned.rename(columns={'lng_4326': 'LONGITUDE',
                          'lat_4326': 'LATITUDE'})
coordinates_gps = gps_cleaned[["LONGITUDE","LATITUDE"]].apply(tuple, axis=1)
#coordinates_gps = gps_cleaned.apply(tuple, axis=1)
#gps_track = coordinates_gps.to_dict()
# Create a dictionary for the single track with the coordinates
gps_track_dict = {
    "track_id": {
        "filter_xy_tuple":list(coordinates_gps)
    }
}

#print(gps_track_dict)  # This is the format you need to pass to MapMatchTracks

#%%

# Open Source Routing Machine Map Matcher
#   -calls local OSRM server match API
#   -converts track geometry to query format
#   -local server must be running for this to function
def MapMatcher(track:dict, xy_col:str='filter_xy_tuple', host:str='http://127.0.0.1:5000',#'http://127.0.0.1:5001',  
                invalid_value:any=-9999, debug:bool=False, config_suffix:str='', 
                radius_m:int=5, out_prefix:str='match_', debug_mode:str='full'):
    geom_string = ''
    radius_string = '&radiuses='

    # format x and y into string for query
    #   can probably do this in one line
    count = 1
    for x, y in track[xy_col]:
        # final substring in sequence has no semicolon 
        if count == len(track[xy_col]):
            geom_string += f'{x},{y}{config_suffix}{radius_string}'
        else:
            geom_string += f'{x},{y};'
            radius_string += str(radius_m) + ';'
        count += 1

    # format query
    #query = f'{host}/match/v1/bike/{geom_string}'
    query = f'{host}/match/v1/car/{geom_string}'

    if debug and debug_mode == 'full':
        print('Executing query: ', query)
    start_time = time.time()

    # execute request
    try:
        query_result = requests.get(query).json()

        match_points = query_result['tracepoints']
        matches = {
            f'{out_prefix}xy_tuple': [],
            f'{out_prefix}geometry': [],
            f'{out_prefix}roadname': [],
            f'{out_prefix}distance': []
        }

        nomatch_count = 0

        for point in match_points:
            try:
                # point keys, alternatives_count, waypoint_index, matchings_index, location, name, distance, hint
                x, y = point['location'][0], point['location'][1] # do I need to write this twice
                matches[f'{out_prefix}xy_tuple'].append((x, y))
                matches[f'{out_prefix}roadname'].append(point['name'])
                matches[f'{out_prefix}distance'].append(point['distance'])
                matches[f'{out_prefix}geometry'].append(Point(x, y))
                
            except Exception as e:
                nomatch_count += 1

                # could loop this, but not much advantage given I don't want to loop above
                matches[f'{out_prefix}xy_tuple'].append(invalid_value)
                matches[f'{out_prefix}geometry'].append(invalid_value)
                matches[f'{out_prefix}roadname'].append(invalid_value)
                matches[f'{out_prefix}distance'].append(invalid_value)
        if debug:
            total_time = round(time.time() - start_time, 1)
            points_per_second = round(len(match_points) / total_time, 1)
            # what is going on with this f string? am I missing something? for the life of me can't figure out why im getting a syntax error
            # print(f'matched {len(match_points)} of {track['xy_tuple']} source points')
            print(f'Matched {str(len(match_points) - nomatch_count)} of {str(len(match_points))} source '
                    f'points ({str(nomatch_count)} invalid points) in {str(total_time)}s '
                    f'({str(points_per_second)} points per second)')

            debug_data = {
                'query_result': query_result,
                'total_time': total_time, 
                'points_per_second': points_per_second,
                'total_points': len(match_points),
                'invalid_points': nomatch_count
            }
            return matches, debug_data
    
        else:
            return matches
    except:
        raise ConnectionError('Request failed. Is the docker image running?')


# Map Match Tracks
# runs MapMatcher on the track dictionary
# debug mode needs work
def MapMatchTracks(tracks:dict, radius_m:int=5, annotations:bool=True, steps:bool=False, 
                    geometries:str='geojson', debug:bool=False, nomatch_val:any=-9999, 
                    remove_invalids:bool=False, out_prefix:str='match_', in_prefix:str='filter_',
                    debug_mode:str='full'):

    w_tracks = copy.deepcopy(tracks)

    # build suffix for osrm (convert parameters to the syntax osrm requires)
    steps_str = 'true' if steps else 'false'
    config_suffix = f'?annotations=nodes&steps={steps_str}&geometries={geometries}&overview=full'
    xy_col = f'{in_prefix}xy_tuple'

    # match each track
    for name, track in w_tracks.items():
        if debug:
            print(f'Map matching track: "{name}"')
            match_results, debug_data = MapMatcher(track, radius_m=radius_m, invalid_value=nomatch_val,
                                                     debug=True, config_suffix=config_suffix, out_prefix=out_prefix,
                                                     xy_col=xy_col, debug_mode=debug_mode)
        else:
            match_results = MapMatcher(track, radius_m=radius_m, invalid_value=nomatch_val, debug=False, 
                                        config_suffix=config_suffix, out_prefix=out_prefix, xy_col=xy_col)

        track[f'{out_prefix}xy_tuple'] = match_results[f'{out_prefix}xy_tuple'].copy()
        track[f'{out_prefix}geometry'] = match_results[f'{out_prefix}geometry'].copy()
        track[f'{out_prefix}roadname'] = match_results[f'{out_prefix}roadname'].copy()
        track[f'{out_prefix}distance'] = match_results[f'{out_prefix}distance'].copy()

        # remove values that could not be matched
        if remove_invalids:
            track[f'{out_prefix}datetime'] = (track[f'{in_prefix}datetime']).copy()

            invalid_indices = [index for index, value in enumerate(track[f'{out_prefix}xy_tuple']) if value == nomatch_val]

            for i in sorted(invalid_indices, reverse=True):
                # this assumes index is accurate 
                del track[f'{out_prefix}datetime'][i]
                del track[f'{out_prefix}xy_tuple'][i]
                del track[f'{out_prefix}geometry'][i]
                del track[f'{out_prefix}roadname'][i]
                del track[f'{out_prefix}distance'][i]
    
    if debug:
        return w_tracks, debug_data
    else:
        return w_tracks
    
#%% Call the MapMatchTracks function with the single track
#%%time
matched_tracks = MapMatchTracks(
    tracks=gps_track_dict,        # The dictionary with the single track
    radius_m=50,          # Match radius in meters
    debug=True,          # Enable debug mode for detailed output
    nomatch_val=-9999,   # Value for unmatched points
    out_prefix="match_", # Prefix for output keys
    in_prefix="filter_"  # Prefix for input keys
)
# 20 seconds on mac

# %% Print the matched track results
#print(matched_tracks)
# %%
#print(repr(matched_tracks))


# %% Creating a dictionary of the results
# Extract track_id and its associated data
matched_tracks_dict = matched_tracks[0] #All data: This is what will be used later
track_id = matched_tracks_dict['track_id'] 
filter_xy_tuple = track_id['filter_xy_tuple'] 
match_xy_tuple = track_id['match_xy_tuple']

# %%
# Convert filter_xy_tuple to dictionary
filter_xy_dict = {f"filter_point{i+1}": coord for i, coord in enumerate(filter_xy_tuple)}

# Convert match_xy_tuple to dictionary
match_xy_dict = {f"match_point{i+1}": coord for i, coord in enumerate(match_xy_tuple)}

#print("Filter Coordinates Dictionary:")
#print(filter_xy_dict)

#print("\nMatch Coordinates Dictionary:")
#print(match_xy_dict)
# %%
# Function to count decimal places
def count_decimal_places(num):
    # Convert the number to a string
    num_str = f"{num:.50f}".rstrip('0')  # Ensure trailing zeros are removed
    if '.' in num_str:
        return len(num_str.split('.')[1])  # Count characters after the decimal point
    return 0  # If no decimal point, return 0



# Extract filter_xy_tuple
coordinates_extracted = matched_tracks[0]["track_id"]["filter_xy_tuple"]

# Count decimal places for each number in the tuples
decimal_places = [
    [count_decimal_places(coord) for coord in coordinate_pair]
    for coordinate_pair in coordinates_extracted
]

#print("Decimal places in the tuples:", decimal_places)


# %%
# Example matched_tracks structure with tuple of coordinates

# If you want to confirm the precision, let's print the tuple:
coordinates_raw_matched = matched_tracks[0]["track_id"]["match_xy_tuple"]


#%% debugging
#print(type(coordinates_raw_matched))
#print(coordinates_raw_matched[:5])

for i, coord in enumerate(coordinates_raw_matched):
    if isinstance(coord, int):
        print(f"Found int at index {i}: {coord}") #-999 values


#%%
import csv
from decimal import Decimal, getcontext

# Set the precision to 50 decimal places
getcontext().prec = 50

# Example coordinates to store



# Extract the coordinates and convert to Decimal
match_xy_tuple = track_id['match_xy_tuple']
# match_xy_tuple_decimal = [(Decimal(coord[0]), Decimal(coord[1])) for coord in match_xy_tuple]
# debuggint: filter out any entries that are not coordinate tuples or contain -9999
cleaned_match_xy_tuple = [
    coord for coord in match_xy_tuple
    if isinstance(coord, (tuple, list)) and len(coord) == 2 and all(c != -9999 for c in coord)
]
# Convert to Decimal now that invalid coords are removed
match_xy_tuple_decimal = [
    (Decimal(coord[0]), Decimal(coord[1]))
    for coord in cleaned_match_xy_tuple]

# Prepare the data for export with 50 decimal places
formatted_data = [(f"{coord[0]:.100f}", f"{coord[1]:.100f}") for coord in match_xy_tuple_decimal]

#%% Specify the CSV file path
#csv_file_path = '/Users/kad/Desktop/cyclists/Kimberley/segmentation/troubleshoot/50_dp/match_xy_tuple_r50_tamaki.csv'
# csv_file_path = '/Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie/output_Maike/onetid.csv'
csv_file_path = '/home/ubuntu/ubuntu_onetid.csv'

# Write the data to CSV
with open(csv_file_path, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(['Longitude', 'Latitude'])  # Column headers
    writer.writerows(formatted_data)

print(f"Data has been exported to {csv_file_path}")



#%%
#gdf = pd.DataFrame(match_xy_tuple) # not a gdf! just a df
gdf = pd.DataFrame(cleaned_match_xy_tuple)
gdf.rename(columns = {0:'matched_longitude', 1:'matched_latitude'}, inplace = True)
gdf_filter = pd.DataFrame.from_dict(filter_xy_tuple)
gdf_filter.rename(columns = {0:'original_longitude', 1:'original_latitude'}, inplace = True)
gdf_all = pd.DataFrame.from_dict(matched_tracks_dict) # Exporting all the data (follow this one)


coordinates = gdf.join(gdf_filter, how = 'outer')
#%%
#gdf.to_csv('/Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie/output_Maike/onetid_mapmatched_match_xy.csv')
#gdf_filter.to_csv('/Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie/output_Maike/onetid_mapmatched_filter_xy.csv')
#gdf_all.to_csv('/Volumes/ressci202400127-anonymisationdata/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie/output_Maike/onetid_mapmatched_gdf.csv') #CSV with all data: this one is used for the segmentation code

gdf.to_csv('/home/ubuntu/ubuntu_onetid_mapmatched_match_xy.csv')
gdf_filter.to_csv('/home/ubuntu/ubuntu_onetid_mapmatched_filter_xy.csv')
gdf_all.to_csv('//home/ubuntu/ubuntu_onetid_mapmatched_gdf.csv') #CSV with all data: this one is used for the segmentation code

# later download
#scp username@<VM-IP>:/home/username/output_matched_xy.csv /path/to/local/folder/


# %% Exporting the dictionary so it can be used for segmentation
import pickle
#with open('/Users/kad/Desktop/cyclists/Kimberley/segmentation/troubleshoot/ngapipi_mapmatched_r50', 'wb') as file:
#   pickle.dump(matched_tracks_dict, file)

with open('/home/ubuntu/ubuntu_onetid_ngapipi_mapmatched_r50.pkl', 'wb') as file:
    pickle.dump(matched_tracks_dict, file)





#%%
#gdf_all.head() # match distance, filter_xy_tuple, match_xy_tuple, match_geometry


# %%

#import geopandas as gpd
#from shapely.geometry import Point

# Original points (before matching)
#gdf_orig = gpd.GeoDataFrame(
#    geometry=[Point(xy) for xy in track_id["filter_xy_tuple"]],
#    crs="EPSG:4326"
#)

#%%Matched points (after map matching)
#gdf_match = gpd.GeoDataFrame(
#    geometry=track_id["match_geometry"],  # already Point geometries
#    crs="EPSG:4326"
#)
#from shapely.geometry import Point

# Clean the geometry list to keep only valid geometry objects (Points)
#valid_geometries = [
#    geom for geom in track_id["match_geometry"]
#    if geom is not None and geom != -9999
#]

#gdf_match = gpd.GeoDataFrame(
#    geometry=valid_geometries,
#    crs="EPSG:4326"
#)





#%%
#m = gdf_orig.explore(tiles="CartoDB positron", color="blue")#, marker_kwds={"radius": 5})
#gdf_match.explore(m=m, color="red")#, marker_kwds={"radius": 5})