#%% load libraries
import geopandas as gpd

#%% load data
traj_mapmatched = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_mapmatchedOnly.parquet')
traj_cloaked = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_CLOAKED.parquet')
traj_filled_release = gpd.read_parquet(r'E:\paper2\Data\shortestpath_output\syntheticTrajPoints/traj_filled_RELEASE.parquet')

print('traj_mapmatched', traj_mapmatched.crs)           #WGS84
print('traj_cloaked', traj_cloaked.crs)                 #WGS84
print('traj_filled_release', traj_filled_release.crs)   #2193 - meters

#%% all gdf must be in meters
traj_mapmatched = traj_mapmatched.to_crs(2193)
traj_cloaked = traj_cloaked.to_crs(2193)
traj_filled_release = traj_filled_release.to_crs(2193)


print('traj_mapmatched', traj_mapmatched.crs)           #2193
print('traj_cloaked', traj_cloaked.crs)                 #2193
print('traj_filled_release', traj_filled_release.crs)   #2193 - meters








#%% calcualte metrics and change in metrics -  calculate metrics for raw, cloaked, and filled (aka realease) versions of trajectory sample

#%%(iii)  Total number of points: INFORMATION LOSS (%)
# number of points after cloaking/after trajectories are filled compared to raw (map-matched) trajectories
# boxplot by individual users

print('traj_mapmatched' , len(traj_mapmatched))
print(traj_mapmatched.point_id_t.nunique()) # not the same as length
print(traj_mapmatched.point_id.nunique()) # not quiete the same as length, but similair
# 10,653,386 vs 10,652,790 - I think this is because point_ids are not unique, i.e. users can have multiple gps recordings at the same timestanmps

print('traj_cloaked' , len(traj_cloaked))
print(traj_cloaked.point_id_t.nunique()) # not the same as length
print(traj_cloaked.point_id.nunique()) # not the same, 6811202 vs 6810916

print('traj_filled_release', len(traj_filled_release))
print(traj_filled_release.point_id.nunique()) # same
# this is how I added the point_id for the final release version
#traj_filled['final_point_id'] = (traj_filled['uid'].astype(str) + '_'  + traj_filled['unix_timestamp_final'].astype(str)  + '_'  + traj_filled['pt_seq'].astype(str))
# example point id: 05001957978e7d64c4c542c191feb5e9d5365a13_1546373127_2

#%% information loss by user
# overall
n_traj_pts = len(traj_mapmatched) # 10653386
n_cloaked_pts = len(traj_cloaked) # 6811202
n_filled_pts = traj_filled_release.point_id.nunique() # 7334941

#%% by user
n_traj_pts_u = traj_mapmatched.groupby('uid').size().reset_index(name='n_mapmatched')
n_cloaked_pts_u = traj_cloaked.groupby('uid').size().reset_index(name='n_cloaked')
n_filled_pts_u = traj_filled_release.groupby('uid').size().reset_index(name='n_filled')

#%% calculate change in number of points by user, i.e., information loss
n_pts_trajs_u = n_traj_pts_u.merge(n_cloaked_pts_u, on='uid')
n_pts_trajs_u = n_pts_trajs_u.merge(n_filled_pts_u, on='uid')
n_pts_trajs_u

#%%
n_pts_trajs_u['il_cloaked'] = ((n_pts_trajs_u['n_cloaked'] - n_pts_trajs_u['n_mapmatched']) / n_pts_trajs_u['n_mapmatched'] * 100)
n_pts_trajs_u['il_filled'] = ((n_pts_trajs_u['n_filled'] - n_pts_trajs_u['n_mapmatched']) / n_pts_trajs_u['n_mapmatched'] * 100)
n_pts_trajs_u

#%%
n_pts_trajs_u.to_parquet(r"E:\paper2\Figures\dfs/InformationLoss_df.parquet")

#%% boxplot for information loss
import seaborn as sns
import matplotlib.pyplot as plt
import numpy as np

# apply ggplot style
plt.style.use('ggplot')

# melt the DataFrame to long format
n_pts_trajs_u_melt = n_pts_trajs_u.melt(value_vars=['il_cloaked', 'il_filled'],
                  var_name='type', value_name='il_value')

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(x='type', y='il_value', data=n_pts_trajs_u_melt, palette='Set2')

# optional: overlay the individual points
#sns.stripplot(x='type', y='il_value', data=n_pts_trajs_u_melt, color='black', alpha=0.3, jitter=True)

# Compute quartiles for each box
offset = 0.15
for i, col in enumerate(['il_cloaked', 'il_filled']):
    values = n_pts_trajs_u[col].dropna()
    q1 = np.percentile(values, 25)
    median = np.median(values)
    q3 = np.percentile(values, 75)
    min_val = values.min()
    max_val = values.max()
    
    # Annotate quartiles on the plot
    for val, pos in zip([min_val, q1, median, q3, max_val], ['Min','Q1','Median','Q3','Max']):
        ax.text(
            i + offset, val, f'{val:.1f}', 
            ha='center', va='bottom', fontsize=8, color='black'
        )

plt.title('Information loss', fontsize=12)
plt.ylabel('Information loss (%)', fontsize=10)
plt.xlabel('Trajectory release version')

# invert y-axis
plt.gca().invert_yaxis()

# rename x axis labels
plt.xticks(
    ticks=[0, 1],  # positions of the boxes
    labels=['Cloaked\n 2 significant locations, 100 to 150m', 'Filled']  # new labels
)

plt.savefig(r"E:\paper2\Figures/IL_boxplot.png", dpi=300, bbox_inches='tight')


plt.show()

#%% look at the individuals with a positive information loss value for the filled trajectory version
n_pts_trajs_u_positive = n_pts_trajs_u[n_pts_trajs_u['il_filled'] > 0]
n_pts_trajs_u_positive

#%% is there a correlation between small information loss for cloaked trajectories and positive information loss for filled ones?
import seaborn as sns
import matplotlib.pyplot as plt
from scipy.stats import linregress

x = n_pts_trajs_u['il_cloaked']
y = n_pts_trajs_u['il_filled']

# Fit regression
slope, intercept, r_value, p_value, std_err = linregress(x, y)
line_eq = f'y = {slope:.2f}x + {intercept:.2f}\nR² = {r_value**2:.2f}'

# lmplot
g = sns.lmplot(
    x='il_cloaked', 
    y='il_filled', 
    data=n_pts_trajs_u,
    height=6, 
    aspect=1,
    scatter_kws={'alpha':0.5},
    line_kws={'color':'red'}
)

# Invert y-axis
g.ax.invert_yaxis()

# Add regression equation
g.ax.text(
    0.75, 0.95,  # position in axes coordinates
    line_eq,
    transform=g.ax.transAxes,
    fontsize=10,
    verticalalignment='top',
    color='red'
)

