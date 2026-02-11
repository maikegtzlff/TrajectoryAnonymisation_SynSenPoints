######################################################################################
################################## syn points ########################################
######################################################################################
#%% Figure 4, distribution of speed sources and median speed
#%% look at speed sources of syn trajectories
import geopandas as gpd
import numpy as np
    
tf = gpd.read_parquet(r"e:\paper2\Data\shortestpath_output\syntheticTrajPoints\filled_origPointId.parquet")
tf['RawVsSyn'] = np.where(tf['orig_point_id'].isna(), 'synthetic', 'raw')
print(tf.columns)
tf.head() # I don't this this is the df I was looking for, this is the release version with no info on raw vs syn

#%% calculate sampling rate
# make sure data are ordered correctly
tf = tf.sort_values(["tid_subid", "unix_timestamp"])

# time difference to previous point within each trajectory
tf["dt"] = (
    tf.groupby("tid_subid")["unix_timestamp"]
      .diff()
)

#%% look at syn points only
print(len(tf)) #7,334,941
traj_syn_dwnsmpld = tf[tf['RawVsSyn'] == 'synthetic']
print(len(traj_syn_dwnsmpld))  #523,739

print(traj_syn_dwnsmpld.columns)
traj_syn_dwnsmpld.head() 

#%% look at speed_course and median speed in km/h
traj_syn_dwnsmpld["speed_kmh"] = (traj_syn_dwnsmpld["speed_mps"] * 3.6).round(1)
traj_syn_dwnsmpld.head()

#%% look at the overal median speed
traj_syn_dwnsmpld["speed_kmh"].median()

#%% I want
# % of speed origins
# median speed based on speed origin
# both on one bar graph
import pandas as pd

# % of speed origins
# dont want it to say TomTom Aug, only TomTom or better traffic statistics
traj_syn_dwnsmpld["speed_source"] = traj_syn_dwnsmpld["speed_source"].replace("TomTom Aug", "traffic statistics")

speed_source_pct = (
    traj_syn_dwnsmpld["speed_source"]
    .value_counts(normalize=True)
    .mul(100)
)
print(speed_source_pct)

# median speed based on speed origin
syn_median_speed = (
    traj_syn_dwnsmpld.groupby("speed_source")["speed_kmh"]
      .median()
)
print(syn_median_speed)

#%% combine into one table
summary = (
    pd.DataFrame({
        "median_speed_kmh": syn_median_speed,
        "pct": speed_source_pct
    })
    .dropna()
    .sort_values("pct", ascending=True)  # ascending → biggest ends up on top in barh
)


#%%
def fmt_pct(p):
    if round(p, 1) > 0:
        return f"{p:.1f}%"
    else:
        # show enough decimals to make it visible
        return f"{p:.3f}%".rstrip("0").rstrip(".")# + "%"

import matplotlib.pyplot as plt
plt.style.use('ggplot') 
#plt.style.use('tableau-colorblind10')

fig, ax = plt.subplots(figsize=(8, 4))

# colour by data source
grey_categories = ["speed limit", "traffic statistics"]
# create color list
colors = [
    "dimgray" if str(label).lower() in grey_categories else "#383a6b"
    for label in summary.index
]
ax.barh(
    summary.index,
    summary["median_speed_kmh"],
    color=colors
)

fig.patch.set_facecolor('white')  # figure background
ax.set_facecolor('white')   
ax.grid(False)  

ax.set_xlabel("Median speed (km/h)")
ax.set_ylabel("Speed source")
#ax.set_ylabel(
#    "Speed source",
#    rotation=0,
#    ha="left",
#    va="bottom"
#)
#ax.yaxis.set_label_coords(-0.23, 1)

# labels INSIDE the bars
for i, (value, pct) in enumerate(
    zip(summary["median_speed_kmh"], summary["pct"])
):
    ax.text(
        value * 0.02,          
        i,
        fmt_pct(pct),
        va="center",
        ha="left",
        fontsize=10,
        #fontweight="bold",
        color="white"
    )

# Make axes lines visible
#for spine in ax.spines.values():
#    spine.set_visible(True)
#    spine.set_color('black')
#    spine.set_linewidth(1.2)  

