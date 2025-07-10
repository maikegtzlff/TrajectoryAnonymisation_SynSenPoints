# %%
# Merge the mapmatched tracks with the matched_data to have mapmatched data and all the pollution data
import pickle
import geopandas as gpd
with open('R:/Paper2_LinkingTrajectories/scripts/Segmentation_Kim_Sophie\output_Maike\linux/ubuntu_onetid_ngapipi_mapmatched_r50.pkl', 'rb') as f:
    mapmatched_data = pickle.load(f)
mapmatched_data

#%% Converting the mapmatched data to a gdf, handling invalid geometries
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

# Get the raw geometry list
raw_geoms = mapmatched_data['track_id']['match_geometry']

# Replace -9999 with None (null geometry)
cleaned_geoms = [g if isinstance(g, Point) else None for g in raw_geoms]

# Build the full DataFrame (keeping all rows)
mapmatched_data_df = {
    'filter_xy_tuple': mapmatched_data['track_id']['filter_xy_tuple'],
    'match_xy_tuple': mapmatched_data['track_id']['match_xy_tuple'],
    'match_geometry': cleaned_geoms,
    'match_distance': mapmatched_data['track_id']['match_distance']
}

# Create GeoDataFrame with possibly-null geometries
mapmatched_data_gdf = gpd.GeoDataFrame(mapmatched_data_df, geometry='match_geometry', crs="EPSG:4326")

mapmatched_data_gdf['geometry_failed'] = mapmatched_data_gdf['match_geometry'].isna()
mapmatched_data_gdf[mapmatched_data_gdf['geometry_failed']]



#%% Merge the mapmatched with the pollution data on filter_xy tuple which are the original coordinates
import ast
#Split the filter_xy_tuple into latitude and longitude
mapmatched_data_gdf['LONGITUDE_raw'], mapmatched_data_gdf['LATITUDE_raw'] = zip(*mapmatched_data_gdf['filter_xy_tuple'])
print(mapmatched_data_gdf.head())
mapmatched_data_gdf[mapmatched_data_gdf['geometry_failed']]



#%%Merge mapmatched_data_gdf and matched_data on filter_xy_tuple
gdf_orig = gpd.read_parquet("R:/Paper2_LinkingTrajectories/Data/output/cloaked/onetid/u_c_i_test_tid.parquet")

# add a filter_xy_tuple to matched_data based on the LONGITUDE AND LATITUDE COLUMN (allow for joining dataframes later)
gdf_orig["filter_xy_tuple"] = list(zip(gdf_orig["lng_4326"],gdf_orig["lat_4326"]))
gdf_orig.head()


#%% Join mapmatched_data_gdf and matched_data on filter_xy_tuple
#mapmatched_pollution_data = gdf_orig.merge(mapmatched_data_gdf, on = 'filter_xy_tuple', how = 'left') # geometry of original df, want matched geometry (I think)
mapmatched_pollution_data = mapmatched_data_gdf.merge(gdf_orig, on = 'filter_xy_tuple', how = 'left') # geometry of mapmacthed points
print(mapmatched_pollution_data.columns)
mapmatched_pollution_data.explore(tiles="CartoDB positron")

#%%
mapmatched_pollution_data.head()



#%% look at sensitive points (i.e., remove)
mapmatched_pollution_data.cloaking.unique() # array([None, 'sensitive'], dtype=object)



#%% look for points to connect - must be mapmatched
print(mapmatched_pollution_data.gap_label.unique()) # array([None, 'last', 'first'], dtype=object)
mapmatched_pollution_data[mapmatched_pollution_data["gap_label"].notna()]

#%% what if points that connects has not been map matched?
import pandas as pd
import numpy as np

# Step 1: Split into invalid rows (need nearest point)
invalid_rows = mapmatched_pollution_data[
    mapmatched_pollution_data["gap_label"].notna() &
    mapmatched_pollution_data["geometry_failed"]
]

# Step 2: Valid rows must have:
# - geometry_failed == False
# - cloaking == None (not 'sensitive', case-insensitive)
valid_rows = mapmatched_pollution_data[
    (mapmatched_pollution_data["geometry_failed"] == False) &
    (mapmatched_pollution_data["cloaking"].isna())
][["point_id_t"]].reset_index(drop=True)

valid_point_ids = valid_rows["point_id_t"].values.astype(int)

# Step 3: Define nearest function
def find_nearest_valid_point_id(row, valid_ids):
    if len(valid_ids) == 0:
        return np.nan
    diffs = np.abs(valid_ids - row["point_id_t"])
    return valid_ids[np.argmin(diffs)]

# Step 4: Apply the function
mapmatched_pollution_data.loc[invalid_rows.index, "nearest_valid_point_id"] = invalid_rows.apply(
    lambda row: find_nearest_valid_point_id(row, valid_point_ids),
    axis=1
)

#%%
mapmatched_pollution_data[mapmatched_pollution_data["nearest_valid_point_id"].notna()]
#%% assign gap label to new point
# Ensure the column exists
mapmatched_pollution_data["inherited_gap_label"] = None

# For each row with a nearest_valid_point_id, assign its gap_label to the target row
for _, row in mapmatched_pollution_data[
    mapmatched_pollution_data["nearest_valid_point_id"].notna()
].iterrows():
    gap_label = row["gap_label"]
    target_pid = row["nearest_valid_point_id"]
    
    if pd.notna(gap_label):
        mapmatched_pollution_data.loc[
            mapmatched_pollution_data["point_id_t"] == target_pid,
            "inherited_gap_label"
        ] = gap_label

#%%
mapmatched_pollution_data[mapmatched_pollution_data["inherited_gap_label"].notna()]

#%% finalising gap_labels
# Make sure all relevant columns exist
if "inherited_gap_label" not in mapmatched_pollution_data.columns:
    mapmatched_pollution_data["inherited_gap_label"] = None

# Define the condition mask explicitly
mask = (
    mapmatched_pollution_data["inherited_gap_label"].isna() &
    mapmatched_pollution_data["gap_label"].notna() &
    (mapmatched_pollution_data["geometry_failed"] == False)
)

# Apply the update
mapmatched_pollution_data.loc[mask, "inherited_gap_label"] = mapmatched_pollution_data.loc[mask, "gap_label"]

mapmatched_pollution_data[mapmatched_pollution_data["inherited_gap_label"].notna()]


#%% identifying which last and first to connect - they are in the correct order/ the point ids that are closest to one another


#%% run shortest path between first and last point