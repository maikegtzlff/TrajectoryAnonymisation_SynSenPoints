#%% import libraries
import os

import geopandas as gpd
import numpy as np

#%% data pre-processed partially in SynTrajSpeedOnEdges_actuallyOnOSMID.py
#%% import shortest route data
input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\Ranui_sen_edges_shortestroute_timestamp.parquet"
Ranui_sen_shortestroute_timestamp = gpd.read_parquet(input_path)
Ranui_sen_shortestroute_timestamp.head()

#%% look at fill vs split
counts = Ranui_sen_shortestroute_timestamp.groupby('nextStep')['shortest_path_id_od'].nunique()
percentages = counts / counts.sum() * 100
summary = pd.DataFrame({
    'count': counts,
    'percentage': round(percentages,2) # 73 fill vs 27% split
})
summary

#%% split df and only work with fill for now, split the tid later - MUST BRING THE DATA BACK TO GETHER LATER
fill_Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp[Ranui_sen_shortestroute_timestamp['nextStep'] == 'fill']
split_tid_Ranui_sen_shortestroute_timestamp = Ranui_sen_shortestroute_timestamp[Ranui_sen_shortestroute_timestamp['nextStep'] == 'split tid']

#%% how do i split the df? I do not split the shortest path. 
# need an identifier (point_id) and split the raw trajectory


#%% import speed data
#%%  Read  speeds by osmid
speed_input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\ranui_speed_shortestpathedges_speedOnOsmid.parquet"
speedOnOsmid_df = pd.read_parquet(speed_input_path)

# convert speed to meters per second
# speedOnOsmid_df['speed_ms'] = speedOnOsmid_df['speed_kmh'] / 3.6 
# update file
# speedOnOsmid_df.to_parquet(speed_input_path, engine="pyarrow", index=False)

#%% have a df to lookup maxspeed
speedOnOsmid_df_maxspeed = speedOnOsmid_df.drop_duplicates('osmid')

print(len(speedOnOsmid_df_maxspeed))
speedOnOsmid_df_maxspeed['maxspeed'] = pd.to_numeric(speedOnOsmid_df_maxspeed['maxspeed'], errors='coerce')
speedOnOsmid_df_maxspeed = speedOnOsmid_df_maxspeed.dropna(subset=['maxspeed'])
print(len(speedOnOsmid_df_maxspeed)) # lost some osmid

# only keep columns of interest
speedOnOsmid_df_maxspeed = speedOnOsmid_df_maxspeed[['osmid', 'maxspeed']].copy()
speedOnOsmid_df_maxspeed.maxspeed.unique() # all 50...

#%% get medians etc for osmid and hour
# want median speed on osmid by uid and hour_origin, not taking day of week into account yet
# SHOULD TAKE SEASONS INTO CONSIDERATION instead of weekday vs weekend

# by individual user 
median_speed_u = (
    speedOnOsmid_df
    .groupby(['osmid', 'uid', 'hour_origin'], as_index=False)
    .agg(
        u_n_obs=('speed_ms', 'size'),
        u_median_speed_ms_onOSMID=('speed_ms', 'median'),
        u_mean_speed_ms_onOSMID=('speed_ms', 'mean'),
        u_min_speed_ms_onOSMID=('speed_ms', 'min'),
        u_max_speed_ms_onOSMID=('speed_ms', 'max'),
        u_std_speed_ms_onOSMID=('speed_ms', 'std')
    )
)

# for all users 
median_speed_all = (
    speedOnOsmid_df
    .groupby(['osmid', 'hour_origin'], as_index=False)
    .agg(
        alln_obs=('speed_ms', 'size'),
        all_median_speed_ms_onOSMID=('speed_ms', 'median'),
        all_mean_speed_ms_onOSMID=('speed_ms', 'mean'),
        all_min_speed_ms_onOSMID=('speed_ms', 'min'),
        all_max_speed_ms_onOSMID=('speed_ms', 'max'),
        all_std_speed_ms_onOSMID=('speed_ms', 'std')
    )
)

# merge the user info to the all, many to many
median_speed_osmid = median_speed_all.merge(median_speed_u, on = ['osmid', 'hour_origin'], how='outer')
# 'outer' to keep all data, but
# median_speed_osmid.u_median_speed_ms_onOSMID.isna().any() 
# returns False
# i.e. each user has a speed on each osmid?? 

