import pandas as pd
import copy
import time
import requests
from shapely.geometry import Point
import os
import geopandas as gpd
import csv
from decimal import Decimal, getcontext

# Set decimal precision globally
getcontext().prec = 50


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


def is_valid_coord(coord):
    return isinstance(coord, (list, tuple)) and len(coord) == 2 and all(isinstance(x, (int, float)) for x in coord)


def MapMatcher(track: dict, xy_col='filter_xy_tuple', host='http://127.0.0.1:5003',
               invalid_value=-9999, debug=False, config_suffix='',
               radius_m=5, out_prefix='match_', debug_mode='full'):
    geom_string = ''
    radius_string = '&radiuses='

    count = 1
    for x, y in track[xy_col]:
        if count == len(track[xy_col]):
            geom_string += f'{x},{y}{config_suffix}{radius_string}'
        else:
            geom_string += f'{x},{y};'
            radius_string += str(radius_m) + ';'
        count += 1

    query = f'{host}/match/v1/car/{geom_string}'

    if debug and debug_mode == 'full':
        print('Executing query: ', query)
    start_time = time.time()

    try:
        query_result = requests.get(query).json()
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
                x, y = point['location'][0], point['location'][1]
                matches[f'{out_prefix}xy_tuple'].append((x, y))
                matches[f'{out_prefix}roadname'].append(point['name'])
                matches[f'{out_prefix}distance'].append(point['distance'])
                matches[f'{out_prefix}geometry'].append(Point(x, y))

            except Exception:
                nomatch_count += 1
                matches[f'{out_prefix}xy_tuple'].append(invalid_value)
                matches[f'{out_prefix}geometry'].append(invalid_value)
                matches[f'{out_prefix}roadname'].append(invalid_value)
                matches[f'{out_prefix}distance'].append(invalid_value)

        if debug:
            total_time = round(time.time() - start_time, 1)
            points_per_second = round(len(match_points) / total_time, 1)
            print(f'Matched {len(match_points) - nomatch_count} of {len(match_points)} source '
                  f'points ({nomatch_count} invalid points) in {total_time}s '
                  f'({points_per_second} points per second)')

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
    except Exception as e:
        raise ConnectionError(f'Request failed: {e}')


def MapMatchTracks(tracks: dict, radius_m=5, debug=False, nomatch_val=-9999,
                   out_prefix='match_', in_prefix='filter_', debug_mode='full'):
    w_tracks = copy.deepcopy(tracks)

    config_suffix = f'?annotations=distance,speed,nodes&steps=false&geometries=geojson&overview=full'
    xy_col = f'{in_prefix}xy_tuple'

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

    return w_tracks


import geopandas as gpd

def process_single_file(parquet_path, output_folder):
    # Read Parquet into GeoDataFrame
    gdf = gpd.read_parquet(parquet_path)
    tid_subid = gdf.tid_subid.unique()[0]

    gdf = gdf.dropna(axis=1)  # remove empty columns

    coordinates_gps = gdf[["LONGITUDE", "LATITUDE"]].apply(tuple, axis=1)
    gps_track_dict = {
        "track_id": {
            "filter_xy_tuple": list(coordinates_gps),
            "point_id": list(gdf["point_id"])
        }
    }

    # Clean track dict (remove duplicates)
    gps_track_dict = clean_track_dict(gps_track_dict)

    # Map match the track
    matched_tracks = MapMatchTracks(tracks=gps_track_dict, radius_m=50, debug=True)

    matched_tracks_dict = matched_tracks["track_id"]

    # Clean invalid matched points
    cleaned_match_xy = []
    for coord in matched_tracks_dict["match_xy_tuple"]:
        if is_valid_coord(coord):
            cleaned_match_xy.append((float(coord[0]), float(coord[1])))
        else:
            cleaned_match_xy.append((-9999.0, -9999.0))

    matched_tracks_dict["match_xy_tuple"] = cleaned_match_xy
    matched_tracks_dict["point_id"] = gps_track_dict["track_id"]["point_id"]

    matched_tracks_dict["is_matched"] = [coord != (-9999.0, -9999.0) for coord in cleaned_match_xy]

    matched_tracks_dict['tid_subid'] = tid_subid

    # Export CSVs and geopackage
    export_results(matched_tracks_dict, output_folder)


def export_results(matched_tracks_dict, output_folder):
    tid_subid = matched_tracks_dict['tid_subid']

    # Prepare CSV export of matched points with high precision
    match_xy_tuple = [coord for coord in matched_tracks_dict["match_xy_tuple"] if is_valid_coord(coord)]
    match_xy_tuple_decimal = [(Decimal(coord[0]), Decimal(coord[1])) for coord in match_xy_tuple]

    formatted_data = [(f"{coord[0]:.50f}", f"{coord[1]:.50f}") for coord in match_xy_tuple_decimal]

    os.makedirs(output_folder, exist_ok=True)

    # CSV with longitude and latitude only
    csv_file_path = os.path.join(output_folder, f'match_xy_tuple_{tid_subid}.csv')
    with open(csv_file_path, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['Longitude', 'Latitude'])
        writer.writerows(formatted_data)

    # DataFrames for matched and original points
    gdf = pd.DataFrame(matched_tracks_dict["match_xy_tuple"], columns=["matched_longitude", "matched_latitude"])
    gdf["point_id"] = matched_tracks_dict["point_id"]
    gdf["is_matched"] = matched_tracks_dict["is_matched"]
    gdf['tid_subid'] = tid_subid

    gdf_filter = pd.DataFrame(matched_tracks_dict["filter_xy_tuple"], columns=["original_longitude", "original_latitude"])
    gdf_filter["point_id"] = matched_tracks_dict["point_id"]
    gdf_filter['tid_subid'] = tid_subid

    gdf.to_csv(os.path.join(output_folder, f'mapmatched_match_xy_{tid_subid}.csv'), index=False)
    gdf_filter.to_csv(os.path.join(output_folder, f'mapmatched_filter_xy_{tid_subid}.csv'), index=False)

    # Create GeoDataFrame for export with geometry
    import geopandas as gpd
    from shapely.geometry import Point

    rows = []
    for i in range(len(matched_tracks_dict["point_id"])):
        matched_coord = matched_tracks_dict["match_xy_tuple"][i]
        filter_coord = matched_tracks_dict["filter_xy_tuple"][i]
        pid = matched_tracks_dict["point_id"][i]
        matched_flag = matched_tracks_dict["is_matched"][i]

        geometry = Point(matched_coord) if matched_flag else None

        rows.append({
            "point_id": pid,
            "matched_longitude": matched_coord[0],
            "matched_latitude": matched_coord[1],
            "original_longitude": filter_coord[0],
            "original_latitude": filter_coord[1],
            "is_matched": matched_flag,
            "tid_subid": tid_subid,
            "geometry": geometry
        })

    gdf_all = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")

    gdf_all.to_file(os.path.join(output_folder, f'mapmatched_all_{tid_subid}.gpkg'), layer="matched_points", driver="GPKG")
    gdf_all.drop(columns="geometry").to_csv(os.path.join(output_folder, f'mapmatched_all_{tid_subid}.csv'), index=False)

    # Export the dictionary as pickle
    import pickle
    with open(os.path.join(output_folder, f'dict_mapmatched_{tid_subid}.pkl'), 'wb') as file:
        pickle.dump(matched_tracks_dict, file)

    print(f"{tid_subid}: Data exported successfully.")
