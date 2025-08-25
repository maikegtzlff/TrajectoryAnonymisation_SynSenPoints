#%% prep extra data
# look at reshaped TomTom data
TomTom_speedsedges_final_mps.head(10)

#%%
akl_speedlimits_matched_final_final.head()
# speed info AT_ns_speed_limit_float_mps
# osmid
# no hour_origin because the speed limit applies to all hours
#%% reduce df to make it easier
akl_speedlimits_matched_mps = akl_speedlimits_matched_final_final[["osmid", "AT_ns_speed_limit_float_mps"]].copy()
akl_speedlimits_matched_mps.head()

#%% for both df: rename the speed column to match trajectorz data
fill_Ranui_sen_sroute_dfs_l[0].head()
# osmid of shortest_path_id_od, Linestrign geometry
# orgin and destination_point_id_t
# hour_origin, uid

#%% median speeds by user
print(median_speed_osmid.dtypes)
median_speed_osmid.head()
# osmid, hour_origin, uid
# either
# median_speed_osmid
# OR
# median_speed_osmid (1st fall back option for speed info

#%%
print(median_speed_all.dtypes) #osmid is an object
median_speed_all.head()

#%% rename all speed columns
median_speed_u_osmid = median_speed_osmid[["osmid", "uid", "hour_origin", "u_n_obs", "u_median_speed_ms_onOSMID"]]
median_speed_u_osmid = median_speed_u_osmid.rename(columns={'u_median_speed_ms_onOSMID': 'speed_mps'})
median_speed_u_osmid["source"] = "user"
print(median_speed_u_osmid.osmid.dtypes)

median_speed_all_osmid = median_speed_all[["osmid", "hour_origin", "alln_obs", "all_median_speed_ms_onOSMID"]].copy()
median_speed_all_osmid = median_speed_all_osmid.rename(columns={'all_median_speed_ms_onOSMID': 'speed_mps'})
median_speed_all_osmid['osmid'] = median_speed_all_osmid['osmid'].astype('int64')
median_speed_all_osmid["source"] = "other users"

print(median_speed_all_osmid.osmid.dtypes)

TomTom_speedsedges_final_mps = TomTom_speedsedges_final_mps.rename(columns={'TomTom_speed_mps': 'speed_mps'})
TomTom_speedsedges_final_mps["source"] = "TomTom"

print(TomTom_speedsedges_final_mps.osmid.dtypes)

akl_speedlimits_matched_mps = akl_speedlimits_matched_mps.rename(columns={'AT_ns_speed_limit_float_mps': 'speed_mps'})
akl_speedlimits_matched_mps['osmid'] = akl_speedlimits_matched_mps['osmid'].astype('int64')
akl_speedlimits_matched_mps["source"] = "AT"
print(akl_speedlimits_matched_mps.osmid.dtypes)

#%%
###########
'''
two scenarios
(a) fill trajectory gaps
--> df: fill_Ranui_sen_shortestroute_timestamp
(b) split trajectory into two
--> df: split_tid_Ranui_sen_shortestroute_timestamp
'''
# speed data
print("median_speed_u_osmid:", median_speed_u_osmid.columns)
print("median_speed_all_osmid:", median_speed_all_osmid.columns)
print("TomTom_speedsedges_final_mps:", TomTom_speedsedges_final_mps.columns)
print("akl_speedlimits_matched_mps:", akl_speedlimits_matched_mps.columns)


###########

#%% look at input shortest route: are they all line string geometry
from shapely.geometry import LineString

# assume your list of GeoDataFrames is called gdf_list
for i, gdf in enumerate(fill_Ranui_sen_sroute_dfs_l):
    if not gdf.geometry.apply(lambda geom: isinstance(geom, LineString)).all():
        print(f"Not all geometries are LineString in GeoDataFrame at index {i}")
# all LineString, good

#%% generating synthetic points on each shortest path, 1 sec interval
from shapely.geometry import Point
import random
import pandas as pd
import numpy as np


osmid_nospeed = []
df_speed_l = []

# time interval for synthetic data
syn_sinterval = 1

# fraction for downsampling
frac_min=0.1
frac_max=0.2

# list for downsampled synthetic points
d_syn_points_gdf_l = []