g.ax.set_title('Information loss: cloaked vs filled trajectory')
g.set_axis_labels("Cloaked trajectories\n 2 significant locations, 100 to 150m", "Filled trajectories")


plt.savefig(r"E:\paper2\Figures/IL_scatter.png", dpi=300, bbox_inches='tight')

plt.show()





#%% calculate speed and trajectory length in moving pandas
#prep df
import movingpandas as mpd
import pandas as pd

# TrajectoryCollection requires CRS in meters and timestamp as datetime
traj_filled_release['unix_timestamp_dt'] = pd.to_datetime(traj_filled_release['unix_timestamp'], unit='s')
traj_filled_release['unix_timestamp_dt'] = traj_filled_release['unix_timestamp_dt'].dt.tz_localize('UTC').dt.tz_convert('Pacific/Auckland')

#%%
import warnings
warnings.filterwarnings("ignore")

mpd.show_versions()
#%%
traj_collection = mpd.TrajectoryCollection(traj_filled_release, "tid_subid", t="unix_timestamp_dt")
print(traj_collection) # TrajectoryCollection with 19021 trajectories 

#%% calculate speed and length
%%time
traj_collection.add_speed(
    overwrite=True,  # overwrite existing speed column if present
    col_name='filled_speed_mps'  # col name is still speed
)

#CPU times: total: 8min 43s
#Wall time: 8min 55s

#%% look at the trajectory
traj = traj_collection.get_trajectory(traj_filled_release.tid_subid.unique()[0])
# Inspect it
print(traj.df.head()) # speed column - speed between points
print(traj.get_length()) # total length - 5.977024289061696 of that one selected trajectory

#%%
traj_filled_release_speed = traj_collection.to_point_gdf()
traj_filled_release_speed.head()

#%% what is my median speed?
print(traj_filled_release_speed.speed.median()) #7 = 25km7H
print(traj_filled_release_speed.speed.min()) # 0
print(traj_filled_release_speed.speed.max()) #9446 = 34,005.6 km/h

#%% look at high speeds
traj_filled_release_speed[traj_filled_release_speed['speed']> 41] #31393 rows

#%% export as backup
traj_filled_release_speed.to_parquet(r'E:\paper2\Figures\dfs/filled_traj_speed.parquet')
#%% histogram of speeds
import matplotlib.pyplot as plt
import seaborn as sns

# Convert m/s to km/h
traj_filled_release_speed['speed_kmh'] = traj_filled_release_speed['speed'] * 3.6

# Set ggplot style
plt.style.use('ggplot')

# Plot histogram
plt.figure(figsize=(8,5))
sns.histplot(traj_filled_release_speed['speed_kmh'], kde=False, color='skyblue')  # bins optional

plt.xlabel('Speed (km/h)')
plt.ylabel('Count')
plt.title('Histogram of Speed')
plt.show()

#%% log scale
sns.histplot(traj_filled_release_speed['speed_kmh'], bins=50, kde=False, color='skyblue')
plt.xscale('log')
plt.xlabel('Speed (km/h, log scale)')
plt.ylabel('Count')
plt.title('Histogram of Speed (log scale)')
plt.show()


#%% calculate length
%%time
traj_stats_filled = []

for traj in traj_collection.trajectories:
    traj_stats_filled.append({
        'tid_subid': traj.id,      # trajectory ID (from obj_id_col)
        'filled_length_m': traj.get_length()  # total distance in meters
    })

import pandas as pd
traj_lengths_df_filled = pd.DataFrame(traj_stats_filled)

# only ran for a minute

#%%
traj_lengths_df_filled.to_parquet(r'E:\paper2\Figures\dfs/filled_traj_length.parquet')

#%% add length to traj df
print(len(traj_filled_release_speed))
traj_filled_release_speed_length = traj_filled_release_speed.merge(traj_lengths_df, left_on='tid_subid', right_on='traj_id')
print(len(traj_filled_release_speed_length))

#%% rename columns
traj_filled_release_speed_length = traj_filled_release_speed_length.rename(columns={
    'length_m': 'filled_length_m',
    'speed': 'filled_speed',
    'speed_kmh': 'filled_speed_kmh'
})
traj_filled_release_speed_length.head()


#%% look at high speeds again
total_points = len(traj_filled_release_speed_length)
points_over_150 = len(traj_filled_release_speed_length[traj_filled_release_speed_length['filled_speed_kmh'] > 150])

percentage = (points_over_150 / total_points) * 100
print(percentage)

#%%
traj_filled_release_speed_length.to_parquet(r'E:\paper2\Figures\dfs/filled_traj_speedLength.parquet')






#%% calculate speed and length for cloaked and mapmatched trajectories
print('traj_mapmatched', traj_mapmatched.tid_subid.isna().any()) # all have a tid_subid
print('traj_cloaked', traj_cloaked.tid_subid.isna().any()) 

#%%
import geopandas as gpd
import pandas as pd
import movingpandas as mpd

import warnings
warnings.filterwarnings("ignore")

traj_mapmatched = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_mapmatchedOnly.parquet')
traj_cloaked = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_CLOAKED.parquet')
traj_mapmatched = traj_mapmatched.to_crs(2193)
traj_cloaked = traj_cloaked.to_crs(2193)

# TrajectoryCollection requires CRS in meters and timestamp as datetime
traj_mapmatched['unix_timestamp_dt'] = pd.to_datetime(traj_mapmatched['unix_timestamp'], unit='s')
traj_mapmatched['unix_timestamp_dt'] = traj_mapmatched['unix_timestamp_dt'].dt.tz_localize('UTC').dt.tz_convert('Pacific/Auckland')
traj_collection_mapmatched = mpd.TrajectoryCollection(traj_mapmatched, "tid_subid", t="unix_timestamp_dt")
print(traj_collection_mapmatched) # TrajectoryCollection with 22329  trajectories

traj_cloaked['unix_timestamp_dt'] = pd.to_datetime(traj_cloaked['unix_timestamp'], unit='s')
traj_cloaked['unix_timestamp_dt'] = traj_cloaked['unix_timestamp_dt'].dt.tz_localize('UTC').dt.tz_convert('Pacific/Auckland')
traj_collection_cloaked = mpd.TrajectoryCollection(traj_cloaked, "tid_subid", t="unix_timestamp_dt")
print(traj_collection_cloaked) # TrajectoryCollection with 19021  trajectories 


#%% calculate speed and length
%%time
traj_collection_mapmatched.add_speed(
    overwrite=True,  # overwrite existing speed column if present
    col_name='mapmatched_speed_mps'  # col name is still speed
)

#CPU times: total: 13min 55s
#Wall time: 14min 6s

