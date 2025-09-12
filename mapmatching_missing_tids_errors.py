#%%
import pandas as pd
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

#%%
combined_df.error.unique()

#%% # Extract mm_fail
import re

def extract_mm_fail(err):
    if err == 'Request failed: float division by zero':
        return 'float division by zero'
    match = re.search(r"'code': '([^']+)'", err)
    return match.group(1) if match else None

combined_df['mm_fail'] = combined_df['error'].apply(extract_mm_fail)

combined_df.head()
# float division by zero
# invalidOptions = Number of coordinates needs to be at least two
# NoMatch = Could not match the trace
# NoSegment = Could not find a matching segment for any coordinate

#%% print
len(combined_df) # 4984 tids have not been map-matched, plus the ones still running on VM4


#%% look at these trajectories
import geopandas as gpd
from pathlib import Path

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
combined_gdf['tid_subid'].head() 
#%% join info on why map-matching was not succesful to df
combined_gdf = combined_gdf.merge(combined_df, on='tid_subid', how='left')
combined_gdf.head()

#%%
# Get counts as percentages
mm_fail_percent = combined_gdf['mm_fail'].value_counts(normalize=True) * 100

# Round to 2 decimals
mm_fail_percent = mm_fail_percent.round(2)

print(mm_fail_percent)


#%%
# Get unique mm_fail values
mm_fail_values = combined_gdf['mm_fail'].unique()

# Create a dictionary of DataFrames for each mm_fail value
dfs_by_fail = {val: combined_gdf[combined_gdf['mm_fail'] == val].copy() for val in mm_fail_values}

# Example: access the DataFrame for 'NoMatch'
no_match_df = dfs_by_fail.get('NoMatch')

print(no_match_df.shape)

# Iterate over all failure types
for fail_type, df in dfs_by_fail.items():
    print(f"{fail_type}: {len(df)} rows")

list(dfs_by_fail.keys())

#%%
float_div_df = dfs_by_fail['float division by zero']
no_match_df = dfs_by_fail['NoMatch']
no_segment_df = dfs_by_fail['NoSegment']
invalid_options_df = dfs_by_fail['InvalidOptions']

#%% InvalidOptions aka each tid must only have one record
# total unique tids
total_tids = invalid_options_df['tid_subid'].nunique()

# number of tids that occur more than once
duplicate_tids = (invalid_options_df['tid_subid'].value_counts() > 1).sum()

# percentage
percentage_duplicates = (duplicate_tids / total_tids) * 100

print(f"Percentage of tid_subid values with count > 1: {percentage_duplicates:.2f}%")

#%% split InvalidOptions into two
# Add a column with the count per tid_subid
invalid_options_df['tid_count'] = (
    invalid_options_df['tid_subid']
    .map(invalid_options_df['tid_subid'].value_counts())
)
invalid_options_df

#%%
valid_invalid_options_df = invalid_options_df[invalid_options_df['tid_count'] == 1].copy()
invalid_options_df      = invalid_options_df[invalid_options_df['tid_count'] > 1].copy()

print(invalid_options_df[['tid_subid','tid_count']].head())
print(valid_invalid_options_df[['tid_subid','tid_count']].head())


#%% export the valid_invalid ones
output_folder = r"D:\paper2\Data\Output\cloaking_2sig_100150\valid_unsuccesful_mapmatching_tid"
out_file = os.path.join(output_folder, "valid_invalid_options_df.parquet")
valid_invalid_options_df.to_parquet(out_file)


#%% look at the invalid invalid options
invalid_options_df.head()
# map-matching would run this bi tid_subid - those are the files I feed the OSRM algorithm
#%%
len(invalid_options_df) # 5095 tids that have more than one point but can't be map-matched
#%% look at the distances between the trajectors points
invalid_options_df.columns
#%%
invalid_options_df['cloaking'].value_counts() # all of the tids are sensitive --> i.e. will be cloaked anyway


#%%
combined_gdf['cloaking'].value_counts() # all of the tids are sensitive --> i.e. will be cloaked anyway
