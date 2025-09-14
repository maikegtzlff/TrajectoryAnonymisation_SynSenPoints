#%%
import pandas as pd
import geopandas as gpd

from pathlib import Path



#%%
# Root folder
root_folder = Path(r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files")

# Find all error_log.csv files recursively
csv_files = list(root_folder.rglob("error_log.csv"))

# Read and concatenate all CSVs into one DataFrame
dfs = [pd.read_csv(f) for f in csv_files]
combined_df = pd.concat(dfs, ignore_index=True)

print(f"Loaded {len(csv_files)} error_log files. Combined shape: {combined_df.shape}")


#%%
combined_df.columns
#%%
# seperate tid column
combined_df['tid_subid'] = combined_df['file'].str.extract(r'cloakedannotated_traj_tid_(.+)\.parquet')
combined_df.head()


#%% print
len(combined_df) # 5875 tids have not been map-matched, 


#%% look at these trajectories
# Folder with all parquet gdfs
gdf_folder = Path(r"D:\paper2\Data\Output\cloaking_2sig_100150\traj_cloaked_annotated_tid")

# List of filenames you want to load (from combined_df['file'])
files_to_load = set(combined_df['file'])

# Prepare list to collect gdfs
gdfs = []

# Iterate over parquet files in folder
for p in gdf_folder.glob("*.parquet"):
    if p.name in files_to_load:
        gdf = gpd.read_parquet(p)
        gdfs.append(gdf)

# Concatenate into one GeoDataFrame
combined_gdf = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True))

print(f"Loaded {len(gdfs)} parquet files. Combined GeoDataFrame shape: {combined_gdf.shape}")


#%%
#%%
print(len(combined_gdf))
combined_gdf.point_id.nunique()

#%%
combined_gdf.columns
#%% (2a1) check for duplicates based on the merge keys
duplicates_in_orig = combined_gdf[combined_gdf.duplicated(subset=['point_id', 'lat_4326', 'lng_4326' , 'tid'], keep=False)]
duplicates_in_orig # 6 rows, duplicates of two --> 3 duplicate entries based on point id, filter xy and tid

duplicate_key_counts = duplicates_in_orig.groupby(['point_id', 'lat_4326', 'lng_4326', 'tid']).size()
print(duplicate_key_counts[duplicate_key_counts > 1])

combined_gdf_deduped = combined_gdf.drop_duplicates(subset=['point_id', 'lat_4326', 'lng_4326', 'tid'], keep='first')
print('len before:', len(combined_gdf))              
print('len after', len(combined_gdf_deduped))     


#%%
combined_gdf_deduped['cloaking'].value_counts(dropna=False)



#%% some f the tids are sensitive --> i.e. will be cloaked anyway
# Count of each value including NaN - important to count NaN, because non-sensitive are NaN
counts = combined_gdf['cloaking'].value_counts(dropna=False)

# Percentage of each value
percentages = combined_gdf['cloaking'].value_counts(dropna=False, normalize=True) * 100

# Combine into a single DataFrame
summary = pd.DataFrame({
    'count': counts,
    'percent': percentages.round(2)  
})

summary



#%% is there tids that only have sensitive points
# Group by tid_subid and get unique cloaking values for each group
unique_cloaking_per_tid = combined_gdf.groupby('tid_subid')['cloaking'].unique()

# Check which tid_subid have only 'sensitive'
only_sensitive = unique_cloaking_per_tid[unique_cloaking_per_tid.apply(lambda x: set(x) == {'sensitive'})]
only_sensitive

#%%
tid_only_sensitive = combined_gdf[combined_gdf['tid_subid'].isin(only_sensitive.index)]
tid_only_sensitive
#%%
tid_only_sensitive.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\valid_unsuccesful_mapmatching_tid\tids_wSensitiveptsonly/tids_only_sensitive.parquet", index=False)

#%%
combined_gdf_ns = combined_gdf[~combined_gdf['tid_subid'].isin(only_sensitive.index)]

#%% look at tids with only one point
tid_counts = combined_gdf_ns['tid_subid'].value_counts()

# Get tid_subid that occur exactly once
tid_once = tid_counts[tid_counts == 1].index

# Subset the GeoDataFrame
combined_gdf_ns_once = combined_gdf_ns[combined_gdf_ns['tid_subid'].isin(tid_once)]