# Show only the bottom spine
ax.spines['bottom'].set_visible(True)
ax.spines['bottom'].set_color('black')
ax.spines['bottom'].set_linewidth(0.5)

# Hide other spines
ax.spines['top'].set_visible(False)
ax.spines['left'].set_visible(False)
ax.spines['right'].set_visible(False)


from matplotlib.patches import Patch
legend_elements = [
    Patch(facecolor="#383a6b", label="Intrinsic"),
    Patch(facecolor="dimgray", label="Supplementary")
]
legend = ax.legend(
    handles=legend_elements,
    frameon=False,
    loc="lower right",              # anchor point of legend box
    bbox_to_anchor=(-0.28, 0.03),   # move it outside left
    fontsize=9
)
# Ensure legend text is same as ggplot style
for text in legend.get_texts():
    text.set_color("#555555")


plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig4DistributionOfSpeedSourceAndMedianSpedSourceSpeed.svg", dpi=300, bbox_inches='tight')
plt.show()



#%% median sampling rate - by trajectory? - unix_timestamp and tid_subid
# sampling rate before downsampling must have been 1 sec because a point was placed every second
median_dt = traj_syn_dwnsmpld["dt"].median()
print(median_dt) # 5

median_dt_per_tid = (
    traj_syn_dwnsmpld.groupby("tid_subid")["dt"]
      .median()
).reset_index()

print(median_dt_per_tid.dt.min())       # 1
print(median_dt_per_tid.dt.median())    # 4.5
print(median_dt_per_tid.dt.mean())      # 5.7
print(median_dt_per_tid.dt.std())       # 92.7
print(median_dt_per_tid.dt.max())       # 9,884 --> 2 h 45 min

#%% compare to only raw, i.e., not cloaked 




######################################################################################
######################################################################################
################################## user level evaluation ##############################
######################################################################################
#%%
import pandas as gpd
n_pts_trajs_u = pd.read_parquet(r"E:\paper2\Figures\dfs/InformationLoss_df.parquet")

#%% (1) boxplot for information loss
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

#plt.savefig(r"E:\paper2\Figures/IL_boxplot.png", dpi=300, bbox_inches='tight')


plt.show()


#%% 4.3 C (III) change in total distance recorded
length_total_u = pd.read_parquet(r'E:\paper2\Figures\dfs/totalTrajectoryLength_user.parquet')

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

#plt.savefig(r"E:\paper2\Figures/TrajectoryTotalLength_boxplot.png", dpi=300, bbox_inches='tight')

plt.show()


#%% ROG and MCP boxplot
# load data
rog_all = pd.read_csv(r"E:\paper2\Data\RadiusOfGyration_splits\rog.csv")
mcp_u_change = pd.read_parquet(r'E:\paper2\Figures\MCP/MCP_change.parquet')

# %%
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

plt.style.use('ggplot')

# --- Prepare data ---
rog_melt = rog_all.melt(
    value_vars=['pct_diff_cloaked_rog', 'pct_diff_filled_rog'],
    var_name='type',
    value_name='value'
)
rog_melt['release'] = rog_melt['type'].apply(lambda x: 'Cloaked' if 'cloaked' in x else 'Filled')
rog_melt['metric'] = 'RoG'

mcp_melt = mcp_u_change.melt(
    value_vars=['pct_diff_cloaked_mcp', 'pct_diff_filled_mcp'],
    var_name='type',
    value_name='value'
)
mcp_melt['release'] = mcp_melt['type'].apply(lambda x: 'Cloaked' if 'cloaked' in x else 'Filled')
mcp_melt['metric'] = 'MCP'

combined = pd.concat([rog_melt[['release','metric','value']],
                      mcp_melt[['release','metric','value']]])

# --- Combined labels for plotting order ---
combined['x_label'] = combined['metric'] + ' ' + combined['release']
box_order = ['RoG Cloaked', 'MCP Cloaked', 'RoG Filled', 'MCP Filled']

# --- Colors and hatches ---
box_colors = {
    'RoG Cloaked': '#cb1f73',  
    'RoG Filled': '#383a6b',   
    'MCP Cloaked': '#cb1f73',  
    'MCP Filled': '#383a6b'    
}
box_hatches = {
    'RoG Cloaked': '',   
    'RoG Filled': '',    
    'MCP Cloaked': '///',  
    'MCP Filled': '///'
}