# export
output_fp = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\Speedlookup_median_speed_osmid.parquet"
median_speed_osmid.to_parquet(output_fp, index=False)

median_speed_osmid







#%% all the data I need to look up speeds for this user on each osmid: sample_shortestpath
# spacing syn traj based on speed
# speeds of interest are in 
# (a) individual trajcetories: median_speed_osmid
    # for later
    # (b) TomTom Stats: TomTom_speedsedges_final
TomTom_speedsedges_final = pd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/TomTom_Ranui_matched_alltimes_medianedge_osmid.parquet"
)
TomTom_speedsedges_final.head()
    # (c) AT SpeedLimit: akl_speedlimits_matched_final_final

#%% debugging look a specific osmid up
TomTom_speedsedges_final[TomTom_speedsedges_final['osmid']==1110196485] # osmid not in sample


#%% AT data
# Read Auckland speed limits
akl_speedlimits_matched_final_final = gpd.read_parquet(
    r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final/akl_speedlimits_edgesAssigned_osmid.parquet"
)

import re

def parse_speed(val):
    if isinstance(val, str) and 'Variable' in val:
        # extract numbers from string
        numbers = list(map(float, re.findall(r'\d+', val)))
        if len(numbers) == 2:
            return np.random.uniform(numbers[0], numbers[1])
    try:
        return float(val)
    except:
        return np.nan

# Apply to column
akl_speedlimits_matched_final_final['AT_ns_speed_limit_float'] = akl_speedlimits_matched_final_final['AT_ns_speed_limit'].apply(parse_speed)

# speed must be in m per second, column of interest is AT_ns_speed_limit
akl_speedlimits_matched_final_final['AT_ns_speed_limit_float_mps'] = (
    akl_speedlimits_matched_final_final['AT_ns_speed_limit_float'] * (1000/3600)
)
# only interested in osmid and speed limit
AT_speedlimits_mps = akl_speedlimits_matched_final_final[['osmid', 'AT_ns_speed_limit_float_mps']]
AT_speedlimits_mps
#%% 
edges_network = gpd.read_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui/Edges.parquet")
edges_network[edges_network['osmid']=='1110196485'] # 84m, no info on maxpseed
# also no name
# if there is no info on maxspeed we can assume they dirve at the inner city limit?
# or drop that osmid, accept it as gap?
#%%
import geopandas as gpd
import matplotlib.pyplot as plt
import contextily as ctx

# Subset the edge with the osmid
edge = edges_network[edges_network['osmid'] == '1110196485']

# Ensure it's in Web Mercator (EPSG:3857) for contextily
edge_3857 = edge.to_crs(epsg=3857)

# Plot
fig, ax = plt.subplots(figsize=(10, 10))
edge_3857.plot(ax=ax, color='red', linewidth=3, label='Edge 1110196485')

# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_axis_off()
ax.set_title("Edge with OSMID 1110196485", fontsize=14)
plt.legend()
plt.show()

#%%
import folium
import geopandas as gpd
import tempfile
import webbrowser

# Subset your edge
edge = edges_network[edges_network['osmid'] == '1110196485']
edge_wgs84 = edge.to_crs(epsg=4326)

# Center map
center = edge_wgs84.geometry.centroid.iloc[0]
m = folium.Map(location=[center.y, center.x], zoom_start=16)

# Add the edge
for geom in edge_wgs84.geometry:
    if geom.geom_type == 'LineString':
        folium.PolyLine([(y, x) for x, y in geom.coords], color='red', weight=5).add_to(m)
    elif geom.geom_type == 'MultiLineString':
        for line in geom:
            folium.PolyLine([(y, x) for x, y in line.coords], color='red', weight=5).add_to(m)

# Save to a temporary file and open in browser
with tempfile.NamedTemporaryFile(suffix='.html', delete=False) as tmp:
    m.save(tmp.name)
    webbrowser.open(f'file://{tmp.name}')


#%%
Ranui_sen_shortestroute_timestamp[Ranui_sen_shortestroute_timestamp['osmid']=='d_sp']
#%% where is this osmid coming from??
# part of this shortest path 172_179_20200516_fb81403777a9bb326af83b6132c747d414ab0a12
d_sp = Ranui_sen_shortestroute_timestamp[Ranui_sen_shortestroute_timestamp['shortest_path_id_od']=='172_179_20200516_fb81403777a9bb326af83b6132c747d414ab0a12']
print(d_sp.osmid.unique()) # first osmid. weird
d_sp # osmid 1110196485 is the first one, meaning we can skip it easily
#%% look at length of this osmi
Ranui_sen_shortestroute_timestamp[Ranui_sen_shortestroute_timestamp['osmid']]