print(f"Number of tid_subid occurring exactly once: {len(tid_once)}")

#%%
combined_gdf_ns_once.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\valid_unsuccesful_mapmatching_tid\\tids_onePointOnly/tids_OnePtonly.parquet", index=False)

#%% unsuccesuflly map-matched trajectories to look into
combined_gdf_ns_o1 = combined_gdf_ns[~combined_gdf_ns['tid_subid'].isin(tid_once)]
print(len(combined_gdf_ns_o1))
print(combined_gdf_ns_o1.tid_subid.nunique())


#%%
#%% join info on why map-matching was not succesful to df
combined_gdf_ns_o1 = combined_gdf_ns_o1.merge(combined_df, on='tid_subid', how='left')
combined_gdf_ns_o1.head()
#%% # Extract mm_fail
import re

print(combined_gdf_ns_o1.error.unique())

def extract_mm_fail(err):
    if err == 'Request failed: float division by zero':
        return 'float division by zero'
    match = re.search(r"'code': '([^']+)'", err)
    return match.group(1) if match else None

combined_gdf_ns_o1['mm_fail'] = combined_gdf_ns_o1['error'].apply(extract_mm_fail)

combined_gdf_ns_o1.head()
# float division by zero
# invalidOptions = Number of coordinates needs to be at least two
# NoMatch = Could not match the trace
# NoSegment = Could not find a matching segment for any coordinate


#%% # Count of each mm_fail value (including NaN if any)
counts = combined_gdf_ns_o1['mm_fail'].value_counts(dropna=False)

# Percentage of each mm_fail value
percentages = combined_gdf_ns_o1['mm_fail'].value_counts(dropna=False, normalize=True) * 100

# Combine into a single DataFrame
summary = pd.DataFrame({
    'count': counts,
    'percent': percentages.round(2)  # round to 2 decimals
})

print(summary)


#%% split by error message
# Get unique mm_fail values
mm_fail_values = combined_gdf_ns_o1['mm_fail'].unique()

# Create a dictionary of DataFrames for each mm_fail value
dfs_by_fail = {val: combined_gdf_ns_o1[combined_gdf_ns_o1['mm_fail'] == val].copy() for val in mm_fail_values}
list(dfs_by_fail.keys())

# dfs_by_fail['float division by zero']
# dfs_by_fail['NoMatch']
# dfs_by_fail['NoSegment']
# dfs_by_fail['InvalidOptions']

#%% look at number of points per trajectory in InValidOptions
print(dfs_by_fail['InvalidOptions']['tid_subid'].value_counts().min()) # min 2, aka at least two
print(dfs_by_fail['InvalidOptions']['tid_subid'].value_counts().median()) 
print(dfs_by_fail['InvalidOptions']['tid_subid'].value_counts().max()) 

#%%
pd.set_option('display.max_columns', None)
dfs_by_fail['InvalidOptions'].head()

#%%
InvalidOptions_unique_geom_counts = dfs_by_fail['InvalidOptions'].groupby('tid_subid')['geometry'].nunique()
InvalidOptions_unique_geom_counts = InvalidOptions_unique_geom_counts.reset_index().rename(columns={'geometry': 'unique_geometry_count'})
print(InvalidOptions_unique_geom_counts.unique_geometry_count.min())
print(InvalidOptions_unique_geom_counts.unique_geometry_count.median())
print(InvalidOptions_unique_geom_counts.unique_geometry_count.max())
# Answer: even though there are multiple points in a tid, they all have the same geometry

print(dfs_by_fail['InvalidOptions'].dist_m_subid.unique())
# which explains the 0 dist to next/prev point in sub tid
#%%
duration_per_tid = dfs_by_fail['InvalidOptions'].groupby('tid_subid')['unix_timestamp'].agg(lambda x: x.max() - x.min())
duration_per_tid_df = duration_per_tid.reset_index().rename(columns={'unix_timestamp': 'duration_seconds'})
dfs_by_fail['InvalidOptions'] = dfs_by_fail['InvalidOptions'].merge(duration_per_tid_df, on='tid_subid', how='left')
print(dfs_by_fail['InvalidOptions'].duration_seconds.min())
print((dfs_by_fail['InvalidOptions'].duration_seconds.median())/60)
print((dfs_by_fail['InvalidOptions'].duration_seconds.max()/60))