#%% what is my median speed?
traj_mapmatched_speed = traj_collection_mapmatched.to_point_gdf()

# Convert m/s → km/h
traj_mapmatched_speed['speed_kmh'] = traj_mapmatched_speed['speed'] * 3.6

print(traj_mapmatched_speed.speed_kmh.median()) # 2km/h
print(traj_mapmatched_speed.speed_kmh.min()) # 0
print(traj_mapmatched_speed.speed_kmh.max()) # 2713km/h

traj_mapmatched_speed.to_parquet(r'E:\paper2\Figures\dfs/mapomatched_traj_speed.parquet')

#%% calculate length for map matched trajectories
%%time
traj_stats_mm = []

for traj in traj_collection_mapmatched.trajectories:
    traj_stats_mm.append({
        'tid_subid': traj.id,      # trajectory ID (from obj_id_col)
        'mapmatched_length_m': traj.get_length()  # total distance in meters
    })

traj_lengths_df_mm= pd.DataFrame(traj_stats_mm)

# only ran for a minute

#%% add lengths of mapmatched ones to speed
#traj_mapmatched_speed = gpd.read_parquet(r'E:\paper2\Figures\dfs/mapomatched_traj_speed.parquet')

print(len(traj_mapmatched_speed))
traj_mapmatched_speed_length = traj_mapmatched_speed.merge(traj_lengths_df_mm, on='tid_subid')
print(len(traj_mapmatched_speed_length)) 
traj_mapmatched_speed_length.head() # look at column names
#%% rename speed columns
#%% rename columns
traj_mapmatched_speed_length = traj_mapmatched_speed_length.rename(columns={
    'speed': 'mapmatched_speed',
    'speed_kmh': 'mapmatched_speed_kmh'
})

#%%
import gc
gc.collect()

# not enough RAM
#traj_mapmatched_speed_length.to_parquet(r'E:\paper2\Figures\dfs/mapmatched_traj_speedLength.parquet')

#write length to parquet instead
traj_lengths_df_mm.to_parquet(r'E:\paper2\Figures\dfs/mapmatched_traj_Length.parquet')




#%% get speed for cloaked trajectories
%%time
traj_collection_cloaked.add_speed(
    overwrite=True,  # overwrite existing speed column if present
    col_name='cloaked_speed_mps'  # col name is still speed
)


#%% what is my median speed?
traj_cloaked_speed = traj_collection_cloaked.to_point_gdf()

# Convert m/s to km/h
traj_cloaked_speed['cloaked_speed_kmh'] = traj_cloaked_speed['speed'] * 3.6

print(traj_cloaked_speed.cloaked_speed_kmh.median()) # 25
print(traj_cloaked_speed.cloaked_speed_kmh.min()) # 0
print(traj_cloaked_speed.cloaked_speed_kmh.max()) # 2713
#%%
traj_cloaked_speed.to_parquet(r'E:\paper2\Figures\dfs/cloaked_traj_speed.parquet')

#%% calculate length for cloaked ones
%%time
traj_stats_cloaked = []

for traj in traj_collection_cloaked.trajectories:
    traj_stats_cloaked.append({
        'tid_subid': traj.id,      # trajectory ID (from obj_id_col)
        'cloked_length_m': traj.get_length()  # total distance in meters
    })

traj_cloaked_lengths_df = pd.DataFrame(traj_stats_cloaked)

# only ran for a minute
traj_cloaked_lengths_df.to_parquet(r'E:\paper2\Figures\dfs/cloaked_traj_Length.parquet')

#%% add length to traj df for cloaked
traj_cloaked_speed = gpd.read_parquet(r'E:\paper2\Figures\dfs/cloaked_traj_speed.parquet')

print(len(traj_cloaked_speed)) #        6,810,802
traj_cloaked_speed_length = traj_cloaked_speed.merge(traj_cloaked_lengths_df, on='tid_subid')
print(len(traj_cloaked_speed_length)) # 6,810,748 - 54 traj less! do they not have lengths?

#%% figure out what is going on
print(traj_cloaked_speed.tid_subid.nunique()) # 19075
print(traj_cloaked_lengths_df.tid_subid.nunique())# 19021, also 54 less!
# cloaked trajectories don't have a length anymore? ie only one point left?

#%% run a left merge and replace nan with 0
print(len(traj_cloaked_speed)) # 6810802
traj_cloaked_speed_length_leftm = traj_cloaked_speed.merge(traj_cloaked_lengths_df, on='tid_subid', how= 'left')
print(len(traj_cloaked_speed_length_leftm)) 
traj_cloaked_speed_length_leftm.head()
#%% fillna
traj_cloaked_speed_length_leftm['cloked_length_m'] = (
    traj_cloaked_speed_length_leftm['cloked_length_m']
    .fillna(0)
)
#%%
traj_cloaked_speed_length_leftm = traj_cloaked_speed_length_leftm.rename(columns={
    'speed': 'cloaked_speed',
    'speed_kmh': 'cloaked_speed_kmh'
})
traj_cloaked_speed_length_leftm.head()

#%%
traj_cloaked_speed_length.to_parquet(r'E:\paper2\Figures\dfs/cloaked_traj_speedLength.parquet')
#%%
traj_cloaked_lengths_df.to_parquet(r'E:\paper2\Figures\dfs/cloaked_traj_Length.parquet')


#%%(iv)   Changes in TRAJECTROY LENGTH (by user)
import geopandas as gpd
import pandas as pd

# don't actually need speed and length in one df - unless i also want the uid, but should be able to get uid from tid
traj_lengths_df_filled = gpd.read_parquet(r'E:\paper2\Figures\dfs/filled_traj_length.parquet')
# only interested in one length per tid
traj_filled_release_speed_length = traj_filled_release_speed_length[['tid_subid', 'filled_length_m']]

traj_cloaked_lengths_df = pd.read_parquet(r'E:\paper2\Figures\dfs/cloaked_traj_Length.parquet')
#traj_cloaked_lengths_df = traj_cloaked_lengths_df.rename(columns={'mapmatched_length_m': 'cloked_length_m'})
(traj_lengths['mapmatched_length_m'] != traj_lengths['cloked_length_m']).any() 

traj_lengths_df_mm = pd.read_parquet(r'E:\paper2\Figures\dfs/mapmatched_traj_Length.parquet') # this one has all the tid_subids

#%% join them to one df
traj_lengths= traj_lengths_df_mm.merge(traj_cloaked_lengths_df, on = 'tid_subid', how='left')
traj_lengths['cloked_length_m'] = (traj_lengths['cloked_length_m'].fillna(0))
print((traj_lengths['mapmatched_length_m'] != traj_lengths['cloked_length_m']).any())
print(len(traj_lengths))
#%%
print(len(traj_lengths))
traj_lengths = traj_lengths.merge(traj_filled_release_speed_length, on='tid_subid', how='left')
traj_lengths['filled_length_m'] = (traj_lengths['filled_length_m'].fillna(0))
print(len(traj_lengths))
print((traj_lengths['filled_length_m'] != traj_lengths['cloked_length_m']).any()) #true, good

