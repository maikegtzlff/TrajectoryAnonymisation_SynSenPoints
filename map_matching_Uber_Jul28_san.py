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

gps = pd.read_csv('t_Ranui_cloaked_20190102_1cad5c5545a7e3e59f3082127b3151ff78d6c6b4.csv')
tid = gps.tid.unique()[0]
print(tid)

gps_cleaned = gps.dropna(axis=1)  #removing columns with NA

print(f'NUMBER OF POINTS TO BE MAP MATCHED: {len(gps_cleaned)}')
gps_cleaned = gps_cleaned.rename(columns={'lng_4326': 'LONGITUDE',
                          'lat_4326': 'LATITUDE'})

coordinates_gps = gps_cleaned[["LONGITUDE","LATITUDE"]].apply(tuple, axis=1)

#coordinates_gps = gps_cleaned.apply(tuple, axis=1)
#gps_track = coordinates_gps.to_dict()
# Create a dictionary for the single track with the coordinates
gps_track_dict = {
    "track_id": {
        "filter_xy_tuple":list(coordinates_gps),
        # keep point_id
        "point_id": list(gps_cleaned["point_id"])
    }
}

#print(gps_track_dict)  # This is the format you need to pass to MapMatchTracks


#%% clean data further, remove consecutive duplicate points and -9999
print("Original:", len(gps_track_dict["track_id"]["filter_xy_tuple"]))

def clean_track_dict(track_dict, threshold=1e-8):
    def remove_consecutive_duplicates(points, ids):
        cleaned_points = []
        cleaned_ids = []
        prev = None
        for pt, pid in zip(points, ids):
            if not (isinstance(pt, (list, tuple)) and len(pt) == 2):
                continue
            if (
                prev is None
                or abs(pt[0] - prev[0]) > threshold
                or abs(pt[1] - prev[1]) > threshold
            ):
                cleaned_points.append(pt)
                cleaned_ids.append(pid)
            prev = pt
        return cleaned_points, cleaned_ids

    new_dict = {}
    for track_id, content in track_dict.items():
        coords = content.get("filter_xy_tuple", [])
        ids = content.get("point_id", list(range(len(coords))))  # fallback
        cleaned_coords, cleaned_ids = remove_consecutive_duplicates(coords, ids)
        new_dict[track_id] = {
            "filter_xy_tuple": cleaned_coords,
            "point_id": cleaned_ids
        }

    return new_dict


gps_track_dict = clean_track_dict(gps_track_dict)

print("Cleaned: ", len(gps_track_dict["track_id"]["filter_xy_tuple"]))
#print(gps_track_dict)

#%%
def is_valid_coord(coord):
    return isinstance(coord, (list, tuple)) and len(coord) == 2 and all(isinstance(x, (int, float)) for x in coord)

