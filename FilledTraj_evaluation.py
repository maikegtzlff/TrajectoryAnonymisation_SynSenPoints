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


#%%
#(iv)   Changes in TRAJECTROY LENGTH (by user)

#(v)    Changes in ROAD NETWORK COVERAGE - by road segment

#(i)    Change in RoG and MCP (by user)

#(ii)   Change in MEDIAN SPEED by user