traj_lengths.head(20)


#%% look at changes based on trajectory
import numpy as np

base = traj_lengths['mapmatched_length_m']

traj_lengths['pct_diff_cloaked'] = ((traj_lengths['cloked_length_m'] - base) / base) * 100
traj_lengths['pct_diff_filled'] = ((traj_lengths['filled_length_m'] - base) / base) * 100

traj_lengths.head(20)

#%% boxplot of change in trajectory length by trajectory
import seaborn as sns
import matplotlib.pyplot as plt
import numpy as np

# apply ggplot style
plt.style.use('ggplot')

# melt the DataFrame to long format
traj_lengths_melt = traj_lengths.melt(value_vars=['pct_diff_cloaked', 'pct_diff_filled'],
                  var_name='type', value_name='dlength_value')

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(x='type', y='dlength_value', data=traj_lengths_melt, palette='Set2', showfliers=False)

# optional: overlay the individual points
#sns.stripplot(x='type', y='dlength_value', data=n_pts_trajs_u_melt, color='black', alpha=0.3, jitter=True)

# Compute quartiles for each box
offset = 0.25  # horizontal text offset so labels don’t overlap the box

for i, col in enumerate(['pct_diff_cloaked', 'pct_diff_filled']):
    values = traj_lengths[col].dropna()

    q1 = np.percentile(values, 25)
    median = np.percentile(values, 50)
    q3 = np.percentile(values, 75)
    iqr = q3 - q1

    lower_whisker = values[values >= q1 - 1.5 * iqr].min()
    upper_whisker = values[values <= q3 + 1.5 * iqr].max()

    # Label each stat
    stats = {
        'LW': lower_whisker,
        'Q1': q1,
        'Med': median,
        'Q3': q3,
        'UW': upper_whisker
    }

    for label, y in stats.items():
        ax.text(
            i + offset,
            y,
            f'{y:.1f}',
            ha='left',
            va='center',
            fontsize=8,
            color='black'
        )


plt.title('trajectory length by trajectory', fontsize=12)
plt.ylabel('Change in trajectory length (%)', fontsize=10)
plt.xlabel('Trajectory release version')


# rename x axis labels
plt.xticks(
    ticks=[0, 1],  # positions of the boxes
    labels=['Cloaked\n 2 significant locations, 100 to 150m', 'Filled']  # new labels
)

plt.savefig(r"E:\paper2\Figures/TrajectoryLength_boxplot.png", dpi=300, bbox_inches='tight')


plt.show()

#%% get uid, then calcualte median trajectory length by user
traj_lengths['uid'] = traj_lengths['tid_subid'].str.split('_').str[1]
traj_lengths.head()

#%% get median traj length by user
# Group by 'uid' and calculate median for the three columns
median_lengths = (
    traj_lengths.groupby('uid')[['mapmatched_length_m', 'cloked_length_m', 'filled_length_m']]
      .median()
      .reset_index()
)

median_lengths.head(20)

#%% calculate difference in median trajectory length
import numpy as np

base = median_lengths['mapmatched_length_m']

median_lengths['pct_diff_cloaked_medianU'] = ((median_lengths['cloked_length_m'] - base) / base) * 100
median_lengths['pct_diff_filled_medianU'] = ((median_lengths['filled_length_m'] - base) / base) * 100

median_lengths.head(20)


#%% boxplot of changes in median trajectory length by user
# melt the DataFrame to long format
traj_lengths_median_melt = median_lengths.melt(value_vars=['pct_diff_cloaked_medianU', 'pct_diff_filled_medianU'],
                  var_name='type', value_name='dlength_value')

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(x='type', y='dlength_value', data=traj_lengths_median_melt, palette='Set2', showfliers=False)

# optional: overlay the individual points
#sns.stripplot(x='type', y='dlength_value', data=n_pts_trajs_u_melt, color='black', alpha=0.3, jitter=True)

# Compute quartiles for each box
offset = 0.25  # horizontal text offset so labels don’t overlap the box

for i, col in enumerate(['pct_diff_cloaked_medianU', 'pct_diff_filled_medianU']):
    values = median_lengths[col].dropna()

    q1 = np.percentile(values, 25)
    median = np.percentile(values, 50)
    q3 = np.percentile(values, 75)
    iqr = q3 - q1

    lower_whisker = values[values >= q1 - 1.5 * iqr].min()
    upper_whisker = values[values <= q3 + 1.5 * iqr].max()

    # Label each stat
    stats = {
        'LW': lower_whisker,
        'Q1': q1,
        'Med': median,
        'Q3': q3,
        'UW': upper_whisker
    }

    for label, y in stats.items():
        ax.text(
            i + offset,
            y,
            f'{y:.1f}',
            ha='left',
            va='center',
            fontsize=8,
            color='black'
        )


plt.title('median trajectory length by user', fontsize=12)
plt.ylabel('Change in median trajectory length (%) by an individual', fontsize=10)
plt.xlabel('Trajectory release version')


# rename x axis labels
plt.xticks(
    ticks=[0, 1],  # positions of the boxes
    labels=['Cloaked\n 2 significant locations, 100 to 150m', 'Filled']  # new labels
)

plt.savefig(r"E:\paper2\Figures/TrajectoryLength_medianUser_boxplot.png", dpi=300, bbox_inches='tight')


plt.show()

#%% total trajectory length by user
sum_lengths = (
    traj_lengths.groupby('uid')[['mapmatched_length_m', 'cloked_length_m', 'filled_length_m']]
      .sum()
      .reset_index()
)

sum_lengths.head(20)

#%% calculate change in total distance travelled by user
import numpy as np

base = sum_lengths['mapmatched_length_m']

sum_lengths['pct_diff_cloaked_sumU'] = ((sum_lengths['cloked_length_m'] - base) / base) * 100
sum_lengths['pct_diff_filled_sumU'] = ((sum_lengths['filled_length_m'] - base) / base) * 100

sum_lengths.head(20)

#%% boxplot of change in total distance travelled by an individual
# melt the DataFrame to long format
traj_lengths_median_melt = sum_lengths.melt(value_vars=['pct_diff_cloaked_sumU', 'pct_diff_filled_sumU'],
                  var_name='type', value_name='dlength_value')

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(x='type', y='dlength_value', data=traj_lengths_median_melt, palette='Set2', showfliers=False)