#%% float division by zero problem
# Sort by tid_subid and timestamp if needed
dfs_by_fail['float division by zero'] = dfs_by_fail['float division by zero'].sort_values(['tid_subid', 'unix_timestamp'])

# Function to check consecutive duplicates
def has_consecutive_duplicates(geom_series):
    return (geom_series.shift() == geom_series).any()

# Apply per tid_subid
consec_duplicates = dfs_by_fail['float division by zero'].groupby('tid_subid')['geometry'].apply(has_consecutive_duplicates)

# Convert to DataFrame
consec_duplicates_df = consec_duplicates.reset_index().rename(columns={'geometry': 'has_consec_duplicates'})

consec_duplicates_df.head() # indicates which trajectory has consecuive duplicates

#%%
print(len(dfs_by_fail['float division by zero']))

print(dfs_by_fail['float division by zero'].tid_subid.nunique())
print(len(consec_duplicates_df))

#%%
counts = consec_duplicates_df['has_consec_duplicates'].value_counts()
percentages = consec_duplicates_df['has_consec_duplicates'].value_counts(normalize=True) * 100

# Combine into a DataFrame
summary = pd.DataFrame({
    'count': counts,
    'percent': percentages.round(2)
})

print(summary)



#%% add new columns to mark consecutive duplicates
# Initialize new columns
dfs_by_fail['float division by zero']['consecutive_duplicate'] = False
dfs_by_fail['float division by zero']['duplicate_point_ids'] = None

# Function to mark consecutive duplicates within a tid_subid
def mark_consec(sub_df):
    geom = sub_df['geometry'].tolist()
    point_ids = sub_df['point_id'].tolist()
    
    dup_flags = [False] * len(sub_df)
    dup_point_ids_list = [None] * len(sub_df)
    
    i = 0
    while i < len(geom) - 1:
        # Compare geometries using .equals()
        if geom[i].equals(geom[i+1]):
            start = i
            end = i + 1
            while end + 1 < len(geom) and geom[end+1].equals(geom[i]):
                end += 1
            for j in range(start, end+1):
                dup_flags[j] = True
                dup_point_ids_list[j] = point_ids[start:end+1]
            i = end + 1
        else:
            i += 1
    
    sub_df['consecutive_duplicate'] = dup_flags
    sub_df['duplicate_point_ids'] = dup_point_ids_list
    return sub_df


# Apply per tid_subid
dfs_by_fail['float division by zero'] = dfs_by_fail['float division by zero'].groupby('tid_subid', group_keys=False).apply(mark_consec)
dfs_by_fail['float division by zero'] = dfs_by_fail['float division by zero'].reset_index(drop=True)

# Check results
print(len(dfs_by_fail['float division by zero']))
pd.set_option('display.max_colwidth', None)
dfs_by_fail['float division by zero'][['tid_subid','point_id_t','geometry','consecutive_duplicate','duplicate_point_ids']].head(20)




#%% drop duplicate point geometries for now
pd.reset_option('display.max_colwidth')
print(dfs_by_fail['float division by zero'].tid_subid.nunique())
print(len(dfs_by_fail['float division by zero']))

dfs_by_fail_fltDivZero_rerun = dfs_by_fail['float division by zero'].groupby('tid_subid', group_keys=False).apply(
    lambda df: df.drop_duplicates(subset='duplicate_point_ids', keep='first')
).reset_index(drop=True)


print(dfs_by_fail_fltDivZero_rerun.tid_subid.nunique())
print(len(dfs_by_fail_fltDivZero_rerun))
dfs_by_fail_fltDivZero_rerun

#%% are there now tid with only one point?
single_tid_count = (dfs_by_fail_fltDivZero_rerun['tid_subid']
                    .value_counts()
                    .eq(1)           # True where count == 1
                    .sum()           # number of True values
                   )

print(single_tid_count) # 369
#%%
# Count how many rows each tid_subid has
counts = dfs_by_fail_fltDivZero_rerun.groupby('tid_subid')['tid_subid'].transform('size')

# Split into two DataFrames
dfs_by_fail_fltDivZero_rerun_more_than_one_pt = dfs_by_fail_fltDivZero_rerun[counts > 1].copy()
dfs_by_fail_fltDivZero_rerun_only_one_ptgeom = dfs_by_fail_fltDivZero_rerun[counts == 1].copy()