#%%
# Open Source Routing Machine Map Matcher
#   -calls local OSRM server match API
#   -converts track geometry to query format
#   -local server must be running for this to function
def MapMatcher(track:dict, xy_col:str='filter_xy_tuple', host:str='http://127.0.0.1:5000', 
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
        #print("DEBUGGING")
        #print("OSRM response:", query_result)
        if 'tracepoints' not in query_result:
            raise ValueError(f"OSRM response missing 'tracepoints': {query_result}")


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
    #config_suffix = f'?annotations=nodes&steps={steps_str}&geometries={geometries}&overview=full'
    #config_suffix = f'?annotations=distance,names&steps={steps_str}&geometries={geometries}&overview=full'
    config_suffix = f'?annotations=distance,speed,nodes&steps={steps_str}&geometries=geojson&overview=full'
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
    
# Call the MapMatchTracks function with the single track
matched_tracks = MapMatchTracks(
    tracks=gps_track_dict,        # The dictionary with the single track
    radius_m=50,          # Match radius in meters
    debug=True,          # Enable debug mode for detailed output
    nomatch_val=-9999,   # Value for unmatched points
    out_prefix="match_", # Prefix for output keys
    in_prefix="filter_"  # Prefix for input keys
)
# %%
# Print the matched track results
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
original_point_ids = gps_track_dict["track_id"]["point_id"]

# You can access the tuples and store them with full precision in the dictionary
#print('DEBUGGING coordinates_raw_matched')
#print(type(coordinates_raw_matched))
#print('trying to do coord[0] where coord is an integer, not a tuple or list.')
#print(coordinates_raw_matched)
# list contains mostly tuples (longitude, latitude), but has two integer values -9999, -9999
#matched_tracks_dict = {"match_xy_tuple": [(float(coord[0]), float(coord[1])) for coord in coordinates_raw_matched]} # WORKS FOR CYCLING NOT FOR UBER

# instead skip invalid coordinates
invalid_coords = [coord for coord in coordinates_raw_matched if not (isinstance(coord, (list, tuple)) and len(coord) == 2)]
if invalid_coords:
    print(f"Found {len(invalid_coords)} invalid coords:")
    for coord in invalid_coords:
        print(f" - {coord}") # (174.607505, -36.870063) all the same coordinate pairs, 26 times

#matched_tracks_dict = {"match_xy_tuple": [
#    (float(coord[0]), float(coord[1])) 
#    for coord in coordinates_raw_matched
#    if isinstance(coord, (list, tuple)) and len(coord) == 2
#]}

# clean the existing field, do not overwrite the full dict
#Clean: convert only valid tuples, keep invalid as-is
cleaned_match_xy = []
for coord in coordinates_raw_matched:
    if isinstance(coord, (list, tuple)) and len(coord) == 2:
        cleaned_match_xy.append((float(coord[0]), float(coord[1])))
    else:
        cleaned_match_xy.append((-9999.0, -9999.0))  # or use None if you prefer

# Replace just the field, keep the rest of the structure intact
# Replace the field while keeping full alignment
matched_tracks[0]["track_id"]["match_xy_tuple"] = cleaned_match_xy
matched_tracks[0]["track_id"]["point_id"] = original_point_ids  # Keep full lis

# Reassign if needed
matched_tracks_dict = matched_tracks[0]["track_id"]
#matched_tracks_dict["point_id"] = gps_track_dict["track_id"]["point_id"]

# Step 1: Extract raw matched coordinates and point IDs
match_xy_tuple_raw = matched_tracks_dict["match_xy_tuple"]
point_ids_raw = matched_tracks_dict["point_id"]

# Step 2: Clean and normalize match_xy_tuple, replacing invalid points with placeholders
cleaned_match_xy = []
for coord in match_xy_tuple_raw:
    if isinstance(coord, (list, tuple)) and len(coord) == 2 and all(isinstance(c, (int, float)) for c in coord):
        cleaned_match_xy.append((float(coord[0]), float(coord[1])))
    else:
        cleaned_match_xy.append((-9999.0, -9999.0))  # Placeholder for invalid points

# Step 3: Keep full lists with placeholders, so lengths match original
matched_tracks_dict["match_xy_tuple"] = cleaned_match_xy
matched_tracks_dict["point_id"] = point_ids_raw  # unchanged

# Optional: create an 'is_matched' boolean list flag
matched_tracks_dict["is_matched"] = [
    coord != (-9999.0, -9999.0) for coord in cleaned_match_xy
]

# Assert lengths still match
assert len(matched_tracks_dict["point_id"]) == len(matched_tracks_dict["match_xy_tuple"])


#%% add attributes
matched_tracks_dict['tid'] = tid # adding tid - not stored in pickle


# %%
import csv
from decimal import Decimal, getcontext

# Set the precision to 50 decimal places
getcontext().prec = 50

# Example coordinates to store


# Extract the coordinates and convert to Decimal
#match_xy_tuple = track_id['match_xy_tuple']
#debugging
#match_xy_tuple = [
#    coord for coord in match_xy_tuple
#    if isinstance(coord, (list, tuple)) and len(coord) == 2]
#match_xy_tuple_decimal = [(Decimal(coord[0]), Decimal(coord[1])) for coord in match_xy_tuple]
match_xy_tuple = [coord for coord in match_xy_tuple if is_valid_coord(coord)]
match_xy_tuple_decimal = [(Decimal(coord[0]), Decimal(coord[1])) for coord in match_xy_tuple]

# Prepare the data for export with 50 decimal places
formatted_data = [(f"{coord[0]:.100f}", f"{coord[1]:.100f}") for coord in match_xy_tuple_decimal]





#%% export data
base_path = '/home/ubuntu'

#%% Specify the CSV file path
csv_file_path = f'{base_path}/match_xy_tuple_UberRanui_{tid}.csv' # lat and lng column olny

# Write the data to CSV
with open(csv_file_path, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(['Longitude', 'Latitude'])  # Column headers
    writer.writerows(formatted_data) 

print(f"Data has been exported to {csv_file_path}")



#%%
gdf = pd.DataFrame(matched_tracks_dict["match_xy_tuple"], columns=["matched_longitude", "matched_latitude"])
gdf["point_id"] = matched_tracks_dict["point_id"]
gdf["is_matched"] = matched_tracks_dict["is_matched"]
gdf['tid'] = tid

gdf_filter = pd.DataFrame(matched_tracks_dict["filter_xy_tuple"], columns=["original_longitude", "original_latitude"])
gdf_filter["point_id"] = matched_tracks_dict["point_id"]
gdf_filter['tid'] = tid

gdf.to_csv(f'{base_path}/mapmatched_match_xy_UberRanui_{tid}.csv', index=False)
gdf_filter.to_csv(f'{base_path}/mapmatched_filter_xy_UberRanui_{tid}.csv', index=False)

print(f"{tid}: gdf and gdf_filter created and saved to csv.")

#%%
import geopandas as gpd
from shapely.geometry import Point

# Prepare lists from matched_tracks_dict
matched_coords = matched_tracks_dict["match_xy_tuple"]
filter_coords = matched_tracks_dict["filter_xy_tuple"]
point_ids = matched_tracks_dict["point_id"]
is_matched_flags = matched_tracks_dict.get("is_matched", [True]*len(point_ids))  # fallback if missing
tid = matched_tracks_dict.get("tid", None)

# Create GeoDataFrame rows with matched point geometry and all attributes
rows = []
for i in range(len(point_ids)):
    matched_coord = matched_coords[i] if i < len(matched_coords) else (-9999.0, -9999.0)
    filter_coord = filter_coords[i] if i < len(filter_coords) else (-9999.0, -9999.0)
    pid = point_ids[i]
    matched_flag = is_matched_flags[i] if i < len(is_matched_flags) else False

    # Geometry column for matched points (use Point or None if invalid)
    geometry = Point(matched_coord) if matched_flag else None

    rows.append({
        "point_id": pid,
        "matched_longitude": matched_coord[0],
        "matched_latitude": matched_coord[1],
        "original_longitude": filter_coord[0],
        "original_latitude": filter_coord[1],
        "is_matched": matched_flag,
        "tid": tid,
        "geometry": geometry
    })

gdf_all = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")

# Save to GeoPackage or CSV (GeoPackage keeps geometry, CSV does not)
gdf_all.to_file(f"{base_path}/mapmatched_all_UberRanui_{tid}.gpkg", layer="matched_points", driver="GPKG")

# Optionally export CSV without geometry
gdf_all.drop(columns="geometry").to_csv(f"{base_path}/mapmatched_all_UberRanui_{tid}.csv", index=False)

print(f"{tid}: gdf_all created and saved to GeoPackage and CSV.")



# %% Exporting the dictionary so it can be used for segmentation
import pickle
with open(f'{base_path}/dict_mapmatched_UberRanui_{tid}', 'wb') as file:
    pickle.dump(matched_tracks_dict, file)

print(f"{tid}: pickl created and saved to file.")