# optional: overlay the individual points
#sns.stripplot(x='type', y='dlength_value', data=n_pts_trajs_u_melt, color='black', alpha=0.3, jitter=True)

# Compute quartiles for each box
offset = 0.25  # horizontal text offset so labels don’t overlap the box

for i, col in enumerate(['pct_diff_cloaked_sumU', 'pct_diff_filled_sumU']):
    values = sum_lengths[col].dropna()

    q1 = np.percentile(values, 25)
    median = np.percentile(values, 50)
    q3 = np.percentile(values, 75)
    iqr = q3 - q1

    lower_whisker = values[values >= q1 - 1.5 * iqr].min()
    upper_whisker = values[values <= q3 + 1.5 * iqr].max()

    # Label each stat
    stats = {
        'LW': lower_whisker,
        'Q1': q1,
        'Med': median,
        'Q3': q3,
        'UW': upper_whisker
    }

    for label, y in stats.items():
        ax.text(
            i + offset,
            y,
            f'{y:.1f}',
            ha='left',
            va='center',
            fontsize=8,
            color='black'
        )


plt.title('total trajectory length by user', fontsize=12)
plt.ylabel('Change in total trajectory length (%) by an individual', fontsize=10)
plt.xlabel('Trajectory release version')


# rename x axis labels
plt.xticks(
    ticks=[0, 1],  # positions of the boxes
    labels=['Cloaked\n 2 significant locations, 100 to 150m', 'Filled']  # new labels
)

plt.savefig(r"E:\paper2\Figures/TrajectoryLength_sumUser_boxplot.png", dpi=300, bbox_inches='tight')


plt.show()






#%%(ii)   Change in MEDIAN SPEED by user - can show real speed per road segment
#traj_filled_release_speed_length['filled_speed_kmh']

import geopandas as gpd
import pandas as pd

mapomatched_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\mapomatched_traj_speed.parquet')
cloaked_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\cloaked_traj_speed.parquet')
filled_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\filled_traj_speed.parquet')

mapomatched_traj_speed.head() # what columns am I actually interested in?

#%% said we are only interested in median speed by user (at this stage)
# calculate median speeds first, then join based on uid
# Group by 'uid' and calculate median for the three columns
mapomatched_traj_speed_median = (
    mapomatched_traj_speed.groupby('uid')[['speed', 'speed_kmh']]
      .median()
      .reset_index()
)

mapomatched_traj_speed_median = mapomatched_traj_speed_median.rename(columns={'speed_kmh': 'mapmatched_speed_kmh', 'speed': 'mapmatched_speed_mps'})
mapomatched_traj_speed_median.head(20)
#%% same for cloaked and filled
# cloaked
cloaked_traj_speed_median = (
    cloaked_traj_speed.groupby('uid')[['speed', 'speed_kmh']]
      .median()
      .reset_index()
)
cloaked_traj_speed_median = cloaked_traj_speed_median.rename(columns={'speed_kmh': 'cloaked_speed_kmh', 'speed': 'cloaked_speed_mps'})

#filled
filled_traj_speed['filled_speed_kmh'] = filled_traj_speed['speed'] * 3.6
filled_traj_speed_median = (
    filled_traj_speed.groupby('uid')[['speed', 'filled_speed_kmh']]
      .median()
      .reset_index()
)
filled_traj_speed_median = filled_traj_speed_median.rename(columns={'speed': 'filled_speed_mps'})

filled_traj_speed_median.head()

#%% change in median speed
# merge them all
traj_speed_median = mapomatched_traj_speed_median.merge(cloaked_traj_speed_median, on='uid', how='left')
# handling of nan?
print(traj_speed_median.cloaked_speed_kmh.isna().any()) # False, no need to handle nans

# add filled trajectories
traj_speed_median = traj_speed_median.merge(filled_traj_speed_median, on='uid', how='left')
# and handle nans
print(traj_speed_median.filled_speed_kmh.isna().any()) #False

traj_speed_median.head(20)

#%% calculate change in median speed by user
import numpy as np

base_kmh = traj_speed_median['mapmatched_speed_kmh']
traj_speed_median['pct_diff_cloaked_kmh'] = ((traj_speed_median['cloaked_speed_kmh'] - base_kmh) / base_kmh) * 100
traj_speed_median['pct_diff_filled_kmh'] = ((traj_speed_median['filled_speed_kmh'] - base_kmh) / base_kmh) * 100
# division by 0 (base) should return 0 if cloaked/filled are also 0 because that is no change
# or: replace 0 in base with nan before running change calculation - would lose information this way 

# look at meters per second instead - same issue
base_mps = traj_speed_median['mapmatched_speed_mps']
traj_speed_median['pct_diff_cloaked_mps'] = ((traj_speed_median['cloaked_speed_mps'] - base_mps) / base_mps) * 100
traj_speed_median['pct_diff_filled_mps'] = ((traj_speed_median['filled_speed_mps'] - base_mps) / base_mps) * 100

traj_speed_median.head(20) # has nan and inf

#%% look at max increase
print(traj_speed_median['pct_diff_filled_mps'].max())
max_value = traj_speed_median.loc[
    np.isfinite(traj_speed_median['pct_diff_filled_mps']),
    'pct_diff_filled_mps'
].max()

print(max_value) 

print(traj_speed_median['pct_diff_filled_mps'].median())
print(traj_speed_median['pct_diff_filled_mps'].min())

#%% make a boxplot for changed in median speed by user
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

# Melted DataFrame
traj_speed_median_melt = traj_speed_median.melt(
    value_vars=['pct_diff_cloaked_kmh', 'pct_diff_filled_kmh'],
    var_name='type',
    value_name='dlength_value'
)

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(
    x='type',
    y='dlength_value',
    data=traj_speed_median_melt,
    palette='Set2',
    showfliers=False
)

# Get box positions (0,1,...)
xticks = ax.get_xticks()
columns = ['pct_diff_cloaked_kmh', 'pct_diff_filled_kmh']

for i, col in enumerate(columns):
    # Get finite values for this column
    values = traj_speed_median[col][np.isfinite(traj_speed_median[col])]

    # Compute stats
    q1 = np.percentile(values, 25)
    median = np.median(values)
    q3 = np.percentile(values, 75)
    iqr = q3 - q1
    lower_whisker = values[values >= q1 - 1.5 * iqr].min()
    upper_whisker = values[values <= q3 + 1.5 * iqr].max()

    stats = {
        'LW': lower_whisker,
        'Q1': q1,
        'Median': median,
        'Q3': q3,
        'UW': upper_whisker
    }

    # Annotate
    for label, y in stats.items():
        ax.text(
            xticks[i],           # exact box position
            y,
            f'{y:.1f}',
            ha='center',
            va='bottom',
            fontsize=8,
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.7)
        )