#%%
dfs_by_fail_fltDivZero_rerun_only_one_ptgeom.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccesful_mapmatching_tid_valid\tids_onePointOnly/tids_OnePtonly_afterRmv_ConsDupl.parquet", index=False)

#%% must be by tid for map matching
import os

out_folder = r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccessuful_mapmatching_tid_rerun"

for tid, group in dfs_by_fail_fltDivZero_rerun_more_than_one_pt.groupby('tid_subid'):
    # Construct file name
    file_name = f"DivZeorDuplRmvd_{tid}.parquet"
    file_path = os.path.join(out_folder, file_name)
    
    # Write to Parquet
    group.to_parquet(file_path, index=False)


#%% and as backup to find consecutive duplicates again
dfs_by_fail_fltDivZero_rerun_more_than_one_pt.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccesful_mapmatching_tid_valid_consecduplookup/dfs_by_fail_fltDivZero_rerun_more_than_one_pt.parquet")





#%% NoMatch vs NoSegment
# dfs_by_fail['NoMatch']
# dfs_by_fail['NoSegment']



# NoMatch
# points far apart?
print(dfs_by_fail['NoMatch'].tid_subid.nunique()) # 525 tid
print(len(dfs_by_fail['NoMatch'])) # 3,141 points

# NoSegment
# GPS-points are off-road or outside the OSM data dounloaded
print(dfs_by_fail['NoSegment'].tid_subid.nunique()) # 26 tid
print(len(dfs_by_fail['NoSegment'])) # 2,309 points

#%%
import geopandas as gpd
import folium, tempfile, webbrowser, os
import matplotlib.cm as cm
import matplotlib.colors as colors

gdf = dfs_by_fail['NoSegment']   # your GeoDataFrame

# Make sure it’s in WGS84 (lon/lat)
if gdf.crs is None:
    gdf = gdf.set_crs(epsg=4326)
elif gdf.crs.to_epsg() != 4326:
    gdf = gdf.to_crs(epsg=4326)

# Map centre
minx, miny, maxx, maxy = gdf.total_bounds
center = [(miny + maxy) / 2, (minx + maxx) / 2]

# --- Colour mapping for 'cloaking' ---
cloaking_vals = gdf['cloaking'].astype(str)
unique_vals = cloaking_vals.unique()

cmap = cm.get_cmap('tab10', len(unique_vals))      # choose a colour palette
norm = colors.Normalize(vmin=0, vmax=len(unique_vals)-1)
val_to_color = {val: colors.to_hex(cmap(norm(i)))
                for i, val in enumerate(unique_vals)}

# Create the map
m = folium.Map(location=center, zoom_start=13, tiles='CartoDB positron')

# Add every point coloured by cloaking
for _, row in gdf.iterrows():
    pt = row.geometry
    col = val_to_color[str(row['cloaking'])]
    folium.CircleMarker(
        location=(pt.y, pt.x),
        radius=4,
        color=col,
        fill=True,
        fill_color=col,
        fill_opacity=0.8
    ).add_to(m)

legend_html = """
<div style="
    position: fixed;
    bottom: 50px; left: 50px; width: 150px; z-index:9999;
    background-color:white;
    border:2px solid grey; padding: 10px;
    font-size:14px;
">
<b>Cloaking</b><br>
""" + "<br>".join(
    f'<i style="background:{val_to_color[str(v)]};'
    f'width:12px;height:12px;display:inline-block;"></i> {v}'
    for v in unique_vals
) + "</div>"

m.get_root().html.add_child(folium.Element(legend_html))

# Open in your default web browser
tmp = tempfile.NamedTemporaryFile(prefix="map_", suffix=".html", delete=False)
tmp.close()
m.save(tmp.name)
webbrowser.open('file://' + os.path.realpath(tmp.name))

#%% points are off-road, no map-matching feasible
dfs_by_fail['NoSegment'].to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccesful_mapmatching_tid_valid\tids_NoSegment/tids_NoSegment.parquet")



#%%
gdf = dfs_by_fail['NoMatch']   # your GeoDataFrame

# Make sure it’s in WGS84 (lon/lat)
if gdf.crs is None:
    gdf = gdf.set_crs(epsg=4326)
elif gdf.crs.to_epsg() != 4326:
    gdf = gdf.to_crs(epsg=4326)

# Map centre
minx, miny, maxx, maxy = gdf.total_bounds
center = [(miny + maxy) / 2, (minx + maxx) / 2]

