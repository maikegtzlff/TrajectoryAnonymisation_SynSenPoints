#%% import libraries and data
import os
import pickle
import geopandas as gpd
from shapely.geometry import Point
import pandas as pd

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
combined_gdf = pd.concat(gdfs, ignore_index=True)

# Optional: save to GeoPackage or GeoJSON or Parquet
# combined_gdf.to_file("all_mapmatched.gpkg", layer="matches", driver="GPKG")
# combined_gdf.to_parquet("all_mapmatched.parquet")

combined_gdf.head()

#%%
combined_gdf.groupby("is_matched").size().reset_index(name="n")
# 8477 not matched --> 5.9%
# 135654 matched --> 94.1%
#%%
df_counts = combined_gdf.groupby("is_matched").size().reset_index(name="n")
total = df_counts['n'].sum()
df_counts['percentage'] = (df_counts['n'] / total) * 100

df_counts['percentage'] = df_counts['percentage'].round(1)
print(df_counts)



#%% Merge the mapmatched with the pollution data on filter_xy tuple which are the original coordinates
import ast
#Split the filter_xy_tuple into latitude and longitude
combined_gdf['LONGITUDE_raw'], combined_gdf['LATITUDE_raw'] = zip(*combined_gdf['filter_xy_tuple'])
print(combined_gdf.head())
combined_gdf[combined_gdf['is_matched'] == False]

#%%
#%%Merge mapmatched_data_gdf and matched_data on filter_xy_tuple
df_orig = gpd.read_file("D:/paper2/Data/Output/Ranui_cloaked_2sig100150/t_Ranui_cloaked.geojson")
# add a filter_xy_tuple to matched_data based on the LONGITUDE AND LATITUDE COLUMN (allow for joining dataframes later)
df_orig["filter_xy_tuple"] = list(zip(df_orig["lng_4326"],df_orig["lat_4326"])) # technically not needed as point_id attributed is mainted while map matching but good for double checking
#%%
print(len(df_orig)) # 162680
print(df_orig.point_id.nunique()) # 162575
# --> point id is not unique

#%%
# Step 1: Check for duplicates based on the merge keys
duplicates_in_orig = df_orig[df_orig.duplicated(subset=['point_id', 'filter_xy_tuple', 'tid'], keep=False)]
duplicates_in_orig # 6 rows, duplicates of two --> 3 duplicate entries based on point id, fiöter xy and tid
#%%
duplicate_key_counts = duplicates_in_orig.groupby(['point_id', 'filter_xy_tuple', 'tid']).size()
print(duplicate_key_counts[duplicate_key_counts > 1])
#%%
df_orig_deduped = df_orig.drop_duplicates(subset=['point_id', 'filter_xy_tuple', 'tid'], keep='first')
print(len(df_orig))              # Before
print(len(df_orig_deduped))      # After - should be 3 less, is three less

#%% look at combined_gdf for duplicates
duplicates_combined = combined_gdf.duplicated(subset=['point_id', 'filter_xy_tuple', 'tid'], keep=False)
print(combined_gdf[duplicates_combined])
print(combined_gdf[duplicates_combined].shape)

#%%
combined_gdf_deduped = combined_gdf.drop_duplicates(subset=['point_id', 'filter_xy_tuple', 'tid'], keep='first')


#%% Join mapmatched_data_gdf and matched_data on filter_xy_tuple
#mapmatched_pollution_data = gdf_orig.merge(mapmatched_data_gdf, on = 'filter_xy_tuple', how = 'left') # geometry of original df, want matched geometry (I think)
#mapmatched_pollution_data = mapmatched_data_gdf.merge(df_orig, on = ['filter_xy_tuple', 'tid'], how = 'left') # geometry of mapmacthed points
print(len(df_orig_deduped))
print(len(combined_gdf_deduped))
df_orig_mapmatched = df_orig_deduped.merge(combined_gdf_deduped, on=['point_id', 'filter_xy_tuple', 'tid'], how='left')
print(len(df_orig_mapmatched)) # not the same as df_orig, should be the same # added 27 rows, still added 27 rows for df_orig_deduped
# merge key are not unique... but point_id should be unique
# no more added rows using deduped dfs