# Optional: customize axes
ax.set_title('Median speed by user', fontsize=12)
ax.set_ylabel('Change in median speed length (%)', fontsize=10)
ax.set_xlabel('Trajectory release version')

# Custom x-tick labels
ax.set_xticklabels([
    'Cloaked\n2 significant locations, 100 to 150m',
    'Filled'
])

plt.savefig(r"E:\paper2\Figures/TrajectoryMedianSpeed_boxplot.png", dpi=300, bbox_inches='tight')

plt.show()


################
#%% TOTAL trajectory length by user
import pandas as pd

# load data
mm_length = pd.read_parquet(r'e:\paper2\Figures\dfs\mapmatched_traj_Length.parquet')
cloaked_length = pd.read_parquet(r'e:\paper2\Figures\dfs\cloaked_traj_Length.parquet')
filled_length = pd.read_parquet(r'e:\paper2\Figures\dfs\filled_traj_speedLength.parquet')

#%% calculate total length by user
# mm_length.head()
# cloaked_length.head(10)
# filled_length.head(10) # no speed column though
print(cloaked_length.equals(filled_length))# False
(cloaked_length.values == filled_length.values).all()

#%% get uid from tid, then sum by uid
length = mm_length.merge(cloaked_length, on='tid_subid', how='left')
length = length.merge(filled_length, on='tid_subid', how='left')
length.head(10) # how are missing values handled? when they where 0 before?

#%% fill nas with 0
length[['cloked_length_m', 'filled_length_m']] = length[['cloked_length_m', 'filled_length_m']].fillna(0)
length.head(10)

#%% get uid
length['uid'] = length['tid_subid'].str.split('_').str[1]
length.head(10)

#%% calculate total distance by user
length_total_u = (
    length
    .groupby('uid', as_index=False)[['mapmatched_length_m', 'cloked_length_m', 'filled_length_m']]
    .sum()
)

length_total_u.head(20) # i can see differences in total sum by user

#%% now calculate change in total distance by user
import numpy as np

base = length_total_u['mapmatched_length_m']

length_total_u['pct_diff_cloaked'] = ((length_total_u['cloked_length_m'] - base) / base) * 100
length_total_u['pct_diff_filled'] = ((length_total_u['filled_length_m'] - base) / base) * 100

length_total_u.head(20)


#%%
length_total_u.to_parquet(r'E:\paper2\Figures\dfs/totalTrajectoryLength_user.parquet')
#%% get boxplot of these
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

# Melted DataFrame
length_total_u_melt = length_total_u.melt(
    value_vars=['pct_diff_cloaked', 'pct_diff_filled'],
    var_name='type',
    value_name='dlength_value'
)

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(
    x='type',
    y='dlength_value',
    data=length_total_u_melt,
    palette='Set2',
    showfliers=False
)

# Get box positions (0,1,...)
xticks = ax.get_xticks()
columns = ['pct_diff_cloaked', 'pct_diff_filled']

for i, col in enumerate(columns):
    # Get finite values for this column
    values = length_total_u[col][np.isfinite(length_total_u[col])]

    # Compute stats
    q1 = np.percentile(values, 25)
    median = np.median(values)
    q3 = np.percentile(values, 75)
    iqr = q3 - q1
    lower_whisker = values[values >= q1 - 1.5 * iqr].min()
    upper_whisker = values[values <= q3 + 1.5 * iqr].max()

    stats = {
        'LW': lower_whisker,
        'Q1': q1,
        'Median': median,
        'Q3': q3,
        'UW': upper_whisker
    }

    # Annotate
    for label, y in stats.items():
        ax.text(
            xticks[i],           # exact box position
            y,
            f'{y:.1f}',
            ha='center',
            va='bottom',
            fontsize=8,
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.7)
        )

# Optional: customize axes
ax.set_title('total trajectory length by user', fontsize=12)
ax.set_ylabel('Change in total distance recorded (%)', fontsize=10)
ax.set_xlabel('Trajectory release version')

# Custom x-tick labels
ax.set_xticklabels([
    'Cloaked\n2 significant locations, 100 to 150m',
    'Filled'
])

plt.savefig(r"E:\paper2\Figures/TrajectoryTotalLength_boxplot.png", dpi=300, bbox_inches='tight')

plt.show()


#%% now look at speed classifications
import geopandas as gpd
mapmatched_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\mapomatched_traj_speed.parquet')
cloaked_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\cloaked_traj_speed.parquet')
filled_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\filled_traj_speed.parquet')

filled_traj_speed['speed_kmh'] = filled_traj_speed['speed'] * 3.6

print(mapmatched_traj_speed.columns)
print(cloaked_traj_speed.columns)
print(filled_traj_speed.columns) # speed not in km/h

#%% remove outlier speeds, i.e., over200km/h
n_mapmatched_traj_speed = len(mapmatched_traj_speed)
n_cloaked_traj_speed = len(cloaked_traj_speed)
n_filled_traj_speed = len(filled_traj_speed)


print(n_mapmatched_traj_speed) #    10652785
print(n_cloaked_traj_speed) #       6810802
print(n_filled_traj_speed) #        7332676

#%% look at 99th percentile
p999 = cloaked_traj_speed['speed_kmh'].quantile(0.995)
p999 

#99th percentile:
# 132kmh for mapmatched
# 138 for cloaked
# 137 for filled

#99.9th percentile - too high

#99.5th percentile
# 142kmh for mapmatched
# 146 for cloaked
# 146 for filled



#%% noise filtering: remove points over 150km/h
mapmatched_traj_speed = mapmatched_traj_speed[mapmatched_traj_speed['speed_kmh'] <= 150].copy()
cloaked_traj_speed = cloaked_traj_speed[cloaked_traj_speed['speed_kmh'] <= 150].copy()
filled_traj_speed = filled_traj_speed[filled_traj_speed['speed_kmh'] <= 150].copy()

n_nf_mapmatched_traj_speed = len(mapmatched_traj_speed)
n_nf_cloaked_traj_speed = len(cloaked_traj_speed)
n_nf_filled_traj_speed = len(filled_traj_speed)


print(n_nf_mapmatched_traj_speed) #    10652785, 10624661 after - 0.26% points less
print(n_nf_cloaked_traj_speed) #       6810802, 6787357         - 0.34% points less
print(n_nf_filled_traj_speed) #        7332676, 7308348         - 0.33% points less



#%% what am I interested in?
# speed classifications - no matter the road segment (for now)
# but by user?
# get median speed by user and time of day and class it into low, mid, high, or very high

#	Low speed: 0 to 20
#	Mid-speed range: 20 to 40, 40 to 60
#	High speed 60 to 80 km/h
#	But we have speeds up to 150km/h
#   and want to differentiate between speeds of under 5km/h, i.e., potentially walking