#%%(1) get trajectory points on shorstest path - 1 sec interval and distance carried over to next segment

# prepping df to handle lists of osmids (see below for explanation)
fill_Ranui_sen_shortestroute_timestamp = fill_Ranui_sen_shortestroute_timestamp.rename(columns={"osmid": "osmid_raw"})

# settings which are universially true
# (a) assume a sampling rate of one second, downsample later
syn_sinterval = 1

# settings that are unqiue to each shortest_path_id_od
# split the df into a list of dfs and apply the function to each df
# must combine results at the end / can process indiviual dfs
fill_Ranui_sen_sroute_dfs_l = [group for _, group in fill_Ranui_sen_shortestroute_timestamp.groupby('shortest_path_id_od')]

# function to handle chains of osmid - explanation in for loop 
import ast
import random
import numpy as np

def pick_random_osmid(x):
    # If it's a string that starts with "[" and ends with "]", treat it like a list
    if isinstance(x, str) and x.startswith("[") and x.endswith("]"):
        # Remove brackets and split by comma
        items = [i.strip() for i in x.strip("[]").split(",")]
        # Pick one at random
        return random.choice(items)
    return x  # keep as is if not a list
        
# empty list to append syn traj to
syn_points_gdf_l = []

for df in fill_Ranui_sen_sroute_dfs_l:
    spid = df.shortest_path_id_od.unique()[0]
    print(f'processing {spid}')

    # (b) get speed data for this shortest path
    # (b1) parameters needed to calculate median speed
    uid = df['uid'].unique()[0] # because there is only one
    speed_hour = df.hour_origin.unique()[0]
    # osmids that build the shortest_path_id_od
    # must fix osmid first:
        # problem: when df has a "list" of osmids as osmid
        # pick one osmid out of that list at random to assign speed
        # geometry will be the same, only the osmid is different
        # reason for list of osmid: osmids overlap
    df["osmid"] = df["osmid_raw"].apply(pick_random_osmid)
    
    osmids = df.osmid.unique() # this is a list because multiple edges make up one shortest path
    # handling chains of osmids here
    # pick one osmid randomly to represent the speed 
    # because osmids overlap partily if tehre are in a chain
    # Apply to NumPy array
    arr_random = np.array([pick_random_osmid(x) for x in osmids])
    print(arr_random)


    # (b2) interested in median speed by user on osmid during that hour (for now) 
    # u_median_speed_ms_onOSMID
    speed_info_onOsmid = median_speed_osmid[
        (median_speed_osmid['uid'] == uid) &
        (median_speed_osmid['hour_origin'] == speed_hour) &
        (median_speed_osmid['osmid'].isin(osmids)) # osmids that belong to one shortest_path_od_id
    ]
    # has info on speed and whether there is speed info for this hour by this user available
    
    # how should we handle situations where there is no speed info for this user and time available for a segment (osmid)?
    # check whether there is data for all osmids
    if not set(osmids).issubset(set(speed_info_onOsmid['osmid'])):
        print('no speed for at least one osmid')
        # get the osmid of osmids that would result in nan speed after merge
        missing_osmids = list(set(osmids) - set(speed_info_onOsmid['osmid']))
        print('missing_osmids:', missing_osmids)

        # (1) check whether user has any data on this segment at any time
        replacement_speeds = median_speed_osmid[
            (median_speed_osmid['uid'] == uid) &
            (median_speed_osmid['osmid'].isin(missing_osmids)) 
        ]

        if not replacement_speeds.empty:
            print('user has data on osmid')
            # (2) for each osmid, find the data that is closest to speed_hour
            nearest_speed = replacement_speeds.loc[
                replacement_speeds.groupby("osmid")["hour_origin"]
                .apply(lambda s: (s - speed_hour).abs().idxmin())
            ]
            # (3) decide on an accaptable range to speed_hour
            hour_tolerance = 1 # plus or minus
            nearest_speed["diff_to_speed_hour"] = (nearest_speed["hour_origin"] - speed_hour).abs()
            valid_nearest_speed = nearest_speed[nearest_speed["diff_to_speed_hour"] <= 1]

            # (4) replace speed with that value i.e. attach to original df where osmid was missing
            speed_info_onOsmid = pd.concat([speed_info_onOsmid, valid_nearest_speed])
            
            # (5) check whether all speeds have been assigned
            if len(nearest_speed) != len(valid_nearest_speed): # i.e., rows have been dropped
                print('data was not within one hour tolerance')

                # figure out which osmid is missing
                missing_osmids_2 = list(set(osmids) - set(speed_info_onOsmid['osmid']))
                print('missing_osmids round 2:', missing_osmids_2)

                # (5a) must find speed info from other sources
                print('looking at data from other users at that hour on osmid')
                # must loose uid when looking up the osmid to work with average from other users
                # look at all_median_speed_ms_onOSMID
                others_speed_info_onOsmid = median_speed_osmid[
                    (median_speed_osmid['hour_origin'] == speed_hour) &
                    (median_speed_osmid['osmid'].isin(missing_osmids_2)) # osmids that belong to one shortest_path_od_id
                ]

                # create a new df
                selected_cols = ['osmid', 'hour_origin', 'alln_obs', 'all_median_speed_ms_onOSMID']
                others_speed_info_onOsmid = others_speed_info_onOsmid[selected_cols].copy()
                # rename speed column
                others_speed_info_onOsmid.rename(
                    columns={"all_median_speed_ms_onOSMID": "u_median_speed_ms_onOSMID"},
                    inplace=True
                )
                print('found data from other users on segment at this hour')
                print(others_speed_info_onOsmid)


                # attach to df
                speed_info_onOsmid = pd.concat([speed_info_onOsmid, others_speed_info_onOsmid])
                print(speed_info_onOsmid['u_median_speed_ms_onOSMID'].isna().any())


                # (5b) if empty for that hour: look at closest median from other users
                # still missing osmids?
                missing_osmids_3 = list(set(osmids) - set(speed_info_onOsmid['osmid']))
                print('missing_osmids round 3:', missing_osmids_3)

                # look at hour before/after
                # (2) for each osmid, find the data that is closest to speed_hour
                replacement_speeds_all = median_speed_osmid[
                    (median_speed_osmid['osmid'].isin(missing_osmids_3)) 
                ]
                nearest_speed_all = replacement_speeds_all.loc[
                    replacement_speeds_all.groupby("osmid")["hour_origin"]
                    .apply(lambda s: (s - speed_hour).abs().idxmin())
                ]
                # (3) decide on an accaptable range to speed_hour
                nearest_speed_all["diff_to_speed_hour"] = (nearest_speed_all["hour_origin"] - speed_hour).abs()
                valid_nearest_speed_all = nearest_speed_all[nearest_speed_all["diff_to_speed_hour"] <= 1]
                # rreplace the user speciifc speed with the median of all becuase we are interested in the median of all here
                valid_nearest_speed_all['u_median_speed_ms_onOSMID'] = valid_nearest_speed_all['all_median_speed_ms_onOSMID']

                # (4) replace speed with that value i.e. attach to original df where osmid was missing
                print(speed_info_onOsmid.columns)
                print(valid_nearest_speed_all.columns)

                speed_info_onOsmid = pd.concat([speed_info_onOsmid, valid_nearest_speed_all], ignore_index=True)

                # check whether tehre are still osmid speed values missing
                missing_osmids_4 = list(set(osmids) - set(speed_info_onOsmid['osmid']))
                print('missing_osmids round 4:', missing_osmids_4) 

                # take speed from speed limit
                osmid_speed_limit = df.loc[df['osmid'].isin(missing_osmids_4), 
                                ['osmid', 'maxspeed']  # include 'osmid' for reference
                            ].copy()
                print(type(osmid_speed_limit))
                # all speed limit on osm data is 50..
                # column of interest maxspeed
                #if not osmid_speed_limit.empty: # doesn't work because it counts a missing value as not empty
                # drop nas first
                if not osmid_speed_limit['maxspeed'].dropna().empty:
                    print('found an osm maxpseed')
                    print(osmid_speed_limit) # takes None as not na
                    print('maxpseed is in kmhh, confert to mps')
                    osmid_speed_limit['u_median_speed_ms_onOSMID'] = osmid_speed_limit['maxspeed'].astype(float) / 3.6                    # add data to df
                    speed_info_onOsmid = pd.concat([speed_info_onOsmid, osmid_speed_limit], ignore_index=True)


                
                else:
                    print('no osm max speed, look at TomTom')
                    print('missing_osmids for TomTom:', missing_osmids_4) # already empt

                    # look at TomTom
                    TomTom_speed = TomTom_speedsedges_final['osmid'].isin(missing_osmids_4).any()
                    if TomTom_speed:
                        print('potentially found TomTom stats match')
                    
                    else: # look at AT 
                        print('must look at AT')
                        print('missing_osmids for AT:', missing_osmids_4) 

                        AT_speed = AT_speedlimits_mps['osmid'].isin(missing_osmids_4).any()
                        if AT_speed:
                            print('found an AT speed limit match')
                            # set 'median' speed of osmid to speed limit
                            AT_speedlimits_mps_osmid = AT_speedlimits_mps.loc[
                                AT_speedlimits_mps['osmid'].isin(missing_osmids_4), 
                                ['osmid', 'AT_ns_speed_limit_float_mps']  # include 'osmid' for reference
                            ].copy()
                            AT_speedlimits_mps_osmid.rename(columns={'AT_ns_speed_limit_float_mps': 'u_median_speed_ms_onOSMID'}, inplace=True)

                            # attach to data
                            speed_info_onOsmid = pd.concat([speed_info_onOsmid, AT_speedlimits_mps_osmid], ignore_index=True)
                            



                        
                        else:
                            print('FIX FOR NOW: DROP OSMID PATH')
                            print('missing_osmids after AT:', missing_osmids_4) 
                            print('checking whether problematic osmid is first or last in df --> easy to drop')
                            df = df.reset_index(drop=True)
                            osmid_col = df['osmid'].astype(str)
                            print("missing_osmids_4 test:", missing_osmids_4)
                            
                            for i in missing_osmids_4:
                                i_str = str(i)
                                matches = osmid_col == i_str
                                print(f"Checking {i_str}: found any? {matches.any()}")
                                if not matches.any():
                                    print(f"{i_str} is not in the DataFrame")
                                    continue
                                
                                pos = matches.idxmax()  # first occurrence
                                if pos == 0 or pos == len(df) - 1:
                                    location = "first row" if pos == 0 else "last row"
                                    print(f"{i_str} is in the {location}, will drop osmid from shortest path")
                                    df = df[df['osmid'] != i]
                                else:
                                    print(f"{i_str} is somewhere in the middle (row {pos})")



                    

        else: 
            print('user does not have any data on osmid, looking at other users on osmid')
            # (6) if there is no acceptable replacement, look at median of all users
            others_speed_info_onOsmid = median_speed_osmid[
                    (median_speed_osmid['hour_origin'] == speed_hour) &
                    (median_speed_osmid['osmid'].isin(missing_osmids_2)) # osmids that belong to one shortest_path_od_id
                ]
            print('at least', len(others_speed_info_onOsmid), 'other users have info on edge at this time of day')
            #print(others_speed_info_onOsmid)

            # create a new df
            selected_cols = ['osmid', 'hour_origin', 'alln_obs', 'all_median_speed_ms_onOSMID']
            others_speed_info_onOsmid_final = others_speed_info_onOsmid[selected_cols].copy()
            # rename speed column
            others_speed_info_onOsmid_final.rename(
                columns={"all_median_speed_ms_onOSMID": "u_median_speed_ms_onOSMID"},
                inplace=True
            )
            #print(others_speed_info_onOsmid_final)



            # attach to df
            speed_info_onOsmid = pd.concat([speed_info_onOsmid, others_speed_info_onOsmid_final])
            print(speed_info_onOsmid['u_median_speed_ms_onOSMID'].isna().any()) # False is good, means that there should not be any nan
            print(speed_info_onOsmid) # False is good, means that there should not be any nan


            #are there any unasigned osmids remaining?
            print('are there any unasigned osmids remaining?')
            missing_osmids_otthers_3 = list(set(missing_osmids_2) - set(speed_info_onOsmid['osmid']))
            print('missing_osmids others round 3:', missing_osmids_otthers_3) # empty, no
            # what if osmid came originally from a list? can we make shure the random value that's choden to represent the chain hase a speed value?
            # eg 615308845






            # (7) if empty for that hour: look at closest median from other users

        # (8) if there is no data base it on the speed limit

        # (9 otherwise drop shortest path - FOR NOW)

        # (9) don't forget to append the replacement data to speed_info_onOsmid



    # (b3) attach speed data to df
    print(speed_info_onOsmid['u_median_speed_ms_onOSMID'].isna().any())

    # check for missing osmid before merge
    print('final check before merge')
    # unique osmids in each DataFrame
    osmids_in_df = set(df['osmid'].unique())
    osmids_in_speedinfo = set(speed_info_onOsmid['osmid'].unique())

    # which osmids are in df but not in speed_info_onOsmid
    missing_osmids = osmids_in_df - osmids_in_speedinfo
    print("osmids in df but missing from speed_info_onOsmid:", missing_osmids)

    # optional: which osmids are extra in speed_info_onOsmid but not used in df
    extra_osmids = osmids_in_speedinfo - osmids_in_df
    print("osmids in speed_info_onOsmid but not in df:", extra_osmids)


    df_speed = df.merge(speed_info_onOsmid, on= 'osmid', how='left') 
    # EASZ FIX: only keep matching records ike how = inner?!
    if df_speed['u_median_speed_ms_onOSMID'].isna().any():
        print('must have not found replacement for a osmid')
        print(df_speed[df_speed['u_median_speed_ms_onOSMID'].isna()])

        missing_osmids = df_speed.loc[df_speed['u_median_speed_ms_onOSMID'].isna(), 'osmid'].unique()
        print("osmids in df but missing from speed_info_onOsmid after final mereg:", missing_osmids)

    # (b4) catch speeds that are nan and look at speed data from either the hour before or after
    # if there is no speed on the hour before/after, look at the median of other users of that hour
    # nan speeds would only show up now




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
        speed_mps = row.u_median_speed_ms_onOSMID / 3.6
        segment_length = line.length # returns the total distance along the geometry --> crs must be in meters
        spacing = speed_mps * syn_sinterval  # distance between points

        # start at leftover_distance + spacing, skip first point if first segment
        print('DEBUGGING')
        print(spid)
        print(row.osmid) # dound the issue, there is no speed because this is a list of osmids
        print(f'speed_mps: {speed_mps}')
        print(f'spacing: {spacing}') # spacing is nan --> nan if speed_mps is nan
        print(f'leftover_distance: {leftover_distance}')
        print(f'segment_length: {segment_length}')

        #distances = list(range(int(spacing - int(leftover_distance)), int(segment_length), int(spacing)))
        # problematic because it truns very small spacing to 0. 0.7 --> 0
        #distances = list(np.arange(spacing - leftover_distance, segment_length, spacing))
        num_points = int(np.floor((segment_length - max(0, spacing - leftover_distance)) / spacing))
        distances = list(np.linspace(max(0, spacing - leftover_distance),
                             max(0, spacing - leftover_distance) + num_points*spacing,
                             num_points, endpoint=False))


        for d in distances:
            all_points.append(line.interpolate(d))
            all_times_unix.append(unix_current_time)
            unix_current_time += syn_sinterval
            all_times.append(current_time)
            current_time += syn_sinterval
            #all_osmids.append(row.osmid)
            #all_speeds.append(row.u_median_speed_ms_onOSMID)
        
        # compute leftover for next segment
        leftover_distance = segment_length - (distances[-1] if distances else 0)

    syn_points_gdf = gpd.GeoDataFrame({
        "geometry": all_points,
        "unix": all_times_unix,
        "time_sec_sinceOrigin": all_times#,
        #"osmid": all_osmids,
        #"speed_kmh": all_speeds
    }, crs=df_speed.crs)


    # must add attributes of these trajectory points
    syn_points_gdf['origin_point_id_t'] = df_speed.origin_point_id_t.unique()[0]
    syn_points_gdf['destination_point_id_t'] = df_speed.destination_point_id_t.unique()[0]
    syn_points_gdf['tid'] = df_speed.tid.unique()[0]
    syn_points_gdf['uid'] = uid
    syn_points_gdf['origin_unix_timestamp'] = df_speed.origin_unix_timestamp.unique()[0]
    syn_points_gdf['destination_unix_timestamp'] = df_speed.destination_unix_timestamp.unique()[0]
    syn_points_gdf['shortest_path_id_od'] = row # for completeness

    syn_points_gdf_l.append(syn_points_gdf)