#%%
print('len original df', len(df_orig_deduped))
print('len mapmatched df', len(combined_gdf_deduped))
print('lost some tids because they could not be mapmatched')

print('len original df with mapmatching attributes', len(df_orig_mapmatched))  
print('number of points not map matched')
print(df_orig_mapmatched['match_geometry'].isna().sum())  # Shows how many points weren't matched

# setting geometry to map_matched geometry
gdf_orig_mapmatched = gpd.GeoDataFrame(df_orig_mapmatched, geometry='match_geometry', crs="EPSG:4326")

# look at points without a geometry
missing_geometry = gdf_orig_mapmatched['match_geometry'].isna().sum()
print(f"Rows without geometry: {missing_geometry}") # 27, 053 - both full tid's that have not been map matched and indiviual points that were not matched
# same as number of points that were not map matched - good

#%%
pd.set_option('display.max_columns', None)
gdf_orig_mapmatched.head()
# cloaking, gap_label, is_matched


#%%
round((missing_geometry / (len(gdf_orig_mapmatched))) * 100,2) # 16.63% do not have a geometry


#%% look at is_matched NaN
print(len(df_orig_deduped))
print(len(gdf_orig_mapmatched))

print(gdf_orig_mapmatched['is_matched'].unique()) # why Nan

gdf_orig_mapmatched['is_matched'].value_counts(dropna=False) # 28 missing value --> are these the consecutive duplicates?
# True 135,629
# missing 18,573
# False 8,475

#%%
#%% fill mapmatching data for points that are consecutive duplicates and have hence been dropped while map matching
# (1) ensure points are in order
gdf_orig_mapmatched = gdf_orig_mapmatched.sort_values(by='unix_timestamp').reset_index(drop=True)

# (2) find consecutive duplicates, aka is_matched is nan

# (3) fill values based on previous row 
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

        # (4) replace NaN        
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




#%% BUT, 11779 have no geometry, not 8475 
# look at points without a geometry
missing_geometry = gdf_orig_mapmatched['match_geometry'].isna().sum()
print(f"Rows without geometry: {missing_geometry}") # 11779
round((missing_geometry / (len(gdf_orig_mapmatched))) * 100,2) # 7.23%
#%% why is that not the same as final_is_matched False
# 11,779 vs 
# False 16,582

# --> some False columns must actually have a match_geometry. look at those
m_false = gdf_orig_mapmatched[gdf_orig_mapmatched['final_is_matched'] == False]
m_false_has_geom = m_false[m_false['match_geometry'].notna()] # is_matched is Nan but has a geomery!!
print(m_false_has_geom.is_matched.unique()) # all NaN

#%% if there is a match_geometry, is_matched should not be NAN
# update final_is_macthed, investiage why later
mask = gdf_orig_mapmatched['match_geometry'].notna() & gdf_orig_mapmatched['is_matched'].isna()
gdf_orig_mapmatched.loc[mask, 'final_is_matched'] = True

print(gdf_orig_mapmatched['final_is_matched'].value_counts(dropna=False))

missing_geometry = gdf_orig_mapmatched['match_geometry'].isna().sum()
print('')
print(f"Rows without geometry: {missing_geometry}") # 11779

# number of False is the same, good


#%% count again once sensitive points are removed, ultimately also remove points without a valid mapmatched geometry
#%% look at sensitive points (i.e., remove)
gdf_orig_mapmatched.cloaking.unique() # array([None, 'sensitive'], dtype=object)

#%% look for points to connect - must be mapmatched
print(gdf_orig_mapmatched.gap_label.unique()) # array([None, 'last', 'first'], dtype=object)
fl = gdf_orig_mapmatched[gdf_orig_mapmatched["gap_label"].notna()]
fl['final_is_matched'].unique() # only True and False - should be True only
# --> first and last must have a map-matched geometry

#%% apply new logic
# only look at data where gap_lable is not na
# if gap_label is notna AND final_is_matched is True: label can stay as is
# if gap_label is notna AND final_is_matched id False:
# must find nearest valid point_id, i.e., point from the same tid that has final_is_matched True/ match_geometry is not None