# selected traffic peaks
#	Nighttime:      20 to 6am
#	Morning Peak:   7 to 9am
#	Flat Peak:      10 to 16
#	Evening Peak:   17 to 19

#%% add hour
import pandas as pd

filled_traj_speed['hour'] = pd.to_datetime(
    filled_traj_speed['unix_timestamp'],
    unit='s',
    utc=True
).dt.tz_convert('Pacific/Auckland').dt.hour

#%% classify time of day
def classify_hour(h):
    if h >= 20 or h <= 6:
        return 'Nighttime'
    elif 7 <= h <= 9:
        return 'Morning Peak'
    elif 10 <= h <= 16:
        return 'Flat Peak'
    elif 17 <= h <= 19:
        return 'Evening Peak'

mapmatched_traj_speed['time_period'] = mapmatched_traj_speed['hour'].apply(classify_hour)
cloaked_traj_speed['time_period'] = cloaked_traj_speed['hour'].apply(classify_hour)
filled_traj_speed['time_period'] = filled_traj_speed['hour'].apply(classify_hour)

#%% look at a histogram of speed values 
import matplotlib.pyplot as plt

print(filled_traj_speed['speed_kmh'].max())

ax = filled_traj_speed['speed_kmh'].hist(
    bins=30, 
    color='skyblue', 
    edgecolor='black', 
    figsize=(8,5)
)
ax.set_xlabel('Speed (km/h)')
ax.set_ylabel('Frequency')
ax.set_title('Speed for filled trajectories')
plt.show()


#%% get median speed by time of day
mapmatched_median_speed = (
    mapmatched_traj_speed
    .groupby(['uid', 'time_period'], as_index=False)
    .agg(mm_median_speed=('speed_kmh', 'median'), mm_max_speed=('speed_kmh', 'max'))
)

cloaked_median_speed = (
    cloaked_traj_speed
    .groupby(['uid', 'time_period'], as_index=False)
    .agg(c_median_speed=('speed_kmh', 'median'), c_max_speed=('speed_kmh', 'max'))
)

filled_median_speed = (
    filled_traj_speed
    .groupby(['uid', 'time_period'], as_index=False)
    .agg(f_median_speed=('speed_kmh', 'median'), f_max_speed=('speed_kmh', 'max'))
)

filled_median_speed.head()


#%% now merge them all - on uid and time_period
speed_class = mapmatched_median_speed.merge(cloaked_median_speed, on = ['uid', 'time_period'], how='left')
speed_class = speed_class.merge(filled_median_speed, on = ['uid', 'time_period'], how='left')
speed_class.head() # a lot of median speeds are 0

#%% now class them as low to high speed
#	walking: 0 to 5km/h - if median speed is this low user is not driving
#   Low-speed: 5 to 20
#	Mid-speed 1: 20 to 40
#   Mid-speed 2: 40 to 60
#	High-speed 1: 60 to 80 km/h
#   High-speed 2: 80 to 150km/h

bins = [0, 5, 20, 40, 60, 80, 150]

labels = [
    'walking',
    'Low-speed',
    'Mid-speed 1',
    'Mid-speed 2',
    'High-speed 1',
    'High-speed 2'
]
speed_cols = ['mm_median_speed', 'mm_max_speed', 'c_median_speed', 'c_max_speed', 'f_median_speed', 'f_max_speed']

for col in speed_cols:
    speed_class[f'{col}_class'] = pd.cut(
        speed_class[col],
        bins=bins,
        labels=labels,
        right=False,
        include_lowest=True
    )

speed_class.head()

#%% export for later 
speed_class.to_parquet(r'E:\paper2\Figures\dfs/speed_class_cleanedMax_150kmh.parquet')

#%% look at histograms
#%% multiple trajectory versions on one historgam
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


# Set larger font sizes globally
plt.rcParams.update({
    'font.size': 12,          # base font size
    'axes.titlesize': 16,     # title
    'axes.labelsize': 14,     # x/y labels
    'xtick.labelsize': 12,    # x tick labels
    'ytick.labelsize': 12,    # y tick labels
    'legend.fontsize': 12,    # legend labels
    'legend.title_fontsize': 14  # legend title
})


# --- Configuration ---
speed_cols = ['mm_median_speed_class', 'c_median_speed_class', 'f_median_speed_class']
col_labels = {
    'mm_median_speed_class': 'map-matched',
    'c_median_speed_class': 'cloaked',
    'f_median_speed_class': 'filled'
}

# Ensure time_period is string
speed_class['time_period'] = speed_class['time_period'].astype(str)

# Get all unique speed classes
classes = speed_class[speed_cols].stack().unique()
palette = plt.get_cmap('Set2')
colors = {cls: palette(i / len(classes)) for i, cls in enumerate(sorted(classes))}

# --- Compute percentages ---
percent_data = []
time_periods = sorted(speed_class['time_period'].unique())

for col in speed_cols:
    for tp in time_periods:
        subset = speed_class[speed_class['time_period'] == tp]
        counts = subset[col].value_counts(normalize=True).sort_index()
        for cls, pct in counts.items():
            percent_data.append({
                'time_period': tp,
                'speed_type': col,
                'speed_class': cls,
                'percent': pct
            })

percent_df = pd.DataFrame(percent_data)

# --- Plot grouped stacked bars ---
fig, ax = plt.subplots(figsize=(14,6))
bar_width = 0.25
x = range(len(time_periods))

for i, col in enumerate(speed_cols):
    left = [pos + i*bar_width for pos in x]
    bottom = [0]*len(time_periods)
    
    # Plot stacked bars
    for cls in sorted(classes):
        heights = percent_df[(percent_df['speed_type']==col) & (percent_df['speed_class']==cls)]['percent'].values
        if len(heights) == 0:
            heights = [0]*len(time_periods)
        #ax.bar(left, heights, bar_width, bottom=bottom, label=cls if i==0 else "", color=colors[cls])
        ax.bar(
            left, 
            heights, 
            bar_width, 
            bottom=bottom, 
            label=cls if i==0 else "", 
            color=colors[cls],
            edgecolor='white',    # light outline
            linewidth=0.8          # thickness of the outline
        )
        bottom = [b + h for b, h in zip(bottom, heights)]
    
    # Add vertical label above each bar
    total_heights = []
    for tp in time_periods:
        total_h = percent_df[(percent_df['speed_type']==col) & (percent_df['time_period']==tp)]['percent'].sum()
        total_heights.append(total_h)
    
    for l, total_h in zip(left, total_heights):
        ax.text(
            l + bar_width/2,       
            total_h * 1.01,        
            col_labels[col],       
            ha='center',           
            va='bottom',           
            fontsize=12,
            fontweight='bold',
            rotation=90            
        )