##################
#%% debugging look at lists of osmids
deb_df = fill_Ranui_sen_shortestroute_timestamp[fill_Ranui_sen_shortestroute_timestamp['shortest_path_id_od'] == '1023_1028_20200630_fb81403777a9bb326af83b6132c747d414ab0a12']
deb_df
#%% 
deb_df_osmid = deb_df[deb_df['osmid'] == '[449026491, 817211166]']
deb_df_osmid

#%% speed geometry fo this osmid
#median_speed_osmid 
#speedOnOsmid_df
# do not have a geometry for the speeds dfs
# this should have geometries
#%% also look at 
input_path = r"\\tsclient\R\Paper2_LinkingTrajectories\Data\output\Ranui\final\ranui_sen_osmid_network.parquet"
edges_dissolved = gpd.read_parquet(input_path)
edges_dissolved.head()

#%%
osmid_geom = edges_dissolved[edges_dissolved['osmid'].isin(['449026491', '817211166'])]
print(osmid_geom.geometry.nunique()) # 2
osmid_geom # same name, same length 


#%% look at this osmid on the map and next to it the two seperate osmids from the speed lookup
# OSMIDS overlap largely --> pcik the speed randomly from one of the osmids


import geopandas as gpd
import matplotlib.pyplot as plt
import contextily as ctx