# NOT the best approach - but safe for now
# seperate the data into three and work on the three scenarios seperately
# concat data back together at the end
# subset problematic data now
# can add a column to identify problematic columns

#gdf_orig_mapmatched['gap_label_working'] = np.where(
#    (gdf_orig_mapmatched['gap_label'].notna()) & 
#    (gdf_orig_mapmatched['final_is_matched'] == False),
#    False,
#    True
#)
#gdf_orig_mapmatched[gdf_orig_mapmatched["gap_label"].notna()]
#%%
#gdf_orig_mapmatched[gdf_orig_mapmatched["gap_label_working"].isna()]


#%% instead, gap_label_working should be nan if point does not have a gap_label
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
# FALSE 405 - must find alternagtive valid point for these
# NaN 159,090 - does not apply to these points

#%%
gdf_orig_mapmatched_backup = gdf_orig_mapmatched.copy()

#%% point ids for gap labels are tid specifc, so run code for each tid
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

# Ensure new columns exist before the loop
gdf_orig_mapmatched['nearest_valid_point_id_t'] = None
gdf_orig_mapmatched['nearest_valid_point_id'] = None
gdf_orig_mapmatched['nearest_valid_geometry'] = None
gdf_orig_mapmatched['reason_no_nearest_valid_point_id_t'] = None  # New column

# Loop over each trajectory
for tid, group in gdf_orig_mapmatched.groupby("tid"):
    group = group.sort_values("point_id_t").copy()
    point_ids = group['point_id_t'].tolist()

    # Only consider rows with incorrect gap label
    gaplabel_false = group[group['gap_label_working'] == False]

    for idx, row in gaplabel_false.iterrows():
        label = row['gap_label']
        point_id = row['point_id_t']

        if label == 'first':
            # Search for later points
            search_space = group[
                (group['point_id_t'] > point_id) &
                (group['cloaking'] != 'sensitive')  # exclude cloaking sensitive
            ]
            direction = "forward"
            is_edge_case = point_id == max(point_ids)
        elif label == 'last':
            # Search for earlier points
            search_space = group[
                (group['point_id_t'] < point_id) &
                (group['cloaking'] != 'sensitive')  # exclude cloaking sensitive
            ].sort_values('point_id_t', ascending=False)
            direction = "backward"
            is_edge_case = point_id == min(point_ids)
        else:
            continue  # Skip rows with no clear direction

        # Try to find the first matched point in the search space
        next_valid = search_space[search_space['final_is_matched'] == True].head(1)

        if not next_valid.empty:
            valid_row = next_valid.iloc[0]
            gdf_orig_mapmatched.at[idx, 'nearest_valid_point_id_t'] = valid_row['point_id_t']
            gdf_orig_mapmatched.at[idx, 'nearest_valid_point_id'] = valid_row['point_id']
            gdf_orig_mapmatched.at[idx, 'nearest_valid_geometry'] = valid_row['match_geometry']
            gdf_orig_mapmatched.at[idx, 'reason_no_nearest_valid_point_id_t'] = None  # Clear reason if found
        else:
            # No match found — set reason accordingly
            if is_edge_case:
                gdf_orig_mapmatched.at[idx, 'reason_no_nearest_valid_point_id_t'] = 'edge-case'
                print(f"[✓] No valid point found for edge-case at point_id_t={point_id}, tid={tid}")
            else:
                gdf_orig_mapmatched.at[idx, 'reason_no_nearest_valid_point_id_t'] = 'no valid geometry'
                print(f"[‼] Unexpected: No valid match found for non-edge point_id_t={point_id}, tid={tid}, direction={direction}")


gdf_orig_mapmatched

#%%
gaplabel_false = gdf_orig_mapmatched[gdf_orig_mapmatched["gap_label_working"] == False]
print(gaplabel_false.nearest_valid_point_id.unique()) # none
gaplabel_false[['nearest_valid_point_id', 'nearest_valid_geometry', 'reason_no_nearest_valid_point_id_t']]