# --- Colour mapping for 'cloaking' ---
cloaking_vals = gdf['cloaking'].astype(str)
unique_vals = cloaking_vals.unique()

cmap = cm.get_cmap('tab10', len(unique_vals))      # choose a colour palette
norm = colors.Normalize(vmin=0, vmax=len(unique_vals)-1)
val_to_color = {val: colors.to_hex(cmap(norm(i)))
                for i, val in enumerate(unique_vals)}

# Create the map
m = folium.Map(location=center, zoom_start=13, tiles='CartoDB positron')

# Add every point coloured by cloaking
for _, row in gdf.iterrows():
    pt = row.geometry
    col = val_to_color[str(row['cloaking'])]
    folium.CircleMarker(
        location=(pt.y, pt.x),
        radius=4,
        color=col,
        fill=True,
        fill_color=col,
        fill_opacity=0.8
    ).add_to(m)

legend_html = """
<div style="
    position: fixed;
    bottom: 50px; left: 50px; width: 150px; z-index:9999;
    background-color:white;
    border:2px solid grey; padding: 10px;
    font-size:14px;
">
<b>Cloaking</b><br>
""" + "<br>".join(
    f'<i style="background:{val_to_color[str(v)]};'
    f'width:12px;height:12px;display:inline-block;"></i> {v}'
    for v in unique_vals
) + "</div>"

m.get_root().html.add_child(folium.Element(legend_html))


# Open in your default web browser
tmp = tempfile.NamedTemporaryFile(prefix="map_", suffix=".html", delete=False)
tmp.close()
m.save(tmp.name)
webbrowser.open('file://' + os.path.realpath(tmp.name))

#%% look at distances between points
print(dfs_by_fail['NoMatch'].dist_m_subid.min())
print(dfs_by_fail['NoMatch'].dist_m_subid.median())
print(dfs_by_fail['NoMatch'].dist_m_subid.max())
#%%
import matplotlib.pyplot as plt

series = dfs_by_fail['NoMatch']['dist_m_subid']

plt.figure(figsize=(8,5))
plt.hist(series.dropna(), bins=30, edgecolor='black')
plt.xlabel('dist_m_subid')
plt.ylabel('Frequency')
plt.title('Histogram of dist_m_subid')
plt.show()

#%% and in km
import matplotlib.pyplot as plt

series_km = dfs_by_fail['NoMatch']['dist_m_subid'] / 1000  # convert m → km

plt.figure(figsize=(8,5))
plt.hist(series_km.dropna(), bins=30, edgecolor='black')
plt.xlabel('Distance (km)')
plt.ylabel('Frequency')
plt.title('Histogram of dist_m_subid (km)')
plt.show()

#%% look at distances under 5k
import matplotlib.pyplot as plt

# Convert to km
series_km = dfs_by_fail['NoMatch']['dist_m_subid'] / 1000

# Keep only distances under 5 km
series_km_under5 = series_km[series_km < 5]

plt.figure(figsize=(8,5))
plt.hist(series_km_under5.dropna(), bins=30, edgecolor='black')
plt.xlabel('Distance (km)')
plt.ylabel('Frequency')
plt.title('Histogram of dist_m_subid (km) — distances < 5 km')
plt.show()

#%%
series_m = dfs_by_fail['NoMatch']['dist_m_subid']

# Filter distances under 1 km (1000 m)
series_under1k = series_m[series_m < 500]

plt.figure(figsize=(8,5))
plt.hist(series_under1k.dropna(), bins=25, edgecolor='black')
plt.xlabel('Distance (m)')
plt.ylabel('Frequency')
plt.title('Histogram of dist_m_subid (m) — distances < 500 m')
plt.show()

#%%
under_25m = (dfs_by_fail['NoMatch']['dist_m_subid'] < 25).sum()
total = len(dfs_by_fail['NoMatch'])
print(f"{under_25m} out of {total} NoMatch points are under 25 m ({under_25m/total*100:.1f}%)")

#%%
zero_dist_count = (dfs_by_fail['NoMatch']['dist_m_subid'] == 0).sum()
print(f"Number of NoMatch points with distance 0: {zero_dist_count}")

total = len(dfs_by_fail['NoMatch'])
print(f"Proportion with distance 0: {zero_dist_count/total*100:.1f}%")






