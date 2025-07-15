#%% load libraries 
import movingpandas as mpd
mpd.show_versions()
import pandas as pd
import geopandas as gpd
#import folium
import numpy as np
from datetime import date, datetime, timedelta

import p_preprocessing as pping


#%% stop detection in moving pandas
def get_mpd_stop_points(df, stay_lenght_s, stay_diameter_m, n_threads=1, lng='lng', lat='lat',):
    
    # safe handling of df where column names already exist
    cols_to_protect = ['stop_id', 'start_time', 'end_time']
    for col in cols_to_protect:
        if col in df.columns:
            df.rename(columns={col: f"{col}_bckp"}, inplace=True)
        
    # one point representing a stop

    # read data into mpd format
    traj_collection = mpd.TrajectoryCollection(df,'tid', t='datetime', x=lng, y=lat)
    # crs='epsg:4326' default

    # stop detection
    detector = mpd.TrajectoryStopDetector(traj_collection, n_threads=n_threads)

    # stop segments 
    stop_segments_tc = detector.get_stop_segments(min_duration=timedelta(seconds=stay_lenght_s), max_diameter=stay_diameter_m)
 
    # stop segments as lines
    stop_segments_line = stop_segments_tc.to_traj_gdf()
    # stop segments as points  
    stop_segments_pts = stop_segments_tc.to_point_gdf()
    stop_segments_pts.reset_index(drop=False, inplace=True) # to keep datetime of point as column
    stop_segments_pts.rename(columns={'tid': 'stop_id'}, inplace=True)
    stop_segments_pts['stop_id'] = stop_segments_pts['stop_id'].str.extract(r'^(.*?)(?=_\d{4}-\d{2}-\d{2})') # too keep original tid

    # not actually interested in stop segments, instead add stop_id to input df
    stop_segments_pts.drop(columns=[col for col in stop_segments_pts.columns if col not in ['uid', 'point_id', 'stop_id', 'stop_id_debugging', 'start_time', 'end_time']], inplace=True) # only interested in these columns
    df_w_stopids = df.merge(stop_segments_pts, on=['uid', 'point_id'], how='left')

    # stop points
    stop_points = detector.get_stop_points(min_duration=timedelta(seconds=stay_lenght_s), max_diameter=stay_diameter_m)
    # add uid
    stop_points.reset_index(inplace=True)
    stop_points['uid'] = stop_points['traj_id'].str.rsplit('_', n=1).str.get(1) # get uid after _
    # add lat and lng for stop
    stop_points['lng'] = stop_points.geometry.x
    stop_points['lat'] = stop_points.geometry.y
    # must set crs - same as input crs
    stop_points.set_crs(df.crs, inplace=True)

    return(stop_points, stop_segments_line, df_w_stopids)

#%%