#%% simply update the geometry column to nearest_valid_geometry if needed
# no need for complex merges etc
gdf_orig_mapmatched['final_match_geometry'] = np.where(
    (gdf_orig_mapmatched['gap_label_working'] == False) & gdf_orig_mapmatched['nearest_valid_geometry'].notna(),
    gdf_orig_mapmatched['nearest_valid_geometry'],
    gdf_orig_mapmatched['match_geometry']
)
# set goemetry to new final column
gdf_orig_mapmatched.set_geometry('final_match_geometry', inplace=True)

# there will be some points with no geometry but that is ok (for now)
#%% do we need to update the final gap_label working?  once points have a nearest_valid_geometry the original gap_label now works
t = gdf_orig_mapmatched[gdf_orig_mapmatched['gap_label_working'] == False]
t[t['final_match_geometry'].isna()] # 199 points
#%% get total gap label points
gdf_orig_mapmatched['gap_label'].value_counts(dropna=False)
# 1904 last plus 1683 first = 3587
#%%
t[t['final_match_geometry'].notna()] # --> update gap_label_working for theres


# probably have to update nearest prev_point/nrearest next point too
# no we do not, because the meaningful prev/next points are marked as last/first --> invalid geometries have been updated with valid ones
# or they are simply invalid

#%% update gap_label_working column 
gdf_orig_mapmatched['final_gap_label_working'] = np.where(
    (gdf_orig_mapmatched['gap_label_working'] == False) & (gdf_orig_mapmatched['final_match_geometry'].notna()),
    True,
    gdf_orig_mapmatched['gap_label_working']
)
gdf_orig_mapmatched['final_gap_label_working'].value_counts(dropna=False)


#%% export gdf so that i can shelve VM and save credits
gdf_orig_mapmatched_p = gdf_orig_mapmatched.copy()
gdf_orig_mapmatched_p["is_matched"] = gdf_orig_mapmatched_p["is_matched"].astype(str)
gdf_orig_mapmatched_p["match_roadname"] = gdf_orig_mapmatched_p["match_roadname"].astype(str)

from shapely.wkt import dumps

gdf_orig_mapmatched_p["nearest_valid_geometry"] = gdf_orig_mapmatched_p["nearest_valid_geometry"].apply(
    lambda x: dumps(x) if x else None
)


gdf_orig_mapmatched_p.to_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/debugging/Ranui_attributes_all_mapmatched_final.parquet")
#%% 
import geopandas as gpd
gdf_orig_mapmatched = gpd.read_parquet("//tsclient/R/Paper2_LinkingTrajectories/Data/debugging/Ranui_attributes_all_mapmatched_final.parquet")








#%%###################### connect points ######################
#%% if final_gap_label_working is false, points cannot be connected














#%%#%% identifying which last and first to connect - they are in the correct order/ the point ids that are closest to one another
#%% this might be tedious, but is the best approach I can come up with right now
import pandas as pd
def get_odpairs(df): 
    """
    input df must be map-matched
    one df per df
    returns list of dfs, each containing an origin and its matching destination
    """
    lasts = df[df['inherited_gap_label'] == 'last'].copy()
    origin_destination_list = []

    for i in range(len(lasts)):
        origin = lasts.iloc[[i]].copy()
        origin['OriginDestination'] = 'origin'

        destination_id = origin['next_point'].values[0] 
        destination = df[df['point_id_t'] == destination_id].copy()
        # if neareast_valid_point_id is not NaN, replace destination id with this id - otherwise geometry is not mapmatched
        if destination['nearest_valid_point_id'].notna().any():
            # update destination_id
            destination_id = destination['nearest_valid_point_id'].values[0] 
            destination = df[df['point_id_t'] == destination_id].copy()

        destination['OriginDestination'] = 'destination'

        combined = pd.concat([origin, destination], ignore_index=True)
        origin_destination_list.append(combined)
      

    return origin_destination_list

#%% updated function
import pandas as pd