##%% look for consecutive duplicates because there are a lot of 0 distances
consec_duplicates = dfs_by_fail['NoMatch'].groupby('tid_subid')['geometry'].apply(has_consecutive_duplicates)

# Convert to DataFrame
consec_duplicates_df = consec_duplicates.reset_index().rename(columns={'geometry': 'has_consec_duplicates'})

percentages = consec_duplicates_df['has_consec_duplicates'].value_counts(normalize=True) * 100

# Combine into a DataFrame
summary = pd.DataFrame({
    'count': counts,
    'percent': percentages.round(2)
})

print(summary)

# Initialize new columns
dfs_by_fail['NoMatch']['consecutive_duplicate'] = False
dfs_by_fail['NoMatch']['duplicate_point_ids'] = None

# Apply per tid_subid
dfs_by_fail['NoMatch'] = dfs_by_fail['NoMatch'].groupby('tid_subid', group_keys=False).apply(mark_consec)
dfs_by_fail['NoMatch'] = dfs_by_fail['NoMatch'].reset_index(drop=True)

# Check results
print(len(dfs_by_fail['NoMatch']))
pd.set_option('display.max_colwidth', None)
dfs_by_fail['NoMatch'][['tid_subid','point_id_t','geometry','consecutive_duplicate','duplicate_point_ids']].head(20)

#%% drop duplicate point geometries for now
pd.reset_option('display.max_colwidth')
print(dfs_by_fail['NoMatch'].tid_subid.nunique())
print(len(dfs_by_fail['NoMatch']))

NoMatch_fltDivZero_rerun = dfs_by_fail['NoMatch'].groupby('tid_subid', group_keys=False).apply(
    lambda df: df.drop_duplicates(subset='duplicate_point_ids', keep='first')
).reset_index(drop=True)


print(NoMatch_fltDivZero_rerun.tid_subid.nunique())
print(len(NoMatch_fltDivZero_rerun))
NoMatch_fltDivZero_rerun
#%% are there now tid with only one point?
single_tid_count = (NoMatch_fltDivZero_rerun['tid_subid']
                    .value_counts()
                    .eq(1)           # True where count == 1
                    .sum()           # number of True values
                   )

print(single_tid_count) # 369







#%% remove the tids with only one point from the rerun
# Count how many rows each tid_subid has
counts = NoMatch_fltDivZero_rerun.groupby('tid_subid')['tid_subid'].transform('size')

# Split into two DataFrames
NoMatch_fltDivZero_rerun_more_than_one_pt = NoMatch_fltDivZero_rerun[counts > 1].copy()
NoMatch_fltDivZero_rerun_only_one_ptgeom = NoMatch_fltDivZero_rerun[counts == 1].copy()


#%%
NoMatch_fltDivZero_rerun_only_one_ptgeom.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccesful_mapmatching_tid_valid\tids_onePointOnly/tids_OnePtonly_afterRmv_ConsDupl_NoMatch.parquet", index=False)

#%% must be by tid for map matching
import os

out_folder = r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccessuful_mapmatching_tid_rerun"

for tid, group in NoMatch_fltDivZero_rerun_more_than_one_pt.groupby('tid_subid'):
    # Construct file name
    file_name = f"NoMatch_DivZeorDuplRmvd_{tid}.parquet"
    file_path = os.path.join(out_folder, file_name)
    
    # Write to Parquet
    group.to_parquet(file_path, index=False)


#%% and as backup to find consecutive duplicates again
NoMatch_fltDivZero_rerun_more_than_one_pt.to_parquet(r"D:\paper2\Data\Output\cloaking_2sig_100150\unsuccessful_mapmatching_tid_rerun_consecduplookup/NoMatch_dfs_by_fail_fltDivZero_rerun_more_than_one_pt.parquet")


#%% LOOK AT ERROR LOG OF RERUN

import pandas as pd

file_path = r"D:\paper2\Data\Output\cloaking_2sig_100150\map_matched_missing_files\mapmatched_folderRerun\user_output\error_log.csv"

# Read the CSV into a DataFrame
df = pd.read_csv(file_path)

# Optional: check the first few rows
print(df.head())

#%%

# Value counts
counts = df['error'].value_counts(dropna=False)  # include NaNs if any
print("Counts:\n", counts)

# Percentages
percentages = df['error'].value_counts(normalize=True, dropna=False) * 100
print("\nPercentages:\n", percentages)