# --- Manual x positions for tight groups ---
x_positions = [0, 0, 1.2, 1.2]
width = 0.4

# --- Plot ---
fig, ax = plt.subplots(figsize=(8,5))

for xpos, label in zip(x_positions, box_order):
    data = combined.loc[combined['x_label'] == label, 'value']
    offset = -0.2 if 'RoG' in label else 0.2
    bplot = ax.boxplot(
        data,
        positions=[xpos + offset],
        widths=width,
        patch_artist=True,
        showfliers=False
    )
    
    patch = bplot['boxes'][0]
    patch.set_facecolor(box_colors[label])
    patch.set_edgecolor('black')
    patch.set_hatch(box_hatches[label])
    
    for whisker in bplot['whiskers']:
        whisker.set_color('black')
        whisker.set_linewidth(1.2)
    for cap in bplot['caps']:
        cap.set_color('black')
        cap.set_linewidth(1.2)
    for median in bplot['medians']:
        median.set_color('black')
        median.set_linewidth(1.5)

# --- X-axis labels ---
ax.set_xticks([0, 1.2])
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14)

# --- Labels and title ---
ax.set_xlabel('Trajectory release version', fontsize=12)
ax.set_ylabel('Change in activity space (%)', fontsize=12)
ax.set_title('RoG and 95% MCP grouped by release', fontsize=14)

# --- Simplified legend ---
legend_patches = [
    Patch(facecolor='white', edgecolor='black', hatch='', label='RoG'),
    Patch(facecolor='white', edgecolor='black', hatch='///', label='MCP')
]
leg = ax.legend(handles=legend_patches, frameon=False,
                fontsize=10, title_fontsize=11, loc='upper right')

for text in leg.get_texts():
    text.set_color('black')

plt.tight_layout()
plt.show()


#%%


#%% more classic backup
#import pandas as pd
#import numpy as np
#import seaborn as sns
#import matplotlib.pyplot as plt

#plt.style.use('ggplot')

# === Prepare data ===

# Melt ROG
#rog_melt = rog_all.melt(
#    value_vars=['pct_diff_cloaked_rog', 'pct_diff_filled_rog'],
#    var_name='type',
#    value_name='value'
#)

#rog_melt['release'] = rog_melt['type'].apply(lambda x: 'Cloaked' if 'cloaked' in x else 'Filled')
#rog_melt['metric'] = 'RoG'

# Melt MCP
#mcp_melt = mcp_u_change.melt(
#    value_vars=['pct_diff_cloaked_mcp', 'pct_diff_filled_mcp'],
#    var_name='type',
#    value_name='value'
#)

#mcp_melt['release'] = mcp_melt['type'].apply(lambda x: 'Cloaked' if 'cloaked' in x else 'Filled')
#mcp_melt['metric'] = 'MCP'

# Combine into one DataFrame
#combined = pd.concat([rog_melt[['release','metric','value']], 
#                      mcp_melt[['release','metric','value']]])

# Optional: set order for nicer plotting
#release_order = ['Cloaked', 'Filled']
#metric_order = ['RoG','MCP']

# === Plot grouped boxplot ===
#fig, ax = plt.subplots(figsize=(8, 5))

#sns.boxplot(
#    x='release',
#    y='value',
#    hue='metric',
#    data=combined,
#    palette={'RoG':'#383a6b', 'MCP':'dimgray'},
#    showfliers=False
#)

# Optional: labels and title
#ax.set_xlabel('Trajectory release version')
#ax.set_ylabel('Change in activity space (%)')
#ax.set_title('RoG and 95% MCP grouped by release')

# Adjust legend
#legend = ax.legend(
    #title='Activity Space Measure',
#    frameon=False,
#    fontsize=9,
#    title_fontsize=10,
#    loc='upper right'
#)
#for text in legend.get_texts():
#    text.set_color("#555555")
#legend.get_title().set_color("#555555")

#ax.set_xticklabels(['t$_{c}$', 't$_{f}$'], fontsize=14)

#plt.tight_layout()
#plt.show()