for df in fill_Ranui_sen_sroute_dfs_l:
    # reset dfs
    speed_info_onOsmid_final = None
    speed_info_onOsmid_unh = None
    speed_info_onOsmid_au = None
    speed_info_onOsmid_TomTom = None
    speed_info_onOsmid_AT = None

    # parameters needed to calculate median speed
    uid = df['uid'].unique()[0] # because there is only one
    speed_hour = df.hour_origin.unique()[0]
    spid = df.shortest_path_id_od.unique()[0]
    #print(f'processing {spid}')

    # pick random osmid from 'chained osmids'
    df["osmid"] = df["osmid_raw"].apply(pick_random_osmid)
    #print("osmid of shortest path stored as", df.osmid.dtypes)

    # store osmids to attach speed attribute to
    osmids = df.osmid.unique() # this is a list because multiple edges make up one shortest path
    #print("osmids needing speed attribute", osmids)



    # (1) get speed data for this user at this time of day
    speed_info_onOsmid_uh = median_speed_u_osmid[
        (median_speed_u_osmid['uid'] == uid) &
        (median_speed_u_osmid['hour_origin'] == speed_hour) &
        (median_speed_u_osmid['osmid'].isin(osmids)) # osmids that belong to one shortest_path_od_id
    ].copy()
    # is there speed data on all osmids?
    missing_osmids = df.loc[~df['osmid'].isin(speed_info_onOsmid_uh['osmid']), 'osmid'].unique()
    #print("missing osmids for exact hour:", missing_osmids)

    # final speed df
    speed_info_onOsmid_final = speed_info_onOsmid_uh.copy()

    # (2) look at the hour before or after 
    if missing_osmids.size > 0:
        #print("did not find exact matches, looking for hour befre/after")
        # wrap hours around midnight using modulo 24
        tolerance_hours = [(speed_hour - 1) % 24, (speed_hour + 1) % 24] # handling of midnight hours

        speed_info_onOsmid_unh = median_speed_u_osmid[
            (median_speed_u_osmid['uid'] == uid) &
            (median_speed_u_osmid['hour_origin'].isin(tolerance_hours)) &
            (median_speed_u_osmid['osmid'].isin(missing_osmids))
        ].copy()
        # only want one speed per osmid, if there is speed in the hour before and after: drop duplicate osmid
        speed_info_onOsmid_unh = speed_info_onOsmid_unh.drop_duplicates(subset='osmid')

        # attach to final speed df
        if speed_info_onOsmid_unh is not None and not speed_info_onOsmid_unh.empty:
            speed_info_onOsmid_final = pd.concat([speed_info_onOsmid_final, speed_info_onOsmid_unh], ignore_index=True)


        # now: are there still osmids missing?
        osmids_unh = set(speed_info_onOsmid_unh['osmid'].unique())
        missing_osmids_2 = [o for o in missing_osmids if o not in osmids_unh]
        if missing_osmids_2:
            #print("Missing osmids after looking at nearest hour:", missing_osmids_2)
            # (3) look at data from other users 
            # filter rows matching exact hour or tolerance hours
            speed_info_onOsmid_au = median_speed_all_osmid[
                (median_speed_all_osmid['hour_origin'].isin([speed_hour] + tolerance_hours)) &
                (median_speed_all_osmid['osmid'].isin(missing_osmids_2))
            ].copy()  

            # priotise exact speed_hour matches before dropping duplicates
            speed_info_onOsmid_au['exact_hour_match'] = speed_info_onOsmid_au['hour_origin'] == speed_hour
            speed_info_onOsmid_au = speed_info_onOsmid_au.sort_values(
                by='exact_hour_match', ascending=False
            )
            speed_info_onOsmid_au = speed_info_onOsmid_au.drop_duplicates(subset='osmid', keep='first')
            speed_info_onOsmid_au = speed_info_onOsmid_au.drop(columns='exact_hour_match')


            # attach to final speed df
            if speed_info_onOsmid_au is not None and not speed_info_onOsmid_au.empty:
                    speed_info_onOsmid_final = pd.concat([speed_info_onOsmid_final, speed_info_onOsmid_au], ignore_index=True)



            # (4) have all osmids been assigned a speed?
            osmids_oa = set(speed_info_onOsmid_au['osmid'].unique())
            missing_osmids_3 = [o for o in missing_osmids_2 if o not in osmids_oa]
            if missing_osmids_3:
                #print(spid)
                #print("must look at TomTom speed info for", missing_osmids_3)
 
                # look at TomTom_speedsedges_final_mps
                speed_info_onOsmid_TomTom = TomTom_speedsedges_final_mps[
                    (TomTom_speedsedges_final_mps['hour_origin'].isin([speed_hour] + tolerance_hours)) &
                    (TomTom_speedsedges_final_mps['osmid'].isin(missing_osmids_3))
                ].copy()  

                # priotise exact speed_hour matches before dropping duplicates
                speed_info_onOsmid_TomTom['exact_hour_match'] = speed_info_onOsmid_TomTom['hour_origin'] == speed_hour
                speed_info_onOsmid_TomTom = speed_info_onOsmid_TomTom.sort_values(
                    by='exact_hour_match', ascending=False
                )
                speed_info_onOsmid_TomTom = speed_info_onOsmid_TomTom.drop_duplicates(subset='osmid', keep='first')
                speed_info_onOsmid_TomTom = speed_info_onOsmid_TomTom.drop(columns='exact_hour_match')

                # attach to final speed df
                if speed_info_onOsmid_TomTom is not None and not speed_info_onOsmid_TomTom.empty:
                    speed_info_onOsmid_final = pd.concat([speed_info_onOsmid_final, speed_info_onOsmid_TomTom], ignore_index=True)


                # (4) have all osmids been assigned a speed?
                osmids_TomTom = set(speed_info_onOsmid_TomTom['osmid'].unique())
                missing_osmids_4 = [o for o in missing_osmids_3 if o not in osmids_TomTom]
                if missing_osmids_4:
                    #print(spid)
                    #print("must look at AT speed info for", missing_osmids_4) # the same as for TomTom, i.e., no matching TomTom info found
                
                    # look at akl_speedlimits_matched_mps
                    speed_info_onOsmid_AT = akl_speedlimits_matched_mps[
                        (akl_speedlimits_matched_mps['osmid'].isin(missing_osmids_4))
                    ].copy()  

                    # attach speed data if found
                    if speed_info_onOsmid_AT is not None and not speed_info_onOsmid_AT.empty:
                        speed_info_onOsmid_final = pd.concat([speed_info_onOsmid_final, speed_info_onOsmid_AT], ignore_index=True)


                    # (4) have all osmids been assigned a speed?
                    osmids_AT = set(speed_info_onOsmid_AT['osmid'].unique())
                    missing_osmids_5 = [o for o in missing_osmids_4 if o not in osmids_AT]

                    if missing_osmids_5:
                        #print(spid)
                        #print("do not have speed data for", missing_osmids_5)
                        osmid_nospeed.append(missing_osmids_5)


    


    # inner merge to drop segments of shortest path that do not have speed info in any data source
    df_speed = df.merge(speed_info_onOsmid_final, on= 'osmid', how='inner', suffixes=('_shortestPath', '_speed')) 
 


    # df_speed_l.append(df_speed)
    # are there duplicate osmids? and could this be a problem
    # (df_speed_l[0][['uid_shortestPath','osmid', 'speed_mps']].duplicated()).any()
    # returns True
    # but 
    # (df_speed_l[0].duplicated()).any()
    # returns False. - could be becayse if rge t
    # so the whole row is different, but osmid and speed_mps combination is the same for some
    # Column causing discrepancy: u_start_node
    # Column causing discrepancy: v_end_node
    # Column causing discrepancy: length
    # Column causing discrepancy: geometry
    # Column causing discrepancy: odid_id



    # move on for now



    # add synthetic points based on shortest path geometry and speed info
    if ~df_speed.geometry.apply(lambda g: isinstance(g, LineString)).any():
        print("MUST check geometry, not every edge is a  LineString")



    # (c) add synthetic points based on shortest path   
    all_points = []
    all_times_unix = []
    all_times = []
    all_osmids = []
    all_speeds = []

    unix_current_time = df['origin_unix_timestamp'].unique()[0] # calculate timestamp based on origin timestamp
    current_time = 0 # origin timestamp might change, for example if a previous part of the trajectory has been cloaked 
    leftover_distance = 0  # distance carried over from previous segment - for smooth transition between edges (segments)

    for idx, row in df_speed.iterrows():
        line = row.geometry # looking at one lineString aka road segment
        speed_mps_r = row.speed_mps / 3.6
        segment_length = line.length # returns the total distance along the geometry --> crs must be in meters
        spacing = speed_mps_r * syn_sinterval  # distance between points

        # start at leftover_distance + spacing, skip first point if first segment
    

        #distances = list(range(int(spacing - int(leftover_distance)), int(segment_length), int(spacing)))
        # problematic because it truns very small spacing to 0. 0.7 --> 0
        #distances = list(np.arange(spacing - leftover_distance, segment_length, spacing))
        #num_points = int(np.floor((segment_length - max(0, spacing - leftover_distance)) / spacing))
        num_points = max(0, int(np.floor((segment_length - max(0, spacing - leftover_distance)) / spacing))) # num_points cant be negative
        distances = list(np.linspace(max(0, spacing - leftover_distance),
                             max(0, spacing - leftover_distance) + num_points*spacing,
                             num_points, endpoint=False))


        for d in distances:
            all_points.append(line.interpolate(d)) # LINE MUST BE A LINE STRING TO RETURN POINTS WHEN INTERPOLATING
            all_times_unix.append(unix_current_time)
            unix_current_time += syn_sinterval
            all_times.append(current_time)
            current_time += syn_sinterval
            all_osmids.append(row.osmid)
            all_speeds.append(row.speed_mps)
        
        # compute leftover for next segment
        leftover_distance = segment_length - (distances[-1] if distances else 0)

    syn_points_gdf = gpd.GeoDataFrame({
        "geometry": all_points,
        "unix": all_times_unix,
        "time_sec_sinceOrigin": all_times,
        "osmid": all_osmids,
        "speed_kmh": all_speeds
    }, crs=df_speed.crs)


    # must add attributes of these trajectory points
    syn_points_gdf['origin_point_id_t'] = int(df_speed.origin_point_id_t.unique()[0])
    syn_points_gdf['destination_point_id_t'] = int(df_speed.destination_point_id_t.unique()[0])
    syn_points_gdf['tid'] = df_speed.tid.unique()[0]
    # tid info is in orgin_point_id_t
    syn_points_gdf['uid'] = uid
    syn_points_gdf['origin_unix_timestamp'] = df_speed.origin_unix_timestamp.unique()[0]
    syn_points_gdf['destination_unix_timestamp'] = df_speed.destination_unix_timestamp.unique()[0]
    syn_points_gdf['shortest_path_id_od'] = df_speed.shortest_path_id_od.unique()[0] # for completeness

    # check if all geometries are Points
    not_points = ~syn_points_gdf.geometry.apply(lambda g: isinstance(g, Point))
    if not_points.any():
        print("Some geometries are not Points:")
        print(syn_points_gdf[not_points])


    # downsample now
    random_frac = random.uniform(frac_min, frac_max)
    d_syn_points_gdf = syn_points_gdf.sample(frac=random_frac) 
    # want at least one point after downsampling?
    #n_points = max(1, int(len(syn_points_gdf) * random_frac))
    #d_syn_points_gdf = syn_points_gdf.sample(n=n_points)#, random_state=42)  # optional random_state for reproducibility
    if not d_syn_points_gdf.empty:
        # order by unix and add new point_id
        d_syn_points_gdf = d_syn_points_gdf.sort_values(by='unix').reset_index(drop=True)

        origin_id = d_syn_points_gdf['origin_point_id_t'].unique()[0]
        destination_id = d_syn_points_gdf['destination_point_id_t'].unique()[0]
        n_rows = len(d_syn_points_gdf)
        # generate linearly spaced values strictly between origin and destination
        d_syn_points_gdf['syn_point_id'] = np.linspace(origin_id + 0.01, destination_id - 0.01, n_rows)


    d_syn_points_gdf_l.append(d_syn_points_gdf)

    


# state information on osmid with no speed info --> no synthetic points on these edges
missing_osmids_count = sum(len(inner) for inner in osmid_nospeed)
print("number of missing osmids", missing_osmids_count)

#%%
d_syn_points_gdf_all = pd.concat(d_syn_points_gdf_l)

# check if all geometries are Points
not_points = ~d_syn_points_gdf_all.geometry.apply(lambda g: isinstance(g, Point))
if not_points.any():
    print("Some geometries are not Points:")
    print(d_syn_points_gdf_all[not_points])
# ALL POINTS ARE POINTS

# %%