def get_odpairs_mtid(df): 
    """
    Input df must be map-matched and include a 'tid' column.
    Returns list of DataFrames, each with an origin and destination point (tid-wise).
    """
    origin_destination_list = []

    # Ensure it's grouped by trajectory ID
    for tid, group in df.groupby('tid'):
        group = group.sort_values('point_id_t')  # optional: ensure correct order

        lasts = group[group['inherited_gap_label'] == 'last'].copy()

        for i in range(len(lasts)):
            origin = lasts.iloc[[i]].copy()
            origin['OriginDestination'] = 'origin'

            destination_id = origin['next_point'].values[0]
            destination = group[group['point_id_t'] == destination_id].copy()

            # Handle nearest_valid_point_id if necessary
            if destination['nearest_valid_point_id'].notna().any():
                destination_id = destination['nearest_valid_point_id'].values[0]
                destination = group[group['point_id_t'] == destination_id].copy()

            if destination.empty:
                continue  # skip if no valid destination found

            destination['OriginDestination'] = 'destination'

            combined = pd.concat([origin, destination], ignore_index=True)
            origin_destination_list.append(combined)

    return origin_destination_list

#%%
def get_odpairs_mtid_odid(df): 
    """
    Input df must be map-matched and include a 'tid' column.
    Returns list of DataFrames, each with an origin and destination point (tid-wise), and adds a unique 'od_id'.
    """
    origin_destination_list = []
    od_counter = 0  # Unique OD pair counter

    for tid, group in df.groupby('tid'):
        group = group.sort_values('point_id_t')  # optional: ensure correct order

        lasts = group[group['inherited_gap_label'] == 'last'].copy()

        for i in range(len(lasts)):
            origin = lasts.iloc[[i]].copy()
            origin['OriginDestination'] = 'origin'

            destination_id = origin['next_point'].values[0]
            destination = group[group['point_id_t'] == destination_id].copy()

            if destination['nearest_valid_point_id'].notna().any():
                destination_id = destination['nearest_valid_point_id'].values[0]
                destination = group[group['point_id_t'] == destination_id].copy()

            if destination.empty:
                continue

            destination['OriginDestination'] = 'destination'

            combined = pd.concat([origin, destination], ignore_index=True)

            # Add unique od_id
            combined['od_id'] = f"{tid}_{origin['point_id_t'].values[0]}_{destination['point_id_t'].values[0]}"

            origin_destination_list.append(combined)
            od_counter += 1

    return origin_destination_list



#%%
origindestination_l = get_odpairs_mtid_odid(gdf_orig_mapmatched)

#%%
print(gdf_orig_mapmatched.cloaking.unique()) # sensitive! can't be - STILL
print(gdf_orig_mapmatched.is_matched.unique()) # can't be False
gdf_orig_mapmatched['match_geometry'].isnull().any() # can't be True
# --> look at input for od_pairs
# input is the map matched df, can have sensitive points at this stage as they have not been removed yet

# focus on geometry of map matched points for now

#%%
print('length of list', len(origindestination_l)) # 12,810 df?!
print(type(origindestination_l))
print('elements in list', type(origindestination_l[0]))

#%% 
print('number of points should be the same')
print(len(gdf_orig_mapmatched)) # 162,707  points
total_points = sum(len(df) for df in origindestination_l)
print(f"Total number of points: {total_points}") # 25,620 - less points

#%%
print(origindestination_l[0].od_id.unique()) # one id for the same od pair
origindestination_l[0] # only one destination origin pair - good


#%%
print(len(origindestination_l[0])) # 2 points
print(origindestination_l[0].uid.unique()) # one user
print(origindestination_l[0].tid.unique()) # one tid 

origindestination_l[0]['OriginDestination'].value_counts(dropna=False)
# one origin, one destination

#%%
print(len(origindestination_l[1])) # 2 points
print(origindestination_l[1].uid.unique()) # one user
print(origindestination_l[1].tid.unique()) # one tid 
origindestination_l[1]['OriginDestination'].value_counts(dropna=False)
#%%
print(len(origindestination_l[1234])) # 2 points
print(origindestination_l[1234].uid.unique()) # one user
print(origindestination_l[1234].tid.unique()) # one tid 
origindestination_l[1234]['OriginDestination'].value_counts(dropna=False)


# %%
counts = gdf_orig_mapmatched['inherited_gap_label'].value_counts(dropna=False)
print(counts) # why is there 31,474 firsts, but only 19,479 lasts