# Ensure your GeoDataFrames are in Web Mercator
osmid_geom_3857 = osmid_geom.to_crs(epsg=3857)
deb_df_osmid_3857 = deb_df_osmid.to_crs(epsg=3857)

# Create a figure with 2 subplots side by side
fig, axes = plt.subplots(1, 2, figsize=(20, 10))  # 1 row, 2 columns

# --- Left plot: osmid_geom ---
osmid_geom_3857.plot(
    ax=axes[0],
    column='osmid',
    cmap='Set1',
    legend=True,
    alpha=0.3,
    linewidth=20
)
ctx.add_basemap(axes[0], source=ctx.providers.CartoDB.Positron)
axes[0].set_title("OSMID Geometries")
axes[0].set_axis_off()

# --- Right plot: deb_df_osmid ---
deb_df_osmid_3857.plot(
    ax=axes[1],
    color='blue',
    markersize=5,
    alpha=0.7
)
ctx.add_basemap(axes[1], source=ctx.providers.CartoDB.Positron)
axes[1].set_title("Deb OSMID Points")
axes[1].set_axis_off()

# set the extent as the same for both
# Calculate the total bounds of the first GeoDataFrame
xmin, ymin, xmax, ymax = osmid_geom_3857.total_bounds
# Set the same extent for both axes
padding = 20  # in map units (meters for EPSG:3857)
axes[0].set_xlim(xmin - padding, xmax + padding)
axes[0].set_ylim(ymin - padding, ymax + padding)
axes[1].set_xlim(xmin - padding, xmax + padding)
axes[1].set_ylim(ymin - padding, ymax + padding)


plt.tight_layout()
plt.show()







##################
   
#%%(c) randomly downsample

import random
import pandas as pd

def sample_per_group_random_fraction(df, group_col="shortestpath_odid", frac_min=0.1, frac_max=0.2):
    """
    Sample points from each group with a random fraction per group.
    
    Parameters:
    - df: GeoDataFrame or DataFrame with points
    - group_col: column to group by (e.g., 'shortestpath_odid')
    - frac_min: minimum fraction to keep
    - frac_max: maximum fraction to keep
    
    Returns:
    - sampled DataFrame
    """
    def sample_group(g):
        random_frac = random.uniform(frac_min, frac_max)
        return g.sample(frac=random_frac)
    
    sampled_df = df.groupby(group_col, group_keys=False).apply(sample_group).reset_index(drop=True)
    return sampled_df

# Example usage
syn_points_sampled = sample_per_group_random_fraction(points_gdf_proj_full, group_col="osmid")
syn_points_sampled = syn_points_sampled.sort_values(["shortestpath_odid", "unix"]).reset_index(drop=True)

print(syn_points_sampled.head())

#%% add syn points to trajectories gdf, update unix timestamps after destination
#%% then find next cloaked area, must update unix origin timestanps


#%% how to handle lists of osmids in the osmid column