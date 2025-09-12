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
# ALL POINTS ARE POINTS - good

#%% export synthetic points
d_syn_points_gdf_all.to_parquet(r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150\syntraj_forFilling.parquet")

#%% quickly look at raw trajectories for point_lookup and to remove sensitive points
traj_mapmatched = gpd.read_parquet(r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150\Ranui_attributes_all_mapmatched_final_Aug12.parquet/Ranui_attributes_all_mapmatched_final_Aug12.parquet")
print(len(traj_mapmatched)) # 162,677
print(traj_mapmatched.uid.nunique()) # all 5 users
print(traj_mapmatched.columns) # has the sensitive cloaking column, has the point_id_t column
traj_mapmatched.head()
# final_match_geometry is the important column

#%%
print(traj_mapmatched.reason_no_nearest_valid_point_id_t.unique())
traj_mapmatched[["point_id", "point_id_t", "nearest_valid_point_id_t", "reason_no_nearest_valid_point_id_t"]].head()

# no pointid_t_lookup lookup column
# do i need the nearest_valid_point_id_t now?

#%% what does a look up column consists of?
fill_Ranui_sen_sroute_dfs_l[0].head().origin_point_id_t_lookup.unique()
# point_id_t plus tid

#%% add point_id lookups
traj_mapmatched['point_id_t_lookup'] = traj_mapmatched['point_id_t'].astype(str) + '_' + traj_mapmatched['tid'].astype(str)
d_syn_points_gdf_all['point_id_t_lookup'] = d_syn_points_gdf_all['syn_point_id'].astype(str) + '_' + d_syn_points_gdf_all['tid'].astype(str)

#%% do the cloaking, i.e., remove sensitive points
traj_mapmatched_cloaked = traj_mapmatched[traj_mapmatched['cloaking'].isna()].copy()
traj_mapmatched_cloaked.head()

#%% concat sensitive points to raw trajectories
# look at columns first
print(traj_mapmatched_cloaked.columns)
print(d_syn_points_gdf_all.columns)

#%%
traj_mapmatched_cloaked.final_match_geometry.isna().any()
#%%
print(len(traj_mapmatched) - len(traj_mapmatched_cloaked), "sensitive points removed")
# 107,815 points removed because they are classed as sensitive

traj_mapmatched_nonangeom = traj_mapmatched.dropna(subset=["final_match_geometry"])
print(len(traj_mapmatched) - len(traj_mapmatched_nonangeom), "no mapmatched geometry points removed")
# 11,573 points do not have a map-matched geometry


print(len(traj_mapmatched_cloaked))
traj_mapmatched_cloaked_nonangeom = traj_mapmatched_cloaked.dropna(subset=["final_match_geometry"])
print(len(traj_mapmatched_cloaked_nonangeom)) 
print(len(traj_mapmatched_cloaked)-len(traj_mapmatched_cloaked_nonangeom), "non-sensitive points not mapmatched?")
# no difference, the differnece 
# so work with other file? but that one misses columns

#%% only keep important columns
cols_to_keep = ["uid", "unix_timestamp", "tid", "final_match_geometry", "point_id_t_lookup"] 
traj_mapmatched_cloaked_forconcat = traj_mapmatched_cloaked_nonangeom[cols_to_keep].copy()
# rename geometry column to "geometry"
traj_mapmatched_cloaked_forconcat = traj_mapmatched_cloaked_forconcat.rename(
    columns={"final_match_geometry": "geometry"}
)

traj_mapmatched_cloaked_forconcat = gpd.GeoDataFrame(
    traj_mapmatched_cloaked_forconcat,
    geometry="geometry",
    crs=traj_mapmatched_cloaked_nonangeom.crs  # preserve the CRS from the original, 4326
)
traj_mapmatched_cloaked_forconcat.head() 

#%%
cols_to_keep = ["geometry", "point_id_t_lookup", "uid", "tid", "unix", "time_sec_sinceOrigin",  "origin_unix_timestamp", "destination_unix_timestamp"] 
d_syn_points_gdf_all_forconcat = d_syn_points_gdf_all[cols_to_keep].copy()
# set crs
d_syn_points_gdf_all_forconcat = d_syn_points_gdf_all_forconcat.to_crs(traj_mapmatched_cloaked_forconcat.crs)
print(d_syn_points_gdf_all_forconcat.crs) # not the same as raw

#%% ready to concat
traj_mapmatched_cloaked_forconcat["t_type"] = "raw"
d_syn_points_gdf_all_forconcat["t_type"] = "synthetic"

traj_cloaked_syn = pd.concat([traj_mapmatched_cloaked_forconcat, d_syn_points_gdf_all_forconcat])
traj_cloaked_syn = traj_cloaked_syn.sort_values(by="point_id_t_lookup").reset_index(drop=True)

print("length of raw df", len(traj_mapmatched)) # 162,677
print("length of map matched df", len(traj_mapmatched_nonangeom)) # 151,104
print("length of cloaked df", len(traj_mapmatched_cloaked_forconcat)) # 50,722
print("length of filled df", len(traj_cloaked_syn)) #65,766
# 100k points lst to cloaking, but only 15k added synthetically - might have downsampled too much?

traj_cloaked_syn.head()

#%% make sure trajectorz points are in the correct order
# point_id_t columns
traj_cloaked_syn['point_id_t'] = traj_cloaked_syn['point_id_t_lookup'].str.split('_').str[0]
traj_cloaked_syn['point_id_t'] = traj_cloaked_syn['point_id_t'].astype(float)  

traj_cloaked_syn = traj_cloaked_syn.sort_values(
    by=['tid', 'point_id_t'],
    ascending=[True, True]  
).reset_index(drop=True)

traj_cloaked_syn.head()

#%% ADD NEW POINT ID 
# df is sorted bz tid and point_id_t so can do a simple groupby
traj_cloaked_syn["point_id_t_final"] = (
    traj_cloaked_syn
    .groupby("tid")
    .cumcount() + 1
)
traj_cloaked_syn.head()
#%% make it unique by linking the point_id_t to the tid
traj_cloaked_syn["point_id_final"] = traj_cloaked_syn["point_id_t_final"].astype("str") + "_" + traj_cloaked_syn["tid"]
traj_cloaked_syn.head()



#%% not every tid might have been cloaked and filled in
t_type_counts = traj_cloaked_syn.groupby("tid")["t_type"].nunique().reset_index()
t_type_counts.rename(columns={"t_type": "n_t_types"}, inplace=True)
print(t_type_counts)

# map a tid that is a mix of raw and synthetic,
tid_syn_enriched = t_type_counts[t_type_counts["n_t_types"] > 1]
tid_syn_enriched



#%%
tid_syn_enriched_l = tid_syn_enriched.tid.unique()
random_tid = random.choice(tid_syn_enriched_l)

random_tid_gdf = traj_cloaked_syn[traj_cloaked_syn["tid"]== random_tid]
print(random_tid_gdf.crs)
random_tid_gdf.head()
#%%
output_path = r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150/synthetic/random_tid_gdf.gpkg"
random_tid_gdf_2193 = random_tid_gdf.to_crs(2193)
random_tid_gdf_2193.to_file(output_path, layer="random_tid", driver="GPKG")
print(f"GeoPackage saved to {output_path}")

#%% UPDATE TIMESTYAMPS
traj_cloaked_syn.head()

#%% (1) indicate cloaking areas and the first and last synthetic point in order to check timestamps

import numpy as np

def label_synthetic_groups(df):
    # identify where t_type == "synthetic"
    is_synth = df["t_type"].eq("synthetic")

    # mark the start of each new synthetic block
    starts = is_synth & ~is_synth.shift(fill_value=False)

    # cumulative sum of starts gives group numbers
    synth_group = starts.cumsum()

    # assign labels only where synthetic
    df["cloaking_area"] = np.where(
        is_synth,
        "cloaking area " + synth_group.astype(str),
        np.nan
    )

    # --- new columns marking first/last points ---
    df["cloaking_area_marker"] = np.nan

    # first in each group
    first_in_group = df[is_synth].groupby(synth_group).head(1).index
    df.loc[first_in_group, "cloaking_area_marker"] = "first point"

    # last in each group
    last_in_group = df[is_synth].groupby(synth_group).tail(1).index
    df.loc[last_in_group, "cloaking_area_marker"] = "last point"

    return df

traj_cloaked_syn = (
    traj_cloaked_syn
    .groupby("tid", group_keys=False)
    .apply(label_synthetic_groups)
)

#%%
print(traj_cloaked_syn.cloaking_area.unique()) # up to 8 cloaking areas --> timestamps likely need changing
traj_cloaked_syn[traj_cloaked_syn["t_type"] == "synthetic"].head()

#%% look at all last points and their unix plus their matching destination unix 
# what is the difference?
# cannot be exactly the same
# how much of a time difference is acceptable?
# both minimum and maximum
# does the distance between those points play a role?
import numpy as np

traj_cloaked_syn["s_diff_last_synpt_to_first_raw"] = np.where(
    traj_cloaked_syn["cloaking_area_marker"] == "last point",
    traj_cloaked_syn["destination_unix_timestamp"] - traj_cloaked_syn["unix"],
    np.nan
)
traj_cloaked_syn[traj_cloaked_syn["cloaking_area_marker"]=="last point"]

#%% look at median differences in timestamps for synthetic and raw trajectorz points
# compute time difference to next row
traj_cloaked_syn['time_diff_next'] = np.where(
    traj_cloaked_syn['t_type'] == 'raw',
    traj_cloaked_syn.groupby('tid')['unix_timestamp'].shift(-1) - traj_cloaked_syn['unix_timestamp'],
    traj_cloaked_syn.groupby('tid')['unix'].shift(-1) - traj_cloaked_syn['unix']
)


# drop NaN differences (last row)
traj_diffs = traj_cloaked_syn.dropna(subset=['time_diff_next'])

# compute median by t_type
median_diffs = traj_diffs.groupby('t_type')['time_diff_next'].median()
print(median_diffs) # 15 sec for raw, 5 for zynthetoc

#%%
traj_diffs.groupby('t_type')['time_diff_next'].agg(['median', "mean", 'min', 'max', 'std'])
# mean does not work for raw points, way too high (makes sense,  outliers are more extreme)
# mean for raw is 540 sec, mean for synthetic is a lot closer to median (5 vs 6)
# std for raw is over 3000 seconds (just under an hour), while it is 5 for syntetic

#%%
traj_cloaked_syn = traj_cloaked_syn.to_crs(2193)
traj_cloaked_syn['distance_to_next'] = traj_cloaked_syn.groupby('tid')['geometry'].shift(-1).distance(traj_cloaked_syn['geometry'])
traj_cloaked_syn.head()
#%%
traj_cloaked_syn['nextStep'] = np.where(
    (traj_cloaked_syn['s_diff_last_synpt_to_first_raw'] > 0) & # cant be negative
    (traj_cloaked_syn['s_diff_last_synpt_to_first_raw'] > 3600) &
    (traj_cloaked_syn['distance_to_next'] > 300),
    'split tid',
    'timestamps are ok (?)'
)
traj_cloaked_syn['nextStep'].value_counts()
# according to this approach no timestamps need shifting --> can unite the unix columns

#%% finall unix column
traj_cloaked_syn["unix_timestamp_final"] = np.where(
    traj_cloaked_syn["t_type"] == "raw",
    traj_cloaked_syn["unix_timestamp"],   
    traj_cloaked_syn["unix"]             
)
traj_cloaked_syn.head()
#%%
traj_cloaked_syn.unix_timestamp_final.isna().any() # false, so all good




#%% traj_cloaked_syn has syn trajectories for cloaking areas that reawuired filling,
# but the tid's of cloaking areas causing a larger break are not handled yet
# split those as the final step before running mobility metrics on the data

# shortest routes that result in splitting of tids
# split_tid_Ranui_sen_shortestroute_timestamp

split_tid_Ranui_sen_shortestroute_timestamp.head()
# columns helpful to identify when a tid should be split
# (uid)
# tid
# the shortest_path_id_od because of the origin and destintaion point_id_t
# origin_point_id_t
# destination_point_id_t
# the point_id_ts between these point should be removed already, as all sensitive points have been cloaked
# origin_point_id_t_lookup
# destination_point_id_t_lookup


#%% look at one of those scenarios
# shortest route id
# 102_114_  20200321_3d461f850b9b0b6e2af0124803217
# shorotest route is missing the final bits of the tid, 
# cannot get tid info from shortest route id
# tid
# 20200321_3d461f850b9b0b6e2af0124803217a74e9ad6b99
# --> origin point id
# 102_      20200321_3d461f850b9b0b6e2af0124803217a74e
# --> destination
# 114_      20200321_3d461f850b9b0b6e2af0124803217a74e

# look at these point ids in the cloaked df
# start by looking at the full tid
sample_tid = traj_cloaked_syn[traj_cloaked_syn["tid"]== "20200321_3d461f850b9b0b6e2af0124803217a74e9ad6b99"]


# specify the target point_id_t values
targets = [102, 114]
# get the indices of these target rows
target_indices = sample_tid[sample_tid['point_id_t'].isin(targets)].index

# get rows before and after each target
rows_to_show = []
for idx in target_indices:
    rows_to_show.extend([idx-1, idx, idx+1])  # previous, current, next row

# filter to only valid indices
rows_to_show = [i for i in rows_to_show if i in sample_tid.index]



# remove duplicates and sort the indices
rows_to_show = sorted(set(rows_to_show))

# display the rows
sample_tid.loc[rows_to_show]


#%% prep shorest route split df for merge with cloaked trajectories to indicate splitting of tids
# only interested in one row represnting one shortest path
# drop duplicate records of shortest path id - shortest_path_id_od
split_tid_Ranui_sen_shortestroute_timestamp_unique = split_tid_Ranui_sen_shortestroute_timestamp.drop_duplicates(subset='shortest_path_id_od')

origin_point_id_t = split_tid_Ranui_sen_shortestroute_timestamp_unique[['origin_point_id_t_lookup']].copy()
origin_point_id_t['cloaked_Origin'] = True
origin_point_id_t = origin_point_id_t.rename(columns={'origin_point_id_t_lookup': 'point_id_t_lookup'})

destination_point_id_t = split_tid_Ranui_sen_shortestroute_timestamp_unique[['destination_point_id_t_lookup']].copy()
destination_point_id_t['cloaked_Destination'] = True
destination_point_id_t = destination_point_id_t.rename(columns={'destination_point_id_t_lookup': 'point_id_t_lookup'})

print(origin_point_id_t.head())
destination_point_id_t.head()


#%% add this info to cloaked traj to split tids based on origin/destination
traj_cloaked_syn_tidsplit = traj_cloaked_syn.merge(origin_point_id_t, on="point_id_t_lookup", how="left")
traj_cloaked_syn_tidsplit = traj_cloaked_syn_tidsplit.merge(destination_point_id_t, on="point_id_t_lookup", how="left")

print(len(traj_cloaked_syn)==len(traj_cloaked_syn_tidsplit)) #should be True

traj_cloaked_syn_tidsplit.head()

#%%
traj_cloaked_syn_tidsplit['cloaked_Destination'].value_counts(dropna=False)
# 309 True

#%% now split tids based on cloaked_destination = True
# if a point_id is a destination, then all following points of this tid should get a new tid
def num_to_letters(n):
    """Convert 0 -> 'a', 1 -> 'b', ..., 25 -> 'z', 26 -> 'aa', etc."""
    letters = []
    n_orig = n
    while True:
        n, rem = divmod(n, 26)
        letters.append(chr(97 + rem))
        if n == 0:
            break
        n -= 1  # adjust for 0-indexing
    return ''.join(reversed(letters))

# For each tid, compute the cumulative count of True cloaked_Destination values
traj_cloaked_syn_tidsplit['tid_final'] = traj_cloaked_syn_tidsplit.groupby('tid').apply(
    lambda g: g['tid'] + '_' + g['cloaked_Destination'].fillna(False).cumsum().apply(num_to_letters)
).reset_index(level=0, drop=True)

traj_cloaked_syn_tidsplit.head()
#%%
traj_cloaked_syn_tidsplit.tid_final.unique()



#%%% look at a sample trajectorz to see whether adding of suffixes aka splitting the tid worked smoothly


# look at these point ids in the cloaked df
# start by looking at the full tid
sample_tid = traj_cloaked_syn_tidsplit[traj_cloaked_syn_tidsplit["tid"]== "20200321_3d461f850b9b0b6e2af0124803217a74e9ad6b99"]


# specify the target point_id_t values
targets = [102, 114]
# get the indices of these target rows
target_indices = sample_tid[sample_tid['point_id_t'].isin(targets)].index

# get rows before and after each target
rows_to_show = []
for idx in target_indices:
    rows_to_show.extend([idx-1, idx, idx+1])  # previous, current, next row

# filter to only valid indices
rows_to_show = [i for i in rows_to_show if i in sample_tid.index]



# remove duplicates and sort the indices
rows_to_show = sorted(set(rows_to_show))

# display the rows
sample_tid.loc[rows_to_show]
#%%
pd.set_option('display.max_colwidth', None)
sample_tid.loc[rows_to_show][["point_id_t", "cloaked_Destination", "tid_final"]]
# as expected

#%% this is the final synthetically enriched df
# only keep columns of interest, then export
traj_cloaked_syn_final = traj_cloaked_syn_tidsplit[["uid", 
                                                    "tid_final",
                                                    "point_id_t_final",
                                                    "point_id_final",
                                                    "unix_timestamp_final",
                                                    "geometry",
                                                    "t_type"]].copy()
traj_cloaked_syn_final.head()

#%% epxort to parquet
import os

# ensure folder exists
output_folder = r"D:\paper2\Data\Output\Ranui_cloaked_2sig100150\synthetic"
os.makedirs(output_folder, exist_ok=True)

# export to Parquet
output_path = os.path.join(output_folder, "traj_cloaked_syn_final.parquet")
traj_cloaked_syn_final.to_parquet(output_path, index=False)

# %%

# %%

# %%

# %%