#%% can i check whether every first has a last assigned?
# thhe next step is pariging up origin destination pairs, i.e., each df in should have the length of 2
all_two = all(len(od_df) == 2 for od_df in origindestination_l)
print("All origin-destination pairs have exactly 2 rows:", all_two) # True, good

# If you want to know which ones don't:
not_two = [i for i, od_df in enumerate(origindestination_l) if len(od_df) != 2]
print("Indices with length not equal to 2:", not_two)

# seems to work even though number ofo 'first' and 'last' lavels are not the same


#%% must implement that origin and destination are not the same node

#%% origin and destination must have a valid geometry
od_pairs_df = pd.concat(origindestination_l, ignore_index=True)
od_pairs_df
#%%
print(od_pairs_df.cloaking.unique()) # sensitive! can't be
print(od_pairs_df.is_matched.unique()) # can't be False
od_pairs_df['match_geometry'].isnull().any() # can't be True
# --> look at input for od_pairs
# input is the map matched df, can have sensitive points at this stage as they have not been removed yet

#%%
print(len(od_pairs_df))
print(od_pairs_df.od_id.nunique()) # should be half of previous print statement
# check geometry
print(od_pairs_df.geometry) # match column as expected,
# some do not have a geometry! why?
#%%
missing_geom = od_pairs_df[od_pairs_df.geometry.isna()]
#%%%
print(missing_geom.geometry_failed.unique())
print(missing_geom.is_matched.unique()) # False and consecutive duplicate 
# consecutive duplicate should have a geometry
print(missing_geom.match_geometry.unique())

missing_geom # 2,029 out of 25,620 # geometry_failed is both True and False




#%%
#%% does valid rows work? because some of the origin destination pairs to not have a geometry
# also some of the inhgeridted gap_lable- are None. why? how? are those the onees with no geormetry perhaphs? what is going on??
# no others also have none geometry
# some have none geometry even though is_matched says conesecutive duplicate

# are any of them sensitive? shouldn't be. but I have seen some stop_ids

missing_geom.cloaking.unique() # sensitive! can't be




#%% might just run with it for now - then compare shortest path geometries
#%% run shortest path between first and last point
#%% Function that gives back the shortest path. It can have many origins and destinations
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
    origin = od_df[od_df['OriginDestination'] == 'origin']
    destination = od_df[od_df['OriginDestination'] == 'destination']
    
    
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
    # # list of nodes along the shortest path
    route = nx.shortest_path(graph_proj, source=closest_origin_node, target=closest_destination_node, weight='length')
    # Extract the nodes of the route
    route_nodes = nodes.loc[route] # gdf of nodes along the shortest path
    
    # debugging
    print('DEBUGGING')
    print(od_df.tid.unique())
    print(route)
    print(route_nodes)
    if route[0] == route[-1]:
        print("Origin and destination are the same node! Skipping.")
        return None  # for now



    # Create a LineString out of the route
    path = LineString(list(route_nodes.geometry.values))
    
    # result into  GeoDataFrame
    shortest_route = gpd.GeoDataFrame({'geometry': [path]}, geometry='geometry', crs=route_nodes.crs)  # or 'EPSG:2193' if in meters, # FINAL SHORTEST PATH
    
    # add attributes of points to connect
    shortest_route['uid'] = origin['uid'].unique()[0]
    shortest_route['tid'] = origin['tid'].unique()[0]
    shortest_route['origin_point_id_t'] = origin['point_id_t'].unique()[0]
    shortest_route['destination_point_id_t'] = destination['point_id_t'].unique()[0]
    shortest_route['shortest_path_id_od'] = shortest_route['origin_point_id_t'].astype('str') + '_' + shortest_route['destination_point_id_t'].astype('str') + '_' + shortest_route['uid']
    shortest_route['origin_point_id'] = origin['point_id'].unique()[0]
    shortest_route['destination_point_id'] = origin['point_id'].unique()[0]
    
    shortest_route['origin_match_geometry'] = origin['match_geometry'].unique()[0]
    shortest_route['destination_match_geometry'] = destination['match_geometry'].unique()[0]
    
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
    
    return(shortest_route) 

#%%
routes_l = []
for i in origindestination_l:
    route = shortest_path(i)
    routes_l.append(route)