# X-axis
ax.set_xticks([pos + bar_width for pos in x])
ax.set_xticklabels(time_periods)
ax.yaxis.set_major_formatter(PercentFormatter(1.0))
ax.set_xlabel('Time of day')
ax.set_ylabel('Percentage of trajectory points')
#ax.set_title('Percentage of Speed Classes by Time Period (Multiple Speed Columns)')

# --- Legend underneath the plot ---
handles, labels = ax.get_legend_handles_labels()
by_label = dict(zip(labels, handles))
ax.legend(
    by_label.values(), 
    by_label.keys(), 
    title='Speed Class', 
    loc='upper center', 
    bbox_to_anchor=(0.5, -0.15),  # move below the axes
    ncol=len(classes)              # all items in one row
)

plt.tight_layout()
plt.show()



#%% look at maximum speed per user
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


# Set larger font sizes globally
plt.rcParams.update({
    'font.size': 12,          # base font size
    'axes.titlesize': 16,     # title
    'axes.labelsize': 14,     # x/y labels
    'xtick.labelsize': 12,    # x tick labels
    'ytick.labelsize': 12,    # y tick labels
    'legend.fontsize': 12,    # legend labels
    'legend.title_fontsize': 14  # legend title
})


# --- Configuration ---
speed_cols = ['mm_max_speed_class', 'c_max_speed_class', 'f_max_speed_class']
col_labels = {
    'mm_max_speed_class': 'map-matched',
    'c_max_speed_class': 'cloaked',
    'f_max_speed_class': 'filled'
}

# Ensure time_period is string
speed_class['time_period'] = speed_class['time_period'].astype(str)

# Get all unique speed classes
classes = speed_class[speed_cols].stack().unique()
palette = plt.get_cmap('Set2')
colors = {cls: palette(i / len(classes)) for i, cls in enumerate(sorted(classes))}

# --- Compute percentages ---
percent_data = []
time_periods = sorted(speed_class['time_period'].unique())

for col in speed_cols:
    for tp in time_periods:
        subset = speed_class[speed_class['time_period'] == tp]
        counts = subset[col].value_counts(normalize=True).sort_index()
        for cls, pct in counts.items():
            percent_data.append({
                'time_period': tp,
                'speed_type': col,
                'speed_class': cls,
                'percent': pct
            })

percent_df = pd.DataFrame(percent_data)

# --- Plot grouped stacked bars ---
fig, ax = plt.subplots(figsize=(14,6))
bar_width = 0.25
x = range(len(time_periods))

for i, col in enumerate(speed_cols):
    left = [pos + i*bar_width for pos in x]
    bottom = [0]*len(time_periods)
    
    # Plot stacked bars
    for cls in sorted(classes):
        heights = percent_df[(percent_df['speed_type']==col) & (percent_df['speed_class']==cls)]['percent'].values
        if len(heights) == 0:
            heights = [0]*len(time_periods)
        #ax.bar(left, heights, bar_width, bottom=bottom, label=cls if i==0 else "", color=colors[cls])
        ax.bar(
            left, 
            heights, 
            bar_width, 
            bottom=bottom, 
            label=cls if i==0 else "", 
            color=colors[cls],
            edgecolor='white',    # light outline
            linewidth=0.8          # thickness of the outline
        )
        bottom = [b + h for b, h in zip(bottom, heights)]
    
    # Add vertical label above each bar
    total_heights = []
    for tp in time_periods:
        total_h = percent_df[(percent_df['speed_type']==col) & (percent_df['time_period']==tp)]['percent'].sum()
        total_heights.append(total_h)
    
    for l, total_h in zip(left, total_heights):
        ax.text(
            l + bar_width/2,       
            total_h * 1.01,        
            col_labels[col],       
            ha='center',           
            va='bottom',           
            fontsize=12,
            fontweight='bold',
            rotation=90            
        )

# X-axis
ax.set_xticks([pos + bar_width for pos in x])
ax.set_xticklabels(time_periods)
ax.yaxis.set_major_formatter(PercentFormatter(1.0))
ax.set_xlabel('Time of day')
ax.set_ylabel('Percentage of trajectory points')
#ax.set_title('Percentage of Speed Classes by Time Period (Multiple Speed Columns)')

# --- Legend underneath the plot ---
handles, labels = ax.get_legend_handles_labels()
by_label = dict(zip(labels, handles))
ax.legend(
    by_label.values(), 
    by_label.keys(), 
    title='Speed Class', 
    loc='upper center', 
    bbox_to_anchor=(0.5, -0.15),  # move below the axes
    ncol=len(classes)              # all items in one row
)

plt.tight_layout()
plt.show()






#%%

#%%
################ ROAD NETWORK BASED METRICS ################
#%% load data
import geopandas as gpd
import pandas as pd

mapmatched_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\mapomatched_traj_speed.parquet')
cloaked_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\cloaked_traj_speed.parquet')
filled_traj_speed = gpd.read_parquet(r'e:\paper2\Figures\dfs\filled_traj_speed.parquet')

filled_traj_speed['speed_kmh'] = filled_traj_speed['speed'] * 3.6

# noise filtering: remove points over 150km/h
mapmatched_traj_speed = mapmatched_traj_speed[mapmatched_traj_speed['speed_kmh'] <= 150].copy()
cloaked_traj_speed = cloaked_traj_speed[cloaked_traj_speed['speed_kmh'] <= 150].copy()
filled_traj_speed = filled_traj_speed[filled_traj_speed['speed_kmh'] <= 150].copy()

# adding speed classifications
filled_traj_speed['hour'] = pd.to_datetime(
    filled_traj_speed['unix_timestamp'],
    unit='s',
    utc=True
).dt.tz_convert('Pacific/Auckland').dt.hour

# classify time of day
def classify_hour(h):
    if h >= 20 or h <= 6:
        return 'Nighttime'
    elif 7 <= h <= 9:
        return 'Morning Peak'
    elif 10 <= h <= 16:
        return 'Flat Peak'
    elif 17 <= h <= 19:
        return 'Evening Peak'

mapmatched_traj_speed['time_period'] = mapmatched_traj_speed['hour'].apply(classify_hour)
cloaked_traj_speed['time_period'] = cloaked_traj_speed['hour'].apply(classify_hour)
filled_traj_speed['time_period'] = filled_traj_speed['hour'].apply(classify_hour)


#%% must align point to road segment - spatial join to edges. 






#%%(v)    Changes in ROAD NETWORK COVERAGE - by road segment
print(traj_mapmatched.columns) # has road name but no osm id
print(traj_cloaked.columns)
print(traj_filled_release.columns) # no road segment 

#%% (vi) CHANGES IN SPEED ON ROAD NETWORK



