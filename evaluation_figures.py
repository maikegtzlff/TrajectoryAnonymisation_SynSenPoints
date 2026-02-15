#%% overall stats
import pandas as pd
t_raw = pd.read_csv(r'd:\data\raw_trajectories\topp100users_alltime\maike_test_all.csv')
print(len(t_raw))
t_raw.head()
# len 17,135,794
#%% look at this one instead
import geopandas as gpd
import glob
import os

folder_path = r"D:\paper2\Data\akl_traj"
parquet_files = glob.glob(os.path.join(folder_path, "*.parquet"))
akl_traj = gpd.GeoDataFrame(pd.concat([gpd.read_parquet(f) for f in parquet_files], ignore_index=True))
print(akl_traj.head())
print(len(akl_traj), "rows loaded") #13,538,034 --> 80% would be 10,830,427.2

#%%
akl_traj.uid.nunique() #99

#%% compare to map-matched
mapmatched_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/mapmatchedTraj_roadSegments_finalOSMID.parquet')
cloaked_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')
filled_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')
gdf = gpd.read_parquet(r"e:\paper2\Data\shortestpath_output\syntheticTrajPoints\filled_origPointId.parquet")

#%%
print(len(mapmatched_gdf)) #10492487
print(len(cloaked_gdf)) #6660294
print(len(filled_gdf))#7218135
print(len(gdf)) #7334941


#%%
print(mapmatched_gdf.datetime_loc_tz.min()) #2019-01-01 12:08:21+00:00
print(mapmatched_gdf.datetime_loc_tz.max()) #2020-11-30 23:59:55+00:00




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
    if round(p, 1) >= 0.1:
        return f"{p:.1f}%"
    else:
        return "<0.1%"
    
import matplotlib.pyplot as plt

with plt.style.context('ggplot'):  # use ggplot style locally
    fig, ax = plt.subplots(figsize=(8, 4))

    # colour by data source
    grey_categories = ["speed limit", "traffic statistics"]
    colors = [
        "dimgray" if str(label).lower() in grey_categories else "#383a6b"
        for label in summary.index
    ]
    ax.barh(
        summary.index,
        summary["median_speed_kmh"],
        color=colors
    )

    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.grid(False)

    ax.set_xlabel("Median speed (km/h)", fontsize=12)
    ax.set_ylabel("Speed source", fontsize=12)
    ax.tick_params(axis='y', labelsize=10)
    ax.tick_params(axis='x', labelsize=10)

    # Labels inside the bars
    for i, (value, pct) in enumerate(zip(summary["median_speed_kmh"], summary["pct"])):
        ax.text(
            value * 0.02,
            i,
            fmt_pct(pct),
            va="center",
            ha="left",
            fontsize=10,
            color="white"
        )

    # Only show bottom spine
    ax.spines['bottom'].set_visible(True)
    ax.spines['bottom'].set_color('black')
    ax.spines['bottom'].set_linewidth(0.5)
    ax.spines['top'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.spines['right'].set_visible(False)

    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor="#383a6b", label="Intrinsic"),
        Patch(facecolor="dimgray", label="Supplementary")
    ]
    #legend = ax.legend(
    #    handles=legend_elements,
    #    frameon=False,
    #    loc="lower right",
    #    bbox_to_anchor=(-0.28, 0.03),
    #    fontsize=10
    #)
    legend = ax.legend(
        handles=legend_elements,
        frameon=False,
        loc="lower right",  
        #bbox_to_anchor=(0.98, 0.99),
        fontsize=10
    )

    for text in legend.get_texts():
        text.set_color("#555555")

    ax.set_axisbelow(True)  # ensures grid is behind bars
    ax.xaxis.grid(True, linestyle=':', color='grey', linewidth=0.8, alpha=0.5)


    plt.tight_layout()
    plt.savefig(
        r"E:\paper2\Figures/Figures_final/fig4DistributionOfSpeedSourceAndMedianSpedSourceSpeed.svg",
        dpi=300,
        bbox_inches='tight'
    )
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
################################## user level evaluation #############################
######################################################################################
#%%
import pandas as gpd
n_pts_trajs_u = pd.read_parquet(r"E:\paper2\Figures\dfs/InformationLoss_df.parquet")
# melt the DataFrame to long format
n_pts_trajs_u_melt = n_pts_trajs_u.melt(value_vars=['il_cloaked', 'il_filled'],
                  var_name='type', value_name='il_value')

# %% (1) information loss - B style
#%% plotting
fig, ax = plt.subplots(figsize=(6, 4))
ax.set_facecolor('white')

# Spines
ax.spines['left'].set_color('black')
ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

# Horizontal grid lines
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

x_positions = [0, 1]
width = 0.4
annotation_color = 'black'
text_offset = 0.01 * (n_pts_trajs_u_melt['il_value'].max() - n_pts_trajs_u_melt['il_value'].min())

colors = ['#cb1f73', '#383a6b']  # mimic B color scheme

for i, col in enumerate(['il_cloaked', 'il_filled']):
    data = n_pts_trajs_u[col].dropna()
    bplot = ax.boxplot(
        data,
        positions=[x_positions[i]],
        widths=width,
        patch_artist=True,
        showfliers=False
    )
    patch = bplot['boxes'][0]
    patch.set_facecolor(colors[i])
    patch.set_edgecolor('black')

    for whisker in bplot['whiskers']:
        whisker.set_color('black')
        whisker.set_linewidth(1.2)
    for cap in bplot['caps']:
        cap.set_color('black')
        cap.set_linewidth(1.2)
    for median in bplot['medians']:
        median.set_color('black')
        median.set_linewidth(1.5)

    # Annotate quartiles
    Q1 = np.percentile(data, 25)
    median_val = np.median(data)
    Q3 = np.percentile(data, 75)
    lower_whisker = bplot['whiskers'][0].get_ydata()[1]
    upper_whisker = bplot['whiskers'][1].get_ydata()[1]
    quartiles = [lower_whisker, Q1, median_val, Q3, upper_whisker]
    
    for val in quartiles:
        val_clipped = np.clip(val, ax.get_ylim()[0], ax.get_ylim()[1])
        ax.text(
            x_positions[i],
            val_clipped + text_offset,
            f'{val:.1f}',
            ha='center',
            va='bottom',
            fontsize=8,
            color=annotation_color,
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.5),
            clip_on=True
        )

# X-axis labels like B
ax.set_xticks([0, 1])
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14, color=annotation_color)

ax.set_ylabel('Information loss (%)', fontsize=12, color=annotation_color)

# Invert y-axis
ax.invert_yaxis()

plt.tight_layout()
plt.show()




#%% (2) ROG and MCP boxplot
# load data
rog_all = pd.read_csv(r"E:\paper2\Data\RadiusOfGyration_splits\rog.csv")
mcp_u_change = pd.read_parquet(r'E:\paper2\Figures\MCP/MCP_change.parquet')

# %%
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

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

# --- Combined labels and box settings ---
combined['x_label'] = combined['metric'] + ' ' + combined['release']
box_order = ['RoG Cloaked', 'MCP Cloaked', 'RoG Filled', 'MCP Filled']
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
x_positions = [0, 0, 1.2, 1.2]
width = 0.4

# --- Plot ---
fig, ax = plt.subplots(figsize=(8,5))
ax.set_facecolor('white')

# Spines: only y-axis visible
ax.spines['left'].set_color('black')
ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

# Horizontal grid lines only
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

# --- Draw boxplots ---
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
    
    # --- Quartile annotations: lower whisker, Q1, median, Q3, upper whisker ---
    positions = ['whiskers','boxes','medians','boxes','whiskers']  # lower, Q1, median, Q3, upper
    values = [
        bplot['whiskers'][0].get_ydata()[1],  # lower whisker
        np.percentile(data, 25),
        np.median(data),
        np.percentile(data, 75),
        bplot['whiskers'][1].get_ydata()[1]   # upper whisker
    ]
    
    # place annotations with white opaque background
    for val in values:
        val_clipped = np.clip(val, ax.get_ylim()[0], ax.get_ylim()[1])
        ax.text(
            xpos + offset,
            val_clipped,
            f'{val:.1f}',
            ha='center',
            va='bottom',
            fontsize=10,
            color='black',
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.3),
            clip_on=True
        )

# --- X-axis labels ---
ax.set_xticks([0, 1.2])
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14)

# --- Labels ---
ax.set_ylabel('Change in activity space (%)', fontsize=12)

# --- Legend ---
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


#%% (3) change in total distance recorded
length_total_u = pd.read_parquet(r'E:\paper2\Figures\dfs/totalTrajectoryLength_user.parquet')
# Melted DataFrame
length_total_u_melt = length_total_u.melt(
    value_vars=['pct_diff_cloaked', 'pct_diff_filled'],
    var_name='type',
    value_name='dlength_value'
)


# %% (3) total distance recorded - B style
fig, ax = plt.subplots(figsize=(6, 4))
ax.set_facecolor('white')

# Spines
ax.spines['left'].set_color('black')
ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

# Horizontal grid
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

x_positions = [0, 1]
width = 0.4
annotation_color = 'black'
text_offset = 0.01 * (length_total_u_melt['dlength_value'].max() - length_total_u_melt['dlength_value'].min())

colors = ['#cb1f73', '#383a6b']  # mimic B color scheme

for i, col in enumerate(['pct_diff_cloaked', 'pct_diff_filled']):
    data = length_total_u[col][np.isfinite(length_total_u[col])]
    bplot = ax.boxplot(
        data,
        positions=[x_positions[i]],
        widths=width,
        patch_artist=True,
        showfliers=False
    )
    patch = bplot['boxes'][0]
    patch.set_facecolor(colors[i])
    patch.set_edgecolor('black')

    for whisker in bplot['whiskers']:
        whisker.set_color('black')
        whisker.set_linewidth(1.2)
    for cap in bplot['caps']:
        cap.set_color('black')
        cap.set_linewidth(1.2)
    for median in bplot['medians']:
        median.set_color('black')
        median.set_linewidth(1.5)

    # Annotate quartiles
    Q1 = np.percentile(data, 25)
    median_val = np.median(data)
    Q3 = np.percentile(data, 75)
    iqr = Q3 - Q1
    lower_whisker = data[data >= Q1 - 1.5*iqr].min()
    upper_whisker = data[data <= Q3 + 1.5*iqr].max()
    quartiles = [lower_whisker, Q1, median_val, Q3, upper_whisker]

    for val in quartiles:
        val_clipped = np.clip(val, ax.get_ylim()[0], ax.get_ylim()[1])
        ax.text(
            x_positions[i],
            val_clipped + text_offset,
            f'{val:.1f}',
            ha='center',
            va='bottom',
            fontsize=8,
            color=annotation_color,
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.5),
            clip_on=True
        )

# X-axis labels like B
ax.set_xticks([0, 1])
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14, color=annotation_color)

ax.set_xticks([0, 1])
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14, color=annotation_color)

ax.set_ylabel('Change in total distance recorded (%)', fontsize=12, color=annotation_color)

# Invert y-axis
ax.invert_yaxis()

plt.tight_layout()
plt.show()


#%% bocpxlots on one panel
# relies on parameters/df set before, i.e. combined

# ---------------- Panel with aligned baselines ----------------
fig, axs = plt.subplots(1, 3, figsize=(18,5), sharey=False)

# Common settings
annotation_color = '#555555'
box_colors = ['#cb1f73', '#383a6b']
width = 0.4
letter_labels = ['A','B','C']

x_positions = [0, 0.7]  # consistent spacing for all plots

# ---------------- Plot A ----------------
ax = axs[0]
ax.set_facecolor('white')
ax.spines['left'].set_color('black'); ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False); ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

for i, col in enumerate(['il_cloaked','il_filled']):
    data = n_pts_trajs_u[col].dropna()
    bplot = ax.boxplot(data, positions=[x_positions[i]], widths=width,
                       patch_artist=True, showfliers=False)
    patch = bplot['boxes'][0]; patch.set_facecolor(box_colors[i]); patch.set_edgecolor('black')
    for whisker in bplot['whiskers']: whisker.set_color('black'); whisker.set_linewidth(1.2)
    for cap in bplot['caps']: cap.set_color('black'); cap.set_linewidth(1.2)
    for median in bplot['medians']: median.set_color('black'); median.set_linewidth(1.5)

ax.set_xticks(x_positions)
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14, color=annotation_color)
ax.set_ylabel('Information loss (%)', fontsize=16, color=annotation_color)
ax.invert_yaxis()
ax.set_title(f'{letter_labels[0]}', loc='left', fontsize=16, fontweight='bold')

# ---------------- Plot B ----------------
ax = axs[1]
ax.set_facecolor('white')
ax.spines['left'].set_color('black'); ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False); ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

box_order = ['RoG Cloaked','MCP Cloaked','RoG Filled','MCP Filled']
x_positions_B = [0,0,1.2,1.2]
box_hatches = {'RoG Cloaked':'','RoG Filled':'','MCP Cloaked':'///','MCP Filled':'///'}

for xpos,label in zip(x_positions_B, box_order):
    data = combined.loc[combined['x_label']==label,'value']
    offset = -0.2 if 'RoG' in label else 0.2
    bplot = ax.boxplot(data, positions=[xpos+offset], widths=width, patch_artist=True, showfliers=False)
    patch = bplot['boxes'][0]; patch.set_facecolor(box_colors[0] if 'Cloaked' in label else box_colors[1])
    patch.set_edgecolor('black'); patch.set_hatch(box_hatches[label])
    for whisker in bplot['whiskers']: whisker.set_color('black'); whisker.set_linewidth(1.2)
    for cap in bplot['caps']: cap.set_color('black'); cap.set_linewidth(1.2)
    for median in bplot['medians']: median.set_color('black'); median.set_linewidth(1.5)

ax.set_xticks([0,1.2])
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14, color=annotation_color)
ax.set_ylabel('Change in activity space (%)', fontsize=16, color=annotation_color)
ax.set_title(f'{letter_labels[1]}', loc='left', fontsize=16, fontweight='bold')

# Add legend
from matplotlib.patches import Patch
legend_patches = [
    Patch(facecolor='white', edgecolor='black', hatch='', label='RoG'),
    Patch(facecolor='white', edgecolor='black', hatch='///', label='MCP')
]
ax.legend(handles=legend_patches, frameon=False, fontsize=14, title_fontsize=11, loc='upper right')

# ---------------- Plot C ----------------
ax = axs[2]
ax.set_facecolor('white')
ax.spines['left'].set_color('black'); ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False); ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

for i,col in enumerate(['pct_diff_cloaked','pct_diff_filled']):
    data = length_total_u[col][np.isfinite(length_total_u[col])]
    bplot = ax.boxplot(data, positions=[x_positions[i]], widths=width, patch_artist=True, showfliers=False)
    patch = bplot['boxes'][0]; patch.set_facecolor(box_colors[i]); patch.set_edgecolor('black')
    for whisker in bplot['whiskers']: whisker.set_color('black'); whisker.set_linewidth(1.2)
    for cap in bplot['caps']: cap.set_color('black'); cap.set_linewidth(1.2)
    for median in bplot['medians']: median.set_color('black'); median.set_linewidth(1.5)

ax.set_xticks(x_positions)
ax.set_xticklabels(['t$_{c}$','t$_{f}$'], fontsize=14, color=annotation_color)
ax.set_ylabel('Change in total distance recorded (%)', fontsize=16, color=annotation_color)
ax.invert_yaxis()
ax.set_title(f'{letter_labels[2]}', loc='left', fontsize=16, fontweight='bold')


#  to align the lines of A and B
axs[0].set_ylim(30, -110)   # Plot A
axs[1].set_ylim(-30, 110)   # Plot B


from matplotlib.patches import Patch

# Color legend (t_c vs t_f)
color_legend = [
    Patch(facecolor=box_colors[0], edgecolor='black', label='Cloaked trajectories (t$_{ c}$)'),
    Patch(facecolor=box_colors[1], edgecolor='black', label='Filled trajectories (t$_{ f}$)')
]

fig.legend(
    handles=color_legend,
    loc='lower center',
    ncol=2,
    frameon=False,
    fontsize=16,
    bbox_to_anchor=(0.5, -0.05)
)



plt.tight_layout(rect=[0, 0.05, 1, 1])
#plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig6_userbasedEvaluation_boxplots.svg", dpi=300, bbox_inches='tight')

plt.show()



######################################################################################
######################################################################################
####### 4.4.2 (6) spead of median and 85th percentile road segment level speed #######
######################################################################################
#%%
import pandas as pd
speed_stats = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge_AggregatedToEdge.parquet')
speed_stats.head()

#%% do not show significance results (all ***) - tested in Evaluation_RoadNetworkCoverage_Maps.py
#%% Grouped boxplot — coloured by trajectory type, hatched by metric
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

# Groups and colours
groups = ["t$_{m}$", "t$_{c}$", "t$_{f}$"]
group_colors = {
    "t$_{m}$": "#e03a3c",
    "t$_{c}$": "#cb1f73",
    "t$_{f}$": "#383a6b"
}

metrics = ["Median", "85th Percentile"]

# Extract data
data_median = [
    speed_stats["mm_rep_speed_kmh_median"].dropna(),
    speed_stats["c_rep_speed_kmh_median"].dropna(),
    speed_stats["f_rep_speed_kmh_median"].dropna()
]

data_p85 = [
    speed_stats["mm_rep_speed_kmh_p85"].dropna(),
    speed_stats["c_rep_speed_kmh_p85"].dropna(),
    speed_stats["f_rep_speed_kmh_p85"].dropna()
]

all_data = list(zip(data_median, data_p85))

# Layout parameters
width = 0.35
spacing = 1.6

fig, ax = plt.subplots(figsize=(10, 6))

# ----- Panel B styling -----
ax.set_facecolor('white')
ax.spines['left'].set_color('black')
ax.spines['left'].set_linewidth(1.5)
ax.spines['bottom'].set_visible(False)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.yaxis.grid(True, color='lightgrey', linestyle='--', linewidth=0.7)
ax.xaxis.grid(False)

# ----- Plot grouped boxplots -----
for i, (group_label, (median_data, p85_data)) in enumerate(zip(groups, all_data)):
    x_center = i * spacing
    
    for j, metric_data in enumerate([median_data, p85_data]):
        pos = x_center + (j - 0.5) * width
        
        bplot = ax.boxplot(
            metric_data,
            positions=[pos],
            widths=width,
            patch_artist=True,
            showfliers=False,
            medianprops=dict(color='black', linewidth=1.8),
            whiskerprops=dict(color='black', linewidth=1.2),
            capprops=dict(color='black', linewidth=1.2)
        )
        
        box = bplot['boxes'][0]
        box.set_facecolor(group_colors[group_label])
        box.set_edgecolor('black')
        
        # Hatch 85th percentile
        if j == 1:
            box.set_hatch('///')

# ----- Axes formatting -----
ax.set_xticks([i * spacing for i in range(len(groups))])
ax.set_xticklabels(groups, fontsize=14, color='#555555')

ax.set_ylabel("Speed (km/h)", fontsize=16, color='#555555')
ax.tick_params(axis='y', labelsize=12, colors='#555555')

# ----- Legend -----
#legend_elements = [
#    Patch(facecolor='white', edgecolor='black', label='Median'),
#    Patch(facecolor='white', edgecolor='black', hatch='///', label='85th Percentile')
#]

#ax.legend(
#    handles=legend_elements,
#    frameon=False,
#    fontsize=13,
#    loc='center left',
#    bbox_to_anchor=(1.02, 0.5)  # outside right
#)

from matplotlib.patches import Patch

# ----- Define legend items -----
legend_items = []

# Section 1: Speed statistic
legend_items.append(Patch(facecolor='none', edgecolor='none', label='Speed metric'))
legend_items.append(Patch(facecolor='white', edgecolor='black', label='Median'))
legend_items.append(Patch(facecolor='white', edgecolor='black', hatch='///', label='85th Percentile'))

# Section 2: Trajectory type
legend_items.append(Patch(facecolor='none', edgecolor='none', label='\nTrajectory release'))
legend_items.append(Patch(facecolor=group_colors["t$_{m}$"], edgecolor='black', label='Map-matched ($t_{m}$)'))
legend_items.append(Patch(facecolor=group_colors["t$_{c}$"], edgecolor='black', label='Cloaked ($t_{c}$)'))
legend_items.append(Patch(facecolor=group_colors["t$_{f}$"], edgecolor='black', label='Filled ($t_{f}$)'))

# ----- Add unified legend -----
leg = ax.legend(
    handles=legend_items,
    fontsize=13,
    loc='center left',
    bbox_to_anchor=(1.02, 0.5),  
    frameon=False,
    handlelength=1.5,
    handleheight=1.2,
    labelspacing=0.5,
    borderaxespad=0
)

# ----- Make the section titles bold explicitly -----
leg.get_texts()[0].set_fontweight('bold')  # Speed statistic
leg.get_texts()[3].set_fontweight('bold')  # Trajectory type


#plt.tight_layout(rect=[0, 0, 0.88, 1]) 
plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig9_roadLevelBasedEvaluation_MedianAnd85thPercentileSpeed_boxplots.svg", dpi=300, bbox_inches='tight')
plt.show()






#%%
######################################################################################
######################################################################################
##################### 4.3.4	Change in median speed by individuals ####################
######################################################################################
import pandas as pd
speed_class = pd.read_parquet(r'E:\paper2\Figures\dfs/speed_class_cleanedMax_150kmh.parquet')

#%% update speed class
#%% now class them as low to high speed
#	walking: 0 to 5km/h - if median speed is this low user is not driving
#   Low-speed: 5 to 20
#	Mid-speed 1: 20 to 40
#   Mid-speed 2: 40 to 60
#	High-speed 1: 60 to 80 km/h
#   High-speed 2: 80 to 150km/h

#%% look at histograms
#%% multiple trajectory versions on one historgam
#%% multiple trajectory versions on one histogram
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

# Set larger font sizes globally
plt.rcParams.update({
    'font.size': 16,
    'axes.titlesize': 16,
    'axes.labelsize': 16,
    'xtick.labelsize': 16,
    'ytick.labelsize': 16,
    'legend.fontsize': 16,
    'legend.title_fontsize': 16
})

# --- Configuration ---
speed_cols = ['mm_median_speed_class', 'c_median_speed_class', 'f_median_speed_class']
col_labels = {
    'mm_median_speed_class': "t$_{m}$",
    'c_median_speed_class': "t$_{c}$",
    'f_median_speed_class': "t$_{f}$"
}

# Ensure time_period is string
speed_class['time_period'] = speed_class['time_period'].astype(str)

# Stack order for speed classes (bottom to top)
stack_order = [
    'walking',
    'Low-speed',
    'Mid-speed 1',
    'Mid-speed 2',
    'High-speed 1',
    'High-speed 2'
]

# Color palette: yellow to red
palette = plt.get_cmap('YlOrRd')
colors = {cls: palette(i / (len(stack_order)-1)) for i, cls in enumerate(stack_order)}

# --- Compute percentages ---
percent_data = []
ordered_periods = ['Morning Peak', 'Flat Peak', 'Evening Peak', 'Nighttime']
speed_class['time_period'] = pd.Categorical(speed_class['time_period'],
                                            categories=ordered_periods,
                                            ordered=True)
time_periods = ordered_periods

for col in speed_cols:
    for tp in time_periods:
        subset = speed_class[speed_class['time_period'] == tp]
        counts = subset[col].value_counts(normalize=True)
        for cls in stack_order:
            pct = counts.get(cls, 0)  # default to 0 if class missing
            percent_data.append({
                'time_period': tp,
                'speed_type': col,
                'speed_class': cls,
                'percent': pct
            })

percent_df = pd.DataFrame(percent_data)


#%% update the bar chart with matching speed classes from analysis later on
import pandas as pd

# Define your new bins and labels
bins = [0, 5, 20, 30, 50, 70, 80, 110, float('inf')]
labels = [
    '0 to 5',
    '>5 to 20',
    '>20 to 30',
    '>30 to 50',
    '>50 to 70',
    '>70 to 80',
    '>80 to 110',
    '>110'
]

# List of columns to reclassify
speed_cols = ['mm_median_speed', 'c_median_speed', 'f_median_speed']

# Apply pd.cut to create new class columns
for col in speed_cols:
    speed_class[f'{col}_class_2'] = pd.cut(
        speed_class[col],
        bins=bins,
        labels=labels,
        right=False,       # interval is left-closed, right-open
        include_lowest=True
    )

# Check the new columns
speed_class[[f'{col}_class_2' for col in speed_cols]].head()

#%%
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

# Set larger font sizes globally
plt.rcParams.update({
    'font.size': 16,
    'axes.titlesize': 16,
    'axes.labelsize': 16,
    'xtick.labelsize': 16,
    'ytick.labelsize': 16,
    'legend.fontsize': 16,
    'legend.title_fontsize': 16
})

# --- Configuration ---
speed_cols = ['mm_median_speed_class_2', 'c_median_speed_class_2', 'f_median_speed_class_2']
col_labels = {
    'mm_median_speed_class_2': "t$_{m}$",
    'c_median_speed_class_2': "t$_{c}$",
    'f_median_speed_class_2': "t$_{f}$"
}

# Ensure time_period is string
speed_class['time_period'] = speed_class['time_period'].astype(str)

# Stack order for speed classes (bottom to top)
stack_order = [
    '0 to 5',
    '>5 to 20',
    '>20 to 30',
    '>30 to 50',
    '>50 to 70',
    '>70 to 80',
    '>80 to 110',
    '>110'
]

# Color palette: yellow to red
palette = plt.get_cmap('YlOrRd')
colors = {cls: palette(i / (len(stack_order)-1)) for i, cls in enumerate(stack_order)}

# --- Compute percentages ---
percent_data = []
ordered_periods = ['Morning Peak', 'Flat Peak', 'Evening Peak', 'Nighttime']
speed_class['time_period'] = pd.Categorical(speed_class['time_period'],
                                            categories=ordered_periods,
                                            ordered=True)
time_periods = ordered_periods

for col in speed_cols:
    for tp in time_periods:
        subset = speed_class[speed_class['time_period'] == tp]
        counts = subset[col].value_counts(normalize=True)
        for cls in stack_order:
            pct = counts.get(cls, 0)  # default to 0 if class missing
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
gap_between_periods = 0.2

# Compute x positions and labels
all_positions = []
all_labels = []
for j, tp in enumerate(time_periods):
    base = j * (len(speed_cols) * bar_width + gap_between_periods)
    for i, col in enumerate(speed_cols):
        pos = base + i * bar_width
        all_positions.append(pos)
        all_labels.append(col_labels[col])

# Draw bars
for i, col in enumerate(speed_cols):
    left = [j * (len(speed_cols) * bar_width + gap_between_periods) + i * bar_width for j in range(len(time_periods))]
    bottom = [0]*len(time_periods)
    
    for cls in stack_order:
        heights = percent_df[(percent_df['speed_type']==col) & (percent_df['speed_class']==cls)]['percent'].values
        ax.bar(
            left,
            heights,
            bar_width,
            bottom=bottom,
            color=colors[cls],
            edgecolor='white',
            linewidth=0.8
        )
        bottom = [b + h for b, h in zip(bottom, heights)]

# X-axis labels (tm, tc, tf)
ax.set_xticks(all_positions)
ax.set_xticklabels(all_labels)

# Add top-level labels for time periods
for j, tp in enumerate(time_periods):
    base = j * (len(speed_cols) * bar_width + gap_between_periods)
    mid = base + (len(speed_cols)-1)/2 * bar_width
    ax.text(
        mid,
        1.02,  # slightly above 100%
        tp,
        ha='center',
        va='bottom',
        transform=ax.get_xaxis_transform(),
        fontsize=16,
        fontweight='bold'
    )

# --- Y-axis formatting ---
ax.yaxis.set_major_formatter(PercentFormatter(1.0))
ax.set_ylabel('Percentage of trajectory points')

# Remove grey background
ax.set_facecolor('white')

# Horizontal dotted lines
ax.yaxis.grid(True, linestyle=':', color='grey', linewidth=0.8, alpha=0.5)

# Show only left spine as y-axis line
ax.spines['left'].set_visible(True)
ax.spines['left'].set_linewidth(1.5)
ax.spines['left'].set_color('black')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.spines['bottom'].set_visible(False)

# --- Legend on the right with numeric ranges ---
numeric_labels = stack_order  # already numeric bins
legend_handles = [plt.Rectangle((0,0),1,1,color=colors[cls]) for cls in stack_order]

leg = ax.legend(
    legend_handles,
    numeric_labels,
    title='Speed (km/h)',
    loc='center left',
    bbox_to_anchor=(1.02, 0.65),  # right of axes, centered vertically
    ncol=1,
    frameon=False
)
leg.get_title().set_fontweight('bold')

# --- Add explanatory lines under the legend ---
fig.text(
    0.84,  # x-position in figure coordinates
    0.29,  # y-position in figure coordinates
    "Trajectory release",
    ha='left',
    va='top',
    fontsize=16,
    weight='bold'   
)
fig.text(
    0.84,  
    0.25,  
    "Map-matched (t$_{m}$)\n"
    "Cloaked (t$_{c}$)\n"
    "Filled (t$_{f}$)",
    ha='left',
    va='top',
    fontsize=16,
    weight='normal'
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig7_MedianSpeedUserTimeOfDay_stackedBars_v2.svg", dpi=300, bbox_inches='tight')
plt.show()





#%%
######################################################################################
######################################################################################
####### 4.4.3 Road segments with aggregate speeds classed as speeding incident  ######
######################################################################################
#%%
import pandas as pd
speed_stats2 = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge_AggregatedToEdge.parquet')
# this is for all of Auckland

#%%
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Apply ggplot style
plt.style.use('ggplot')

# Create new columns: median over maxspeed and p85 over maxspeed
speed_stats2['mm_median_over_maxspeed'] = speed_stats2['mm_rep_speed_kmh_median'] > speed_stats2['maxspeed'] + 4
speed_stats2['mm_p85_over_maxspeed'] = speed_stats2['mm_rep_speed_kmh_p85'] > speed_stats2['maxspeed'] + 4

speed_stats2['c_median_over_maxspeed'] = speed_stats2['c_rep_speed_kmh_median'] > speed_stats2['maxspeed'] + 4
speed_stats2['c_p85_over_maxspeed'] = speed_stats2['c_rep_speed_kmh_p85'] > speed_stats2['maxspeed'] + 4

speed_stats2['f_median_over_maxspeed'] = speed_stats2['f_rep_speed_kmh_median'] > speed_stats2['maxspeed'] + 4
speed_stats2['f_p85_over_maxspeed'] = speed_stats2['f_rep_speed_kmh_p85'] > speed_stats2['maxspeed'] + 4

cols = [
    "mm_median_over_maxspeed",
    "mm_p85_over_maxspeed",
    "c_median_over_maxspeed",
    "c_p85_over_maxspeed",
    "f_median_over_maxspeed",
    "f_p85_over_maxspeed",
]

# Proportion of True
prop = speed_stats2[cols].mean()
df = prop.reset_index()
df.columns = ["metric", "value"]

df["value"] = df["value"] *100

# Parse method + statistic
df["method"] = df["metric"].str.extract(r"^(mm|c|f)")
df["stat"] = df["metric"].str.extract(r"(median|p85)")

method_map = {
    "mm": "t$_{m}$",
    "c": "t$_{c}$",
    "f": "t$_{f}$"
}

df["method"] = df["method"].map(method_map)



#%%
#%% Plot parameters
bar_order = ["t$_{m}$", "t$_{c}$", "t$_{f}$"]
colors = {
    "t$_{m}$": "#e03a3c",   # Map-matched
    "t$_{c}$": "#cb1f73",   # Cloaked
    "t$_{f}$": "#383a6b"    # Filled
}

stats = ["median", "p85"]
x = np.arange(len(stats))
width = 0.25

plt.figure(figsize=(10, 5))
ax = plt.gca()  # get current axes

# White background and no default grid
ax.set_facecolor('white')
ax.grid(False)

all_positions = []
all_labels = []

# Draw bars with individual x-axis positions for each bar
for i, method in enumerate(bar_order):
    vals = (
        df[df["method"] == method]
        .set_index("stat")
        .loc[stats, "value"]
    )
    bar_positions = x + i * width
    all_positions.extend(bar_positions)
    all_labels.extend([method for _ in stats])
    
    bars = ax.bar(
        bar_positions,
        vals,
        width,
        color=colors[method],
        edgecolor='black'
    )

    # Add max value inside each bar
    for bar, val in zip(bars, vals):
        #print(vals)
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val - 2,  # inside the bar
            f"{val:.0f}%",
            ha='center',
            va='top',
            fontsize=14,
            color='white',
            fontweight='bold'
        )

# Set x-ticks for every bar
ax.set_xticks(all_positions)
ax.set_xticklabels(all_labels, fontsize=16)
ax.set_ylabel("Road segments over speed limit (%)", fontsize=16)

# Add top-level group labels
group_labels = ["Median speed", "85th percentile speed"]
for i, label in enumerate(group_labels):
    group_center = x[i] + width * (len(bar_order) - 1) / 2
    ax.text(
        group_center,
        1.02,
        label,
        ha='center',
        va='bottom',
        fontsize=16,
        fontweight='bold',
        transform=ax.get_xaxis_transform()
    )

# --- Add y-axis line and horizontal dotted lines ---
ax.spines['left'].set_visible(True)
ax.spines['left'].set_linewidth(1.5)
ax.spines['left'].set_color('black')

ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.spines['bottom'].set_visible(False)

# Horizontal dotted lines for y-axis ticks
ax.yaxis.grid(True, linestyle=':', color='grey', alpha=0.5, linewidth=0.8)
ax.set_axisbelow(True)  # ensures grid is below bars


from matplotlib.patches import Patch
# Dummy patch for the title
title_patch = Patch(facecolor='white', edgecolor='white', alpha=0, label='Trajectory release')
# Patches for each method
method_patches = [
    Patch(facecolor=colors["t$_{m}$"], edgecolor='black', label='map-matched (t$_{m}$)'),
    Patch(facecolor=colors["t$_{c}$"], edgecolor='black', label='cloaked (t$_{c}$)'),
    Patch(facecolor=colors["t$_{f}$"], edgecolor='black', label='filled (t$_{f}$)')
]
# Combine into one list
legend_handles = [title_patch] + method_patches
# Add horizontal legend under the plot
leg = ax.legend(
    handles=legend_handles,
    loc='upper center',
    bbox_to_anchor=(0.41, -0.15),  # adjust vertical position
    ncol=4,                        # one for title + 3 methods
    frameon=False,
    fontsize=14,
    columnspacing=0.8 
)
# Make the first entry (title) bold
leg.get_texts()[0].set_fontweight('bold')

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig11_speedingincidents4kmh_allAkl.svg", dpi=300, bbox_inches='tight')
plt.show()



#%% rerun the statistcal tests on updated speed classification
from scipy.stats import friedmanchisquare

# --- MEDIAN over max ---
cols_median = [
    "mm_median_over_maxspeed",
    "c_median_over_maxspeed",
    "f_median_over_maxspeed"
]

stat_med, p_med = friedmanchisquare(
    speed_stats2[cols_median[0]].astype(int),
    speed_stats2[cols_median[1]].astype(int),
    speed_stats2[cols_median[2]].astype(int)
)

print(f"Friedman test (Median over max): stat={stat_med:.4f}, p={p_med:.6f}")


# --- 85th percentile over max ---
cols_p85 = [
    "mm_p85_over_maxspeed",
    "c_p85_over_maxspeed",
    "f_p85_over_maxspeed"
]

stat_p85, p_p85 = friedmanchisquare(
    speed_stats2[cols_p85[0]].astype(int),
    speed_stats2[cols_p85[1]].astype(int),
    speed_stats2[cols_p85[2]].astype(int)
)

print(f"Friedman test (P85 over max): stat={stat_p85:.4f}, p={p_p85:.6f}")

#%%from scipy.stats import wilcoxon
from scipy.stats import wilcoxon
import itertools

pairs = [
    ("Original", "Cloaked"),
    ("Original", "Filled"),
    ("Cloaked", "Filled")
]

cols_median_pairs = [
    ("mm_median_over_maxspeed","c_median_over_maxspeed"),
    ("mm_median_over_maxspeed","f_median_over_maxspeed"),
    ("c_median_over_maxspeed","f_median_over_maxspeed")
]

print("\nPairwise Wilcoxon tests (Median over max):")

p_values = []

for (label_a, label_b), (col1, col2) in zip(pairs, cols_median_pairs):
    stat, p = wilcoxon(
        speed_stats2[col1].astype(int),
        speed_stats2[col2].astype(int)
    )
    p_values.append(p)
    print(f"{label_a} vs {label_b}: stat={stat:.4f}, p={p:.6f}")

# Bonferroni correction
print("\nBonferroni corrected p-values:")
for pair, p in zip(pairs, p_values):
    print(f"{pair}: corrected p = {min(p * 3, 1):.6f}")

#%%
from scipy.stats import wilcoxon
import itertools

pairs = [
    ("Original", "Cloaked"),
    ("Original", "Filled"),
    ("Cloaked", "Filled")
]

cols_median_pairs = [
    ("mm_p85_over_maxspeed","c_p85_over_maxspeed"),
    ("mm_p85_over_maxspeed","f_p85_over_maxspeed"),
    ("c_p85_over_maxspeed","f_p85_over_maxspeed")
]

print("\nPairwise Wilcoxon tests (p85 over max):")

p_values = []

for (label_a, label_b), (col1, col2) in zip(pairs, cols_median_pairs):
    stat, p = wilcoxon(
        speed_stats2[col1].astype(int),
        speed_stats2[col2].astype(int)
    )
    p_values.append(p)
    print(f"{label_a} vs {label_b}: stat={stat:.4f}, p={p:.6f}")

# Bonferroni correction
print("\nBonferroni corrected p-values for p85:")
for pair, p in zip(pairs, p_values):
    print(f"{pair}: corrected p = {min(p * 3, 1):.6f}")



#%% propotion of segments classified as speedining in each dataset
for col in cols_median:
    print(col, speed_stats2[col].mean())


#%% efect size ofr fredman
n = len(speed_stats2)
k = 3  # number of conditions
W = stat_med / (n * (k - 1))
print("Kendall's W (median):", W)
# Kendall's W (median): 0.036254629856179735 = small

#%% McNemar-Style Change Counts (Direction of Change)
import pandas as pd

def mcnemar_counts(df, col_a, col_b):
    table = pd.crosstab(df[col_a], df[col_b])
    print(f"\nTransition table: {col_a} → {col_b}")
    print(table)

    # Extract directional changes
    a_to_b = table.loc[1,0] if (1 in table.index and 0 in table.columns) else 0
    b_to_a = table.loc[0,1] if (0 in table.index and 1 in table.columns) else 0

    print(f"\nSpeeding → Not speeding: {a_to_b}")
    print(f"Not speeding → Speeding: {b_to_a}")
    print(f"Net change (B - A): {b_to_a - a_to_b}")

mcnemar_counts(speed_stats2, 
               "mm_median_over_maxspeed", 
               "c_median_over_maxspeed")

mcnemar_counts(speed_stats2, 
               "mm_median_over_maxspeed", 
               "f_median_over_maxspeed")

# how many segments switched?
# in which direaction
# is change symmetric

#Transition table: mm_median_over_maxspeed → c_median_over_maxspeed
#c_median_over_maxspeed   False  True 
#mm_median_over_maxspeed              
#False                    42274    284
#True                       437  28638

#Speeding → Not speeding: 437
#Not speeding → Speeding: 284
#Net change (B - A): -53
# --> cloaking slightly reduces speeding classification (net 153 segments).

#Transition table: mm_median_over_maxspeed → f_median_over_maxspeed
#f_median_over_maxspeed   False  True 
#mm_median_over_maxspeed              
#False                    38867   3691
#True                       428  28647

#Speeding → Not speeding: 428
#Not speeding → Speeding: 3691
#Net change (B - A): +3263

#%% Cochran's Q (for repeated biary testing) - global est
from statsmodels.stats.contingency_tables import cochrans_q

binary_data = speed_stats2[
    ["mm_median_over_maxspeed",
     "c_median_over_maxspeed",
     "f_median_over_maxspeed"]
].astype(int)

q_stat = cochrans_q(binary_data)

print("Cochran's Q statistic:", q_stat.statistic)
print("p-value:", q_stat.pvalue)

# tests whether the probability of speeding differs across the three datasets

#%% test speed maginutde differences (actual km/h)
from scipy.stats import wilcoxon
import numpy as np

def wilcoxon_clean(col1, col2):
    df = speed_stats2[[col1, col2]].dropna()
    stat, p = wilcoxon(df[col1], df[col2])
    diff = df[col2] - df[col1]
    
    print(f"\n{col1} vs {col2}")
    print(f"n used: {len(df)}")
    print(f"Wilcoxon stat: {stat:.4f}, p={p:.6e}")
    print("Median change (km/h):", np.median(diff))
    print("Mean change (km/h):", np.mean(diff))

wilcoxon_clean("mm_rep_speed_kmh_median",
               "c_rep_speed_kmh_median")

wilcoxon_clean("mm_rep_speed_kmh_median",
               "f_rep_speed_kmh_median")

wilcoxon_clean("c_rep_speed_kmh_median",
               "f_rep_speed_kmh_median")

#mm_rep_speed_kmh_median vs c_rep_speed_kmh_median
#n used: 68130
#Wilcoxon stat: 7597559.0000, p=2.584938e-23
#Median change (km/h): 0.0
#Mean change (km/h): 0.016770799790411257

#mm_rep_speed_kmh_median vs f_rep_speed_kmh_median
#n used: 68166
#Wilcoxon stat: 494302311.5000, p=3.193383e-151
#Median change (km/h): 0.0
#Mean change (km/h): 0.22481033721510377

#c_rep_speed_kmh_median vs f_rep_speed_kmh_median
#n used: 68081
#Wilcoxon stat: 465784683.5000, p=1.068028e-222
#Median change (km/h): 0.0
#Mean change (km/h): 0.1975476349855085

#%% median speed change (effect size in km/h)
for col1, col2 in pairs_speed:
    diff = speed_stats2[col2] - speed_stats2[col1]
    print(f"\n{col1} → {col2}")
    print("Median change (km/h):", np.median(diff))
    print("Mean change (km/h):", np.mean(diff))

#%% effect size for wilcoxon
from scipy.stats import norm

def wilcoxon_effect_size(stat, n):
    z = (stat - (n*(n+1)/4)) / np.sqrt(n*(n+1)*(2*n+1)/24)
    r = z / np.sqrt(n)
    return r

n = len(speed_stats2)

# Example for mm vs c
stat, _ = wilcoxon(speed_stats2["mm_rep_speed_kmh_median"],
                   speed_stats2["c_rep_speed_kmh_median"])

r = wilcoxon_effect_size(stat, n)
print("Effect size r:", r)

#%%
near_threshold = np.abs(
    speed_stats2["mm_rep_speed_kmh_median"] - (speed_stats2["maxspeed"]+4)
) <= 0.5

print("Segments within ±0.5 km/h of limit:",
      near_threshold.mean())

#%%
new_speeders = (
    (speed_stats2["mm_median_over_maxspeed"] == False) &
    (speed_stats2["f_median_over_maxspeed"] == True)
)

near_before = np.abs(
    speed_stats2.loc[new_speeders, "mm_rep_speed_kmh_median"] -
    (speed_stats2.loc[new_speeders, "maxspeed"] +4)
) <= 0.5

print("Share of newly-speeding segments within ±0.5 km/h originally:",
      near_before.mean())






#maps
######################################################################################
######################################################################################
################### 4.41 (metric 5) points on road: network coverage map  ############
######################################################################################
#%% map 1: counts per road segment for each trajectory release version
import pandas as pd
import geopandas as gpd

n_trajPts_edge = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/countsOnEdges.parquet')
osm_roads_akl = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype("int64")
osm_roads_akl.to_crs(2193, inplace=True) 

gdf = osm_roads_akl.merge(n_trajPts_edge, on='osm_id', how="left")




#%% jenks
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

# Columns and titles
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = ["Map-matched", "Cloaked", "Filled"]

n_bins = 5
cmap = plt.get_cmap("Reds")
nan_color = "#eeeeee"   # light grey for NaN
zero_color = "#999999"  # darker grey for zero

# ------------------------------------------------------------------
# JENKS BREAKS (shared across all maps, excluding 0 and NaN)
# ------------------------------------------------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[(all_values > 0) & all_values.notna()]

jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
bins = np.concatenate(([valid.min()], jenks.bins))

# Colors for bins
colors_list = [cmap(j / n_bins) for j in range(n_bins)]

# ------------------------------------------------------------------
# FIGURE
# ------------------------------------------------------------------
fig = plt.figure(figsize=(18, 6))
gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 0.05], wspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = fig.add_subplot(gs[0, i])
    values = gdf[col].astype(float)

    # Default all NaN
    color_series = pd.Series(nan_color, index=gdf.index)

    # Zeros
    mask_zero = values == 0
    color_series.loc[mask_zero] = zero_color

    # Positive values → Jenks bins
    mask_valid = values > 0
    bin_ids = np.digitize(values[mask_valid], bins, right=True) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)

    color_series.loc[mask_valid] = [colors_list[i] for i in bin_ids]

    # Plot
    gdf.plot(
        color=color_series,
        edgecolor='black',
        linewidth=0.3,
        ax=ax
    )
    ax.set_title(title)
    ax.set_axis_off()

# ------------------------------------------------------------------
# LEGEND (zeros, NaNs, Jenks classes)
# ------------------------------------------------------------------
handles = [
    Patch(facecolor=nan_color, edgecolor='black', label='No data'),
    Patch(facecolor=zero_color, edgecolor='black', label='Zero')
]

for i in range(n_bins):
    label = f"{int(bins[i])} – {int(bins[i+1])}"
    handles.append(Patch(facecolor=colors_list[i], edgecolor='black', label=label))

ax_legend = fig.add_subplot(gs[0, 3])
ax_legend.axis('off')
ax_legend.legend(
    handles=handles,
    loc='center',
    title="Points on road",
    frameon=False
)

plt.show()

#%% maps on top of each other
# %%
# %%
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import mapclassify
from matplotlib.patches import Patch

# ----------------------------
# Columns and titles
# ----------------------------
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = [
    "A Map-matched trajectories (t$_{m}$)",
    "B Cloaked trajectories (t$_{c}$)",
    "C Filled trajectories (t$_{f}$)"
]

n_bins = 5
cmap = plt.get_cmap("YlOrRd")  # yellow → orange → red
nan_color = "#eeeeee"   # light grey for NaN
zero_color = "#999999"  # darker grey for zero

# ----------------------------
# JENKS BREAKS (shared across all maps, excluding 0 and NaN)
# ----------------------------
all_values = pd.concat([gdf[col].astype(float) for col in cols])
valid = all_values[(all_values > 0) & all_values.notna()]

jenks = mapclassify.NaturalBreaks(valid, k=n_bins)
bins = np.concatenate(([valid.min()], jenks.bins))

# Colors for bins
colors_list = [cmap(0.2 + 0.8 * j / n_bins) for j in range(n_bins)]

# ----------------------------
# FIGURE (vertical maps, side legend)
# ----------------------------
fig = plt.figure(figsize=(10, 12))  # taller to fit legend
gs = fig.add_gridspec(3, 2, width_ratios=[1, 0.2], hspace=0.05, wspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = fig.add_subplot(gs[i, 0])
    values = gdf[col].astype(float)

    # Default all NaN
    color_series = pd.Series(nan_color, index=gdf.index)

    # Zeros
    mask_zero = values == 0
    color_series.loc[mask_zero] = zero_color

    # Positive values → Jenks bins
    mask_valid = values > 0
    bin_ids = np.digitize(values[mask_valid], bins, right=True) - 1
    bin_ids = np.clip(bin_ids, 0, n_bins - 1)
    color_series.loc[mask_valid] = [colors_list[j] for j in bin_ids]

    # Plot map
    gdf.plot(
        color=color_series,
        edgecolor='black',
        linewidth=0.3,
        ax=ax
    )
    ax.set_axis_off()

    # Add title above the map using axes fraction (independent of axes size)
    ax.text(
        0.04,          # left
        1,             # slightly above axes top
        title,
        ha='left',
        va='bottom',
        fontweight='bold',
        fontsize=16,
        transform=ax.transAxes
    )



# ----------------------------
# LEGEND (right side)
# ----------------------------
handles = [
    Patch(facecolor=nan_color, edgecolor='none', label='No data'),
    Patch(facecolor=zero_color, edgecolor='none', label='Zero')
]

for i in range(n_bins):
    label = f"{int(bins[i])} – {int(bins[i+1])}"
    handles.append(Patch(facecolor=colors_list[i], edgecolor='none', label=label))

# Create a "title" patch (invisible) for legend title
title_patch = Patch(facecolor='none', edgecolor='none', label='Number of points\non road')

# Legend handles with title first
all_handles = [title_patch] + handles

# Side legend
ax_legend = fig.add_subplot(gs[:, 1])
ax_legend.axis('off')

leg = ax_legend.legend(
    handles=all_handles,
    loc='upper left',
    frameon=False,
    handlelength=1,    # length of color boxes
    handletextpad=0.5, # space between box and text
    labelspacing=1.2,  # vertical spacing
    fontsize=12
)

# Make first entry (title) bold
leg.get_texts()[0].set_fontweight('bold')

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig8_roadnetworkCogerage_pointsOnRoads.svg", dpi=300, bbox_inches='tight')
plt.show()


#%% updated legend
# %%
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

# ----------------------------
# Columns and titles
# ----------------------------
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = [
    "A Map-matched trajectories (t$_{m}$)",
    "B Cloaked trajectories (t$_{c}$)",
    "C Filled trajectories (t$_{f}$)"
]

# ----------------------------
# Classification
# ----------------------------
n_bins = 4  # number of bins
cmap = plt.get_cmap("YlOrRd")  # yellow → orange → red
nan_color = "#eeeeee"   # light grey for NaN
zero_color = "#999999"  # darker grey for zero

custom_bins = [0, 500, 1500, 5000, 15000, np.inf]  # last bin is >15000
bin_labels = [
    '1 – 500',
    '>500 – 1500',
    '>1500 – 5000',
    '>5000 – 15000',
    '>15000'
]

colors_list = [cmap(0.2 + 0.8 * j / (len(bin_labels)-1)) for j in range(len(bin_labels))]

# ----------------------------
# FIGURE (vertical maps, side legend)
# ----------------------------
fig = plt.figure(figsize=(10, 12))  # taller to fit legend
gs = fig.add_gridspec(3, 2, width_ratios=[1, 0.2], hspace=0.05, wspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = fig.add_subplot(gs[i, 0])
    values = gdf[col].astype(float)

    # Default all NaN
    color_series = pd.Series(nan_color, index=gdf.index)

    # Zero values
    mask_zero = values == 0
    color_series.loc[mask_zero] = zero_color

    # Positive values → custom bins
    mask_valid = values > 0
    bin_ids = np.digitize(values[mask_valid], bins=custom_bins, right=True) - 1
    bin_ids = np.clip(bin_ids, 0, len(bin_labels) - 1)
    color_series.loc[mask_valid] = [colors_list[j] for j in bin_ids]

    # Plot map
    gdf.plot(
        color=color_series,
        edgecolor='black',
        linewidth=0.3,
        ax=ax
    )
    ax.set_axis_off()

    # Add centered title above the map
    ax.text(
        0.03,            # center
        1,        # slightly above axes top
        title,
        ha='center',    # horizontally center
        va='bottom',
        fontweight='bold',
        fontsize=16,
        transform=ax.transAxes
    )

# ----------------------------
# LEGEND (right side)
# ----------------------------
handles = [
    Patch(facecolor=nan_color, edgecolor='none', label='No data'),
    Patch(facecolor=zero_color, edgecolor='none', label='Zero')
]

for i, label in enumerate(bin_labels):
    handles.append(Patch(facecolor=colors_list[i], edgecolor='none', label=label))

# Invisible "title" patch for legend
title_patch = Patch(facecolor='none', edgecolor='none', label='Number of points\non road')
all_handles = [title_patch] + handles

# Side legend
ax_legend = fig.add_subplot(gs[:, 1])
ax_legend.axis('off')

leg = ax_legend.legend(
    handles=all_handles,
    loc='upper left',
    frameon=False,
    handlelength=1,    # length of color boxes
    handletextpad=0.5, # space between box and text
    labelspacing=1.2,  # vertical spacing
    fontsize=12
)

# Make first entry (title) bold
leg.get_texts()[0].set_fontweight('bold')

plt.tight_layout()
#plt.savefig(r"E:\paper2\Figures/Figures_final/fig8_roadnetworkCogerage_pointsOnRoads_custombins.svg", dpi=300, bbox_inches='tight')
plt.show()




#%% bottom legend
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

# ----------------------------
# Columns and titles
# ----------------------------
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
titles = [
    "A Map-matched trajectories (t$_{m}$)",
    "B Cloaked trajectories (t$_{c}$)",
    "C Filled trajectories (t$_{f}$)"
]

# ----------------------------
# Colors and special cases
# ----------------------------
cmap = plt.get_cmap("YlOrRd")
nan_color = "#eeeeee"
zero_color = "#999999"

# ----------------------------
# Custom classification
# ----------------------------
custom_bins = [0, 500, 1500, 5000, 15000, np.inf]
bin_labels = [
    '1 – 500',
    '>500 – 1500',
    '>1500 – 5000',
    '>5000 – 15000',
    '>15000'
]

colors_list = [cmap(0.2 + 0.8 * j / (len(bin_labels)-1)) for j in range(len(bin_labels))]

# ----------------------------
# Figure setup
# ----------------------------
fig, axs = plt.subplots(3, 1, figsize=(10, 14))
plt.subplots_adjust(hspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = axs[i]
    values = gdf[col].astype(float)

    color_series = pd.Series(nan_color, index=gdf.index)
    mask_zero = values == 0
    color_series.loc[mask_zero] = zero_color

    mask_valid = values > 0
    bin_ids = np.digitize(values[mask_valid], custom_bins, right=True) - 1
    bin_ids = np.clip(bin_ids, 0, len(colors_list)-1)
    color_series.loc[mask_valid] = [colors_list[j] for j in bin_ids]

    gdf.plot(
        color=color_series,
        edgecolor='black',
        linewidth=0.3,
        ax=ax
    )
    ax.set_axis_off()
    ax.text(
        0.5, 1.02,
        title,
        ha='center',
        va='bottom',
        fontweight='bold',
        fontsize=16,
        transform=ax.transAxes
    )

# ----------------------------
# Create legend handles
# ----------------------------

# Top row: include legend title as first patch (transparent)
title_patch = Patch(facecolor='none', edgecolor='none', label='Number of points on road')

top_handles = [
    title_patch,
    Patch(facecolor=nan_color, edgecolor='black', label='No data'),
    Patch(facecolor=zero_color, edgecolor='black', label='Zero')
]

bottom_handles = [Patch(facecolor=color, edgecolor='black', label=label) 
                  for color, label in zip(colors_list, bin_labels)]

# ----------------------------
# Top row legend (with title)
# ----------------------------
leg_top = fig.legend(
    handles=top_handles,
    loc='lower center',
    ncol=len(top_handles),
    frameon=False,
    fontsize=12,
    handlelength=1.2,
    handletextpad=0.8,
    bbox_to_anchor=(0.5, -0.01)
)

# Make the first entry (title) bold
leg_top.get_texts()[0].set_fontweight('bold')

# ----------------------------
# Bottom row legend (numeric bins)
# ----------------------------
fig.legend(
    handles=bottom_handles,
    loc='lower center',
    ncol=len(bottom_handles),
    frameon=False,
    fontsize=12,
    handlelength=1.2,
    bbox_to_anchor=(0.5, -0.03)
)
plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig8_roadnetworkCogerage_pointsOnRoads_custombins.svg", dpi=300, bbox_inches='tight')
plt.show()









#%%
cols = ["n_mapmatched", "n_cloaked", "n_filled"]

for col in cols:
    data = gdf[col]
    print(f"{col}:")
    print(f"  Min: {data.min()}")
    print(f"  Max: {data.max()}")
    print(f"  Median: {data.median()}")
    print(f"  Mean: {data.mean():.2f}")
    print(f"  Std: {data.std():.2f}")
    print()


#%%
gdf["n_mapmatched_rank"] = gdf["n_mapmatched"].rank(method="min")
gdf["n_cloaked_rank"] = gdf["n_cloaked"].rank(method="min")
gdf["n_filled_rank"] = gdf["n_filled"].rank(method="min")

print(gdf[["osm_id", "n_mapmatched_rank", "n_cloaked_rank", "n_filled_rank"]])
print(gdf[cols].corr(method="spearman"))


#%%
cols = ["n_mapmatched", "n_cloaked", "n_filled"]
total_segments = len(gdf)

for col in cols:
    n_zero = (gdf[col] == 0).sum()
    pct_zero = n_zero / total_segments * 100
    print(f"{col}: {n_zero} road segments with 0 points ({pct_zero:.2f}%)")

#%%
# Create binary 0/1 columns: 1 if zero, 0 otherwise
gdf_zero = gdf[["n_mapmatched", "n_cloaked", "n_filled"]].eq(0).astype(int)
from statsmodels.stats.contingency_tables import cochrans_q

# Cochran’s Q test
from statsmodels.stats.contingency_tables import cochrans_q

# Create binary 0/1 columns: 1 if zero, 0 otherwise
gdf_zero = gdf[["n_mapmatched", "n_cloaked", "n_filled"]].eq(0).astype(int)

# Run Cochran's Q test
result = cochrans_q(gdf_zero)

# Access statistic and p-value
print(f"Cochran's Q test: Q = {result.statistic:.2f}, p = {result.pvalue:.4f}")



from statsmodels.stats.contingency_tables import mcnemar
import itertools

columns = ["n_mapmatched", "n_cloaked", "n_filled"]

for col1, col2 in itertools.combinations(columns, 2):
    table = pd.crosstab(gdf_zero[col1], gdf_zero[col2])
    result = mcnemar(table)
    print(f"McNemar test: {col1} vs {col2} → p = {result.pvalue:.4f}")



#%% maps schools
######################################################################################
######################################################################################
################### 4.5 (metric 7) schools  ############
######################################################################################
# load data
import pickle

with open("E:\paper2\Data\SchoolsWalking/unique_osmids_fb.pkl", "rb") as f:
    unique_osmids_fb = pickle.load(f)
print(type(unique_osmids_fb))  # <class 'numpy.ndarray'>

with open(r"E:\paper2\Data\SchoolsWalking\FreemansBay_SchoolCatchment_1pt3kWalking_edges.pkl","rb") as f:
    catchment_edges = pickle.load(f)
# must narrow it down to smaller case study area
import pandas as pd
speeds = pd.read_parquet(r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\FINAL_speed_stats_basedOnTidMedianOnEdge.parquet") # noted in draft on  17th jam 
import geopandas as gpd
# roads isthmus gdf
osm_roads_akl = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype("int64")
osm_roads_akl.to_crs(2193, inplace=True) 
osm_roads_akl.head() # osm_id, maxspeed, and geometry. maybe name

osm_roads_fbCatchment = osm_roads_akl[osm_roads_akl['osm_id'].isin(unique_osmids_fb)]
osm_roads_fbCatchment # 2,087 edges

osm_roads_fbCatchment = osm_roads_fbCatchment[['osm_id', 'fclass', 'name', 'maxspeed', 'geometry']]
osm_roads_fbCatchment = osm_roads_fbCatchment.rename(columns={'maxspeed': 'maxspeed_osm'})


speeds = speeds.rename(columns={'osmid_final': 'osm_id'})

osm_roads_fbCatchment_speeds = osm_roads_fbCatchment.merge(speeds, on='osm_id', how='left')

# maxspeed 0 should be the same as maxspeed nan
# so replace all values with nan if maxspeed is 0
import numpy as np

cols = [
    'mm_median_over_maxspeed', 'mm_p85_over_maxspeed', 
    'c_median_over_maxspeed', 'c_p85_over_maxspeed',
    'f_median_over_maxspeed', 'f_p85_over_maxspeed',
    'incident_change_median_cloaked', 'incident_change_median_filled'
]

mask = osm_roads_fbCatchment_speeds['maxspeed'] == 0

osm_roads_fbCatchment_speeds.loc[mask, cols] = np.nan

osm_roads_fbCatchment_speeds[osm_roads_fbCatchment_speeds['maxspeed'] == 0][
    ['maxspeed', 
     'mm_median_over_maxspeed','mm_p85_over_maxspeed', 
     'c_median_over_maxspeed', 'c_p85_over_maxspeed',
     'f_median_over_maxspeed', 'f_p85_over_maxspeed',
     'incident_change_median_cloaked', 'incident_change_median_filled']]

osm_roads_fbCatchment_speeds['maxspeed'] = (
    osm_roads_fbCatchment_speeds['maxspeed'].replace(0, np.nan)
)


# find trajectory speed per road segment
tid_speed = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge.parquet')


# adding speed limits
# only keep speed limit and osmid
osm_roads_fbCatchment_speedlimits = osm_roads_fbCatchment_speeds[['osm_id', 'fclass', 'name', 'maxspeed', 'geometry']].copy()
print(len(osm_roads_fbCatchment_speedlimits) == osm_roads_fbCatchment_speedlimits.osm_id.nunique()) # no duplicate osmid, good
osm_roads_fbCatchment_speedlimits = osm_roads_fbCatchment_speedlimits.rename(columns={'osm_id': 'osmid_final'})

#rep for merge
tid_speed['osmid_final'] = tid_speed['osmid_final'].astype('int64')
osm_roads_fbCatchment_speedlimits['osmid_final'] = osm_roads_fbCatchment_speedlimits['osmid_final'].astype('int64')

tid_speed_sl = osm_roads_fbCatchment_speedlimits.merge(tid_speed, on='osmid_final', how='left')



#%MAP THE PROPORTION OF TRAFFIC THAT IS SPEEDING ON EACH ROAD SEGMENt

# (0) flag speeding incidents
print(tid_speed_sl.maxspeed.unique())
tid_speed_sl['mm_speeding'] = tid_speed_sl['mm_rep_speed_kmh'] >= (tid_speed_sl['maxspeed'] + 3)
tid_speed_sl['f_speeding'] = tid_speed_sl['f_rep_speed_kmh'] >= (tid_speed_sl['maxspeed'] + 3)

# (1) get proportion of vehicles speeding per road segment
speeding_prop = (
    tid_speed_sl.groupby('osmid_final')[['mm_speeding', 'f_speeding']]
      .mean()  # fraction of vehicles speeding - because True is 1 and False is 0
      .reset_index()
)

# Convert to percentage
speeding_prop['mm_speeding_pct'] = speeding_prop['mm_speeding'] * 100
speeding_prop['f_speeding_pct']  = speeding_prop['f_speeding']  * 100
# look at % of speeding incidents after filling in cloaked regions
print((speeding_prop['mm_speeding_pct'] == speeding_prop['f_speeding_pct']).all(), 'expected False')

# (2) add back to geom
speeding_prop_osm = tid_speed_sl[['osmid_final', 'fclass', 'name',  'maxspeed', 'geometry']].copy()
speeding_prop_osm = speeding_prop_osm.drop_duplicates()
print(len(speeding_prop_osm))

# osm_roads_akl is too generic, not walking catchment only
# but speeding_prop comes from tid_speed_fbCatchment so should be walking network only
speeding_prop_osm = speeding_prop_osm.merge(speeding_prop[['osmid_final', 'mm_speeding_pct', 'f_speeding_pct']], on='osmid_final', how='left')
print(type(speeding_prop_osm))
print(speeding_prop_osm.crs)
speeding_prop_osm.head()








#%% would be cleaner to export the speeding_prop_osm df
##################################################################
#%%
fb_school_poly = gpd.read_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\extraData\osm_school_amenity\Schools_FreemansBay_Poly.parquet")
schools = gpd.read_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\extraData\osm_school_amenity\Schools_Auckland.shp")

fb_school = schools[schools['name'] == "Freemans Bay School"]
fb_school = fb_school.to_crs(2193)
print(fb_school.crs)


#%% speeding incident map
#%%
# --------------------------------------------------
# Prepare roads and speeds for Map 1
# --------------------------------------------------
roads = osm_roads_fbCatchment_speeds.copy()
roads['maxspeed'] = roads['maxspeed'].apply(lambda x: int(x) if not np.isnan(x) else np.nan)
roads['maxspeed'] = roads['maxspeed'].astype('category')
roads['maxspeed'] = roads['maxspeed'].cat.set_categories(
    sorted(roads['maxspeed'].dropna().unique()),
    ordered=True
)
speeds = sorted(roads['maxspeed'].dropna().unique())
colors = plt.cm.YlOrRd(np.linspace(0, 1, len(speeds)))

legend_labels_speed = {
    30: "\n30 km/h\n➜90% survival chance",
    50: "\n50 km/h\n➜20% survival chance"
}

highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']

# --------------------------------------------------
# Prepare speeding incident data for Map 2 & 3
# --------------------------------------------------
roads_mm = roads[roads['mm_p85_over_maxspeed'].notna()]
roads_f  = roads[roads['f_p85_over_maxspeed'].notna()]

color_map = {False: 'grey', True: '#de2d26'}

# --------------------------------------------------
# Create figure with 3 subplots
# --------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(36, 12))
plot_titles = [
    "(A) Speed limits on roads\nwithin 1.3km walking catchment",
    "(B) Speeding incidents\nbased on map-matched trajectories",
    "(C) Speeding incidents\nbased on filled trajectories"
]

# Offset dictionary for street labels
offsets = {
    'Hobson Street': (0, -25),
    'Franklin Road': (20, -10),
    'Nelson Street': (0, 40)
}

labels = {
    'Hobson Street': 'motorway ramp',
    'Franklin Road': 'safe speed zone',
    'Nelson Street': 'motorway ramp'
}

for i, ax in enumerate(axes):
    
    # -------------------------
    # Map 1: Speed limits
    # -------------------------
    if i == 0:
        fb_school_poly.plot(ax=ax, color='grey', alpha=0.5, edgecolor='black')
        school = fb_school.iloc[0]
        pt = school.geometry.representative_point()
        ax.annotate(
            'Primary\nSchool',
            xy=(pt.x, pt.y),
            xytext=(-10, -20),
            textcoords='offset points',
            fontsize=28,
            fontweight='bold',
            path_effects=[pe.withStroke(linewidth=3, foreground='white')],
            alpha=0.6
        )
        
        highlight = roads[roads['name'].isin(highlight_streets)]
        other_roads = roads[~roads['name'].isin(highlight_streets)]

        other_roads.plot(ax=ax, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, alpha=0.5, legend=False)
        highlight.plot(ax=ax, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, alpha=1)

        # Street labels
        highlight_merged = highlight.dissolve(by='name')
        for name, row in highlight_merged.iterrows():
            geom = row.geometry
            line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
            midpoint = line.interpolate(0.5, normalized=True)
            start, end = line.coords[0], line.coords[-1]
            angle = math.degrees(math.atan2(end[1]-start[1], end[0]-start[0]))
            if angle > 90: angle -= 180
            if angle < -90: angle += 180
            ax.annotate(
                labels.get(name,name),
                xy=(midpoint.x, midpoint.y),
                xytext=offsets.get(name,(0,0)),
                textcoords='offset points',
                fontsize=24,
                rotation=angle,
                rotation_mode='anchor',
                ha='center',
                va='center',
                path_effects=[pe.withStroke(linewidth=2, foreground='white')]
            )

    # -------------------------
    # Map 2 & 3: speeding incidents
    # -------------------------
    else:
        df = roads_mm if i==1 else roads_f
        df['color'] = df['mm_p85_over_maxspeed'].map(color_map) if i==1 else df['f_p85_over_maxspeed'].map(color_map)
        highlight = df[df['name'].isin(highlight_streets)]
        other_roads = df[~df['name'].isin(highlight_streets)]

        other_roads.plot(ax=ax, color=other_roads['color'], linewidth=2, alpha=0.5)
        highlight.plot(ax=ax, color=highlight['color'], linewidth=2, alpha=1)

        # Street labels
        highlight_merged = highlight.dissolve(by='name')
        for name, row in highlight_merged.iterrows():
            geom = row.geometry
            line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
            midpoint = line.interpolate(0.5, normalized=True)
            start, end = line.coords[0], line.coords[-1]
            dx, dy = end[0]-start[0], end[1]-start[1]
            angle = math.degrees(math.atan2(dy, dx))
            if angle>90: angle-=180
            if angle<-90: angle+=180
            xytext = offsets.get(name,(0,0))
            ax.annotate(
                labels.get(name,name),
                xy=(midpoint.x, midpoint.y),
                xytext=xytext,
                textcoords='offset points',
                fontsize=24,
                rotation=angle,
                rotation_mode='anchor',
                ha='center',
                va='center',
                path_effects=[pe.withStroke(linewidth=2, foreground='white')]
            )

        # Plot school
        fb_school_poly.plot(ax=ax, color='grey', markersize=60, alpha=0.5)
        school = fb_school.iloc[0]
        pt = school.geometry.representative_point()
        ax.annotate(
            'Primary\nSchool',
            xy=(pt.x, pt.y),
            xytext=(-10,-20),
            textcoords='offset points',
            fontsize=28,
            fontweight='bold',
            path_effects=[pe.withStroke(linewidth=3, foreground='white')],
            alpha=0.5
        )

    ax.set_axis_off()
    ax.set_title(plot_titles[i], fontsize=28, fontweight='bold')

# -------------------------
# Legends: both figure-level for same vertical alignment
# -------------------------

# -------------------------
# Legend for Map 1 (speed limits) - vertical, left
# -------------------------
ax_legend1 = inset_axes(
    axes[0], width="5%", height="50%",
    loc='center left', bbox_to_anchor=(-0.15, 0, 1, 1),
    bbox_transform=axes[0].transAxes)
ax_legend1.axis('off')

# Legend title
ax_legend1.text(0, len(speed_limits),
                "Speed limit\nbefore July 2025",
                fontsize=24, fontweight='bold', va='bottom')

# Plot speeds in ascending order (smallest first)
for idx, speed in enumerate(speed_limits):
    color = color_dict_speed[speed]
    # Use your custom labels if present
    label = legend_labels_speed.get(speed, f"{int(speed)} km/h")
    
    ax_legend1.hlines(y=idx, xmin=0, xmax=1, color=color, lw=6)
    ax_legend1.text(1.2, idx, label, va='center', fontsize=24)

ax_legend1.set_ylim(-0.5, len(speed_limits)-0.5)
ax_legend1.set_xlim(0, 1.5)

# -------------------------
# Shared legend for Map 2 & 3 - vertical, right
# -------------------------
ax_legend23 = inset_axes(
    axes[2], 
    width="5%", 
    height="20%", 
    loc='center right', 
    bbox_to_anchor=(0.1, 0, 1, 1),  
    bbox_transform=axes[2].transAxes,
    borderpad=0
)
ax_legend23.axis('off')

# Add title manually
ax_legend23.text(0, 2, "85th percentile\nspeed", fontsize=24, fontweight='bold', va='bottom')

for i, (color, label) in enumerate([('#2ca25f','below speed limit'),('#de2d26','above speed limit')]):
    ax_legend23.hlines(y=i, xmin=0, xmax=1, color=color, lw=6)
    ax_legend23.text(1.2, i, label, va='center', fontsize=24)

ax_legend23.set_ylim(-0.5, 3)  # space for title
ax_legend23.set_xlim(0, 1.5)
plt.tight_layout(rect=[0, 0.12, 1, 1])  # leave room for both legends

plt.show()



#%% % of vehicles speeding map
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import jenkspy
import math
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

# -------------------------
# Highlight streets and school
# -------------------------
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']
offsets = {
    'Hobson Street': (0, -25),
    'Franklin Road': (20, -10),
    'Nelson Street': (0, 40)
}
labels = {
    'Hobson Street': 'motorway ramp',
    'Franklin Road': 'safe speed zone',
    'Nelson Street': 'motorway ramp'
}

# -------------------------
# Prepare roads for plotting
# -------------------------
roads_plot = speeding_prop_osm.copy()
roads_plot = roads_plot[roads_plot['maxspeed'].notna()]

# -------------------------
# Map 1: Speed limits
# -------------------------
speed_limits = sorted(roads_plot['maxspeed'].dropna().unique())
colors_map_speed = plt.cm.YlOrRd(np.linspace(0, 1, len(speed_limits)))
#colors_map_speed = plt.cm.inferno(np.linspace(0, 1, len(speed_limits))) #problem with both colour ramps: lowest class to pale
#colors_map_speed = plt.cm.magma(np.linspace(0, 1, len(speed_limits)))
color_dict_speed = dict(zip(speed_limits, colors_map_speed))
roads_plot['color_speed'] = roads_plot['maxspeed'].map(color_dict_speed)


# -------------------------
# Maps 2 & 3: % speeding with Jenks breaks
# -------------------------
all_vals = pd.concat([
    roads_plot['mm_speeding_pct'].dropna(),
    roads_plot['f_speeding_pct'].dropna()
]).to_numpy()

n_classes = 7
jenks_breaks = jenkspy.jenks_breaks(all_vals, n_classes)  # <-- correct call

# Create intervals for bins
intervals = pd.IntervalIndex.from_breaks(jenks_breaks, closed='right')

# Colors for bins
colors_map_pct = plt.cm.viridis_r(np.linspace(0, 1, len(intervals)))
bin_colors = dict(zip(intervals, colors_map_pct))

# Create string keys for safe `.map()`
bin_colors_str = {str(k): v for k, v in bin_colors.items()}
nan_color = '#d3d3d3'  # fallback for missing values

# -------------------------
# Figure setup
# -------------------------
fig, axes = plt.subplots(1, 3, figsize=(36, 12))
plot_titles = [
    "(A) Speed limits on roads\nwithin 1.3km walking catchment",
    "(B) Speeding incidents\nbased on map-matched trajectories",
    "(C) Speeding incidents\nbased on filled trajectories"
]

for i, ax in enumerate(axes):

    # Highlight subset
    highlight = roads_plot[roads_plot['name'].isin(highlight_streets)].copy()
    other_roads = roads_plot[~roads_plot['name'].isin(highlight_streets)].copy()

    # -------------------------
    # Map 1
    # -------------------------
    if i == 0:
        fb_school_poly.plot(ax=ax, color='grey', alpha=0.5, edgecolor='black')
        school = fb_school.iloc[0]
        pt = school.geometry.representative_point()
        ax.annotate(
            'Primary\nSchool',
            xy=(pt.x, pt.y),
            xytext=(-10, -20),
            textcoords='offset points',
            fontsize=28,
            fontweight='bold',
            path_effects=[pe.withStroke(linewidth=3, foreground='white')],
            alpha=0.6
        )

        other_roads.plot(ax=ax, color=other_roads['color_speed'], linewidth=2, alpha=0.5)
        highlight.plot(ax=ax, color=highlight['color_speed'], linewidth=2, alpha=1)

    # -------------------------
    # Maps 2 & 3: % Speeding
    # -------------------------
    else:
        col = 'mm_speeding_pct' if i == 1 else 'f_speeding_pct'

        # Cut into Jenks bins
        other_roads['interval'] = pd.cut(other_roads[col], bins=intervals, include_lowest=True)
        highlight['interval'] = pd.cut(highlight[col], bins=intervals, include_lowest=True)

        # Convert to string for mapping
        other_roads['interval_str'] = other_roads['interval'].astype(str)
        highlight['interval_str'] = highlight['interval'].astype(str)

        # Assign colors safely
        other_roads['color_bin'] = other_roads['interval_str'].map(bin_colors_str).fillna(nan_color)
        highlight['color_bin'] = highlight['interval_str'].map(bin_colors_str).fillna(nan_color)

        # Plot
        other_roads.plot(ax=ax, color=other_roads['color_bin'], linewidth=2, alpha=0.9)
        highlight.plot(ax=ax, color=highlight['color_bin'], linewidth=2, alpha=1)

    # -------------------------
    # Highlight street labels
    # -------------------------
    highlight_roads = roads_plot[roads_plot['name'].isin(highlight_streets)]
    if not highlight_roads.empty:
        highlight_merged = highlight_roads.dissolve(by='name')
        for name, row in highlight_merged.iterrows():
            geom = row.geometry
            line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
            midpoint = line.interpolate(0.5, normalized=True)
            start, end = line.coords[0], line.coords[-1]
            angle = math.degrees(math.atan2(end[1]-start[1], end[0]-start[0]))
            if angle > 90: angle -= 180
            if angle < -90: angle += 180
            xytext = offsets.get(name, (0,0))
            ax.annotate(labels.get(name,name),
                        xy=(midpoint.x, midpoint.y),
                        xytext=xytext,
                        textcoords='offset points',
                        fontsize=24,
                        rotation=angle,
                        rotation_mode='anchor',
                        ha='center', va='center',
                        path_effects=[pe.withStroke(linewidth=2, foreground='white')])

    # -------------------------
    # Plot school
    # -------------------------
    fb_school_poly.plot(ax=ax, color='grey', alpha=0.5, markersize=60)
    school = fb_school.iloc[0]
    pt = school.geometry.representative_point()
    ax.annotate('Primary\nSchool',
                xy=(pt.x, pt.y),
                xytext=(-10,-20),
                textcoords='offset points',
                fontsize=28, fontweight='bold',
                path_effects=[pe.withStroke(linewidth=3, foreground='white')],
                alpha=0.5)

    ax.set_axis_off()
    ax.set_title(plot_titles[i], fontsize=28, fontweight='bold')

# -------------------------
# Legend for Map 1
# -------------------------
legend_labels_speed = {
    30: "\n30 km/h\n➜90% survival chance",
    50: "\n50 km/h\n➜20% survival chance"
}

ax_legend1 = inset_axes(
    axes[0], width="5%", height="50%",
    loc='center left', bbox_to_anchor=(-0.15, 0, 1, 1),
    bbox_transform=axes[0].transAxes)
ax_legend1.axis('off')

# Legend title
ax_legend1.text(0, len(speed_limits),
                "Speed limit\nbefore July 2025",
                fontsize=24, fontweight='bold', va='bottom')

# Plot speeds in ascending order (smallest first)
for idx, speed in enumerate(speed_limits):
    color = color_dict_speed[speed]
    # Use your custom labels if present
    label = legend_labels_speed.get(speed, f"{int(speed)} km/h")
    
    ax_legend1.hlines(y=idx, xmin=0, xmax=1, color=color, lw=6)
    ax_legend1.text(1.2, idx, label, va='center', fontsize=24)

ax_legend1.set_ylim(-0.5, len(speed_limits)-0.5)
ax_legend1.set_xlim(0, 1.5)

# -------------------------
# Shared legend for Maps 2 & 3 (% speeding)
# -------------------------
ax_legend23 = inset_axes(axes[2], width="5%", height="50%", loc='center right', bbox_to_anchor=(0.1, 0, 1, 1), bbox_transform=axes[2].transAxes)
ax_legend23.axis('off')

# Title slightly above top bin
ax_legend23.text(0, len(intervals) + 0.3, "% of\nvehicles speeding", fontsize=24, fontweight='bold', va='bottom')

for idx, iv in enumerate(intervals):
    left = int(round(iv.left))
    right = int(round(iv.right))

    if idx == 0:
        label = f"{left}–{right}%"
    else:
        label = f">{left}–{right}%"

    color = bin_colors[iv]
    ax_legend23.hlines(y=idx, xmin=0, xmax=1, color=color, lw=6)
    ax_legend23.text(1.2, idx, label, va='center', fontsize=24)

ax_legend23.set_ylim(-0.5, len(intervals)-0.5)
ax_legend23.set_xlim(0, 1.5)


plt.tight_layout()
#fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_ProportionOfSpeedingIncidents_legendLargeToSmall.png", dpi=300, bbox_inches='tight') 
plt.show()




#%%  combine those 5 maps into one
# need some more settlings from above
color_map = {False: 'grey', True: '#de2d26'}

legend_labels_speed = {
    30: "30 km/h ➜ 90% survival chance",
    50: "50 km/h ➜ 20% survival chance"
}




# %% Fig 12
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import matplotlib.patheffects as pe
import matplotlib.patches as mpatches
import math

# --------------------------------------------------
# Figure layout
# --------------------------------------------------
fig = plt.figure(figsize=(22, 30))

import matplotlib.gridspec as gridspec

# 3 rows:
# row 1: Map A full width
# row 2: Maps B & C first figure
# row 3: Maps B & C second figure
gs = gridspec.GridSpec(
    3, 2,
    height_ratios=[1, 1, 1],
    figure=fig,
    hspace=0.4,  # increased vertical space
    wspace=0.02
)

# -------------------------
# Row 1: Map A (speed limits)
# -------------------------
ax_a = fig.add_subplot(gs[0, 0])

fb_school_poly.plot(ax=ax_a, color='grey', alpha=0.5, edgecolor='black')
school = fb_school.iloc[0]
pt = school.geometry.representative_point()
ax_a.annotate(
    'Primary\nSchool',
    xy=(pt.x, pt.y),
    xytext=(-8, -14),
    textcoords='offset points',
    fontsize=16,
    fontweight='bold',
    path_effects=[pe.withStroke(linewidth=2, foreground='white')],
    alpha=0.8
)

highlight = roads[roads['name'].isin(highlight_streets)]
other_roads = roads[~roads['name'].isin(highlight_streets)]

other_roads.plot(ax=ax_a, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, alpha=0.5, legend=False)
highlight.plot(ax=ax_a, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, alpha=1)

# Street labels
highlight_merged = highlight.dissolve(by='name')
for name, row in highlight_merged.iterrows():
    geom = row.geometry
    line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
    midpoint = line.interpolate(0.5, normalized=True)
    start, end = line.coords[0], line.coords[-1]
    angle = math.degrees(math.atan2(end[1]-start[1], end[0]-start[0]))
    if angle > 90: angle -= 180
    if angle < -90: angle += 180
    ax_a.annotate(
        labels.get(name,name),
        xy=(midpoint.x, midpoint.y),
        xytext=offsets.get(name,(0,0)),
        textcoords='offset points',
        fontsize=16,
        fontweight='normal',
        rotation=angle,
        rotation_mode='anchor',
        ha='center',
        va='center',
        path_effects=[pe.withStroke(linewidth=2, foreground='white')]
    )

ax_a.set_axis_off()
fig.suptitle(
    "(A) Speed limits on roads within 1.3km walking catchment",
    fontsize=28, fontweight='bold', y=0.91  # y controls vertical position
)

# Row 1 legend (next to map A)

import matplotlib.patches as mpatches
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

# Use the empty column in GridSpec
ax_legend1 = fig.add_subplot(gs[0, 1])
ax_legend1.axis('off')

# Legend title
ax_legend1.text(0.0, 0.98, "Speed limit before July 2025",
                fontsize=24, fontweight='bold', va='top', ha='left', transform=ax_legend1.transAxes)

# Box size in axes coordinates
box_width = 0.08
box_height = 0.05
y_start = 0.85  # start below the title
y_step = 0.12   # increase step to avoid overlapping

for i, sl in enumerate(reversed(speed_limits)):
    color = cmap(len(speed_limits)-1 - i)  # use the correct color index
    label = legend_labels_speed.get(sl, f"{sl} km/h")
    y = y_start - i * y_step
    
    # Colored box
    ax_legend1.add_patch(
        mpatches.Rectangle((0, y - box_height/2), box_width, box_height,
                           facecolor=color, edgecolor='none',
                           transform=ax_legend1.transAxes)
    )
    # Label text
    ax_legend1.text(
        box_width + 0.02, y, label,
        fontsize=22, va='center', ha='left', transform=ax_legend1.transAxes
    )



# -------------------------
# Row 2: Maps B & C (first figure)
# -------------------------
ax_b1 = fig.add_subplot(gs[1, 0])
ax_c1 = fig.add_subplot(gs[1, 1])

for ax, df, title in zip(
    [ax_b1, ax_c1],
    [roads_mm, roads_f],
    ["(B) Speeding incidents\nbased on map-matched trajectories",
     "(C) Speeding incidents\nbased on filled trajectories"]
):
    df['color'] = df['mm_p85_over_maxspeed'].map(color_map) if 'mm' in title else df['f_p85_over_maxspeed'].map(color_map)
    highlight = df[df['name'].isin(highlight_streets)]
    other_roads = df[~df['name'].isin(highlight_streets)]

    other_roads.plot(ax=ax, color=other_roads['color'], linewidth=2, alpha=0.5)
    highlight.plot(ax=ax, color=highlight['color'], linewidth=2, alpha=1)

    # Street labels
    highlight_merged = highlight.dissolve(by='name')
    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)
        start, end = line.coords[0], line.coords[-1]
        dx, dy = end[0]-start[0], end[1]-start[1]
        angle = math.degrees(math.atan2(dy, dx))
        if angle>90: angle-=180
        if angle<-90: angle+=180
        xytext = offsets.get(name,(0,0))
        ax.annotate(labels.get(name,name),
                    xy=(midpoint.x, midpoint.y),
                    xytext=xytext,
                    textcoords='offset points',
                    fontsize=16,
                    fontweight='normal',
                    rotation=angle,
                    rotation_mode='anchor',
                    ha='center', va='center',
                    path_effects=[pe.withStroke(linewidth=2, foreground='white')])

    # Plot school
    fb_school_poly.plot(ax=ax, color='grey', alpha=0.5, markersize=60)
    school = fb_school.iloc[0]
    pt = school.geometry.representative_point()
    ax.annotate('Primary\nSchool', xy=(pt.x, pt.y), xytext=(-10,-20),
                textcoords='offset points', fontsize=16, fontweight='bold',
                path_effects=[pe.withStroke(linewidth=3, foreground='white')],
                alpha=0.8)

    ax.set_axis_off()
    ax.set_title(title, fontsize=28, fontweight='bold')

# Row 2 horizontal legend
pos_b1 = ax_b1.get_position()
pos_c1 = ax_c1.get_position()
legend_ax2 = fig.add_axes([pos_b1.x0, pos_b1.y0 - 0.03, pos_c1.x1 - pos_b1.x0, 0.03])
legend_ax2.axis('off')
handles2 = [mpatches.Patch(color=color_map[False], label='below speed limit'),
            mpatches.Patch(color=color_map[True], label='above speed limit')]
legend_ax2.legend(handles=handles2, loc='center', ncol=2, frameon=False)

legend_ax2.text(
    0.5, 1.2,           # x center, y slightly above the legend
    "85th percentile speed",  # your title
    fontsize=22,
    fontweight='bold',
    ha='center', va='bottom',
    transform=legend_ax2.transAxes
)

# -------------------------
# Row 3: Maps B & C (second figure)
# -------------------------
ax_b2 = fig.add_subplot(gs[2, 0])
ax_c2 = fig.add_subplot(gs[2, 1])

for ax, col, title in zip(
    [ax_b2, ax_c2],
    ['mm_speeding_pct','f_speeding_pct'],
    ["(D) % vehicles speeding\nmap-matched trajectories",
     "(E) % vehicles speeding\nfilled trajectories"]
):
    highlight = roads_plot[roads_plot['name'].isin(highlight_streets)].copy()
    other_roads = roads_plot[~roads_plot['name'].isin(highlight_streets)].copy()

    # Cut into Jenks bins
    other_roads['interval'] = pd.cut(other_roads[col], bins=intervals, include_lowest=True)
    highlight['interval'] = pd.cut(highlight[col], bins=intervals, include_lowest=True)

    # Assign colors
    other_roads['color_bin'] = other_roads['interval'].astype(str).map(bin_colors_str).fillna(nan_color)
    highlight['color_bin'] = highlight['interval'].astype(str).map(bin_colors_str).fillna(nan_color)

    other_roads.plot(ax=ax, color=other_roads['color_bin'], linewidth=2, alpha=0.9)
    highlight.plot(ax=ax, color=highlight['color_bin'], linewidth=2, alpha=1)

    # Street labels
    highlight_roads = roads_plot[roads_plot['name'].isin(highlight_streets)]
    highlight_merged = highlight_roads.dissolve(by='name')
    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)
        start, end = line.coords[0], line.coords[-1]
        angle = math.degrees(math.atan2(end[1]-start[1], end[0]-start[0]))
        if angle>90: angle-=180
        if angle<-90: angle+=180
        xytext = offsets.get(name, (0,0))
        ax.annotate(labels.get(name,name),
                    xy=(midpoint.x, midpoint.y),
                    xytext=xytext,
                    textcoords='offset points',
                    fontsize=16, 
                    fontweight='normal',
                    rotation=angle,
                    rotation_mode='anchor', ha='center', va='center',
                    path_effects=[pe.withStroke(linewidth=2, foreground='white')])

    # Plot school
    fb_school_poly.plot(ax=ax, color='grey', alpha=0.5, markersize=60)
    pt = fb_school.iloc[0].geometry.representative_point()
    ax.annotate('Primary\nSchool', xy=(pt.x, pt.y), xytext=(-10,-20),
                textcoords='offset points', fontsize=16, fontweight='bold',
                path_effects=[pe.withStroke(linewidth=3, foreground='white')],
                alpha=0.8)

    ax.set_axis_off()
    ax.set_title(title, fontsize=28, fontweight='bold')

# Row 3 legend (rounded values)
pos_b2 = ax_b2.get_position()
pos_c2 = ax_c2.get_position()
legend_ax3 = fig.add_axes([pos_b2.x0, pos_b2.y0 - 0.03, pos_c2.x1 - pos_b2.x0, 0.03])
legend_ax3.axis('off')

# Round bin labels to 0 decimals
#rounded_labels = {k: f"{round(float(k.split(',')[0][1:]))}-{round(float(k.split(',')[1][:-1]))}" 
#                  for k in bin_colors_str.keys()}
#handles3 = [mpatches.Patch(color=col, label=rounded_labels[str(interval)])
#            for interval, col in bin_colors_str.items()]
#legend_ax3.legend(handles=handles3, loc='center', ncol=len(handles3), frameon=False)

# Round bin labels to 0 decimals and add % signs
import re

rounded_labels = {}
for interval_str in bin_colors_str.keys():
    # interval_str looks like "(0, 5]" or "[5, 13]"
    nums = re.findall(r"[\d.]+", interval_str)  # extract numbers
    left, right = map(int, map(float, nums))    # convert to ints
    # First interval normal, rest with ">"
    if left == 0:
        label = f"{left}-{right}%"
    else:
        label = f">{left}-{right}%"
    rounded_labels[interval_str] = label

handles3 = [
    mpatches.Patch(color=col, label=rounded_labels[interval_str])
    for interval_str, col in bin_colors_str.items()
]
legend_ax3.legend(handles=handles3, loc='center', ncol=len(handles3), frameon=False)

legend_ax3.text(
    0.5, 1.2,           
    "% of vehicles speeding",  
    fontsize=22,
    fontweight='bold',
    ha='center', va='bottom',
    transform=legend_ax3.transAxes
)

plt.savefig(
        r"E:\paper2\Figures/Figures_final/fig12_SpeedingFreeMansBay.svg",
        dpi=300,
        bbox_inches='tight'
    )
plt.show()



#%% updated FIg 12 (and fig based on median speed for appendix)
#%%  combine those 5 maps into one
# =========================================================
# Imports
# =========================================================
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.gridspec as gridspec
import numpy as np
import pandas as pd
import jenkspy
import math
import re


# =========================================================
# Basic Settings
# =========================================================
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']
speed_limits = sorted(roads_plot['maxspeed'].dropna().unique())

cmap = plt.get_cmap("YlOrRd")
speed_limits_sorted = sorted(speed_limits)
colors_speed = cmap(np.linspace(0.2, 0.9, len(speed_limits_sorted)))
color_lookup = dict(zip(speed_limits_sorted, colors_speed))

legend_labels_speed = {
    30: "30 km/h ➜ 90% survival chance",
    50: "50 km/h ➜ 20% survival chance"
}

color_map = {False: 'grey', True: '#de2d26'}
nan_color = '#d3d3d3'


# =========================================================
# Jenks Classification for % Speeding
# =========================================================
all_vals = pd.concat([
    roads_plot['mm_speeding_pct'].dropna(),
    roads_plot['f_speeding_pct'].dropna()
]).to_numpy()

n_classes = 7
jenks_breaks = jenkspy.jenks_breaks(all_vals, n_classes)
intervals = pd.IntervalIndex.from_breaks(jenks_breaks, closed='right')

colors_map_pct = plt.cm.viridis_r(np.linspace(0, 1, len(intervals)))
bin_colors = dict(zip(intervals, colors_map_pct))
bin_colors_str = {str(k): v for k, v in bin_colors.items()}


# =========================================================
# Road Data Preparation
# =========================================================
roads = osm_roads_fbCatchment_speeds.copy()
roads['maxspeed'] = roads['maxspeed'].apply(lambda x: int(x) if not np.isnan(x) else np.nan)
roads['maxspeed'] = roads['maxspeed'].astype('category')
roads['maxspeed'] = roads['maxspeed'].cat.set_categories(
    sorted(roads['maxspeed'].dropna().unique()),
    ordered=True
)

roads_mm = roads[roads['mm_p85_over_maxspeed'].notna()]
roads_f  = roads[roads['f_p85_over_maxspeed'].notna()]

roads_plot = speeding_prop_osm.copy()
roads_plot = roads_plot[roads_plot['maxspeed'].notna()]


# =========================================================
# Figure Layout
# =========================================================
fig = plt.figure(figsize=(22, 30))

gs = gridspec.GridSpec(
    3, 2,
    height_ratios=[1, 1, 1],
    figure=fig,
    hspace=0.28,
    wspace=0.02
)


# =========================================================
# Helper: Street Annotation Function
# =========================================================
def annotate_streets(ax, gdf):
    highlight = gdf[gdf['name'].isin(highlight_streets)]
    highlight_merged = highlight.dissolve(by='name')

    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)

        start, end = line.coords[0], line.coords[-1]
        angle = math.degrees(math.atan2(end[1] - start[1],
                                        end[0] - start[0]))

        if angle > 90: angle -= 180
        if angle < -90: angle += 180

        ax.annotate(
            labels.get(name, name),
            xy=(midpoint.x, midpoint.y),
            xytext=offsets.get(name, (0, 0)),
            textcoords='offset points',
            fontsize=16,
            fontweight='normal',
            rotation=angle,
            rotation_mode='anchor',
            ha='center',
            va='center',
            path_effects=[pe.withStroke(linewidth=2, foreground='white')]
        )


def annotate_school(ax):
    fb_school_poly.plot(ax=ax, color='grey', alpha=0.5)
    pt = fb_school.iloc[0].geometry.representative_point()

    ax.annotate(
        'Primary\nSchool',
        xy=(pt.x, pt.y),
        xytext=(-10, -20),
        textcoords='offset points',
        fontsize=16,
        fontweight='bold',
        path_effects=[pe.withStroke(linewidth=3, foreground='white')],
        alpha=0.8
    )


# =========================================================
# ROW 1 — Speed Limits Map
# =========================================================
ax_a = fig.add_subplot(gs[0, 0])

highlight = roads[roads['name'].isin(highlight_streets)]
other_roads = roads[~roads['name'].isin(highlight_streets)]

other_roads.plot(ax=ax_a, column='maxspeed',
                 categorical=True, cmap='YlOrRd',
                 linewidth=2, alpha=0.5, legend=False)

highlight.plot(ax=ax_a, column='maxspeed',
               categorical=True, cmap='YlOrRd',
               linewidth=2, alpha=1)

annotate_streets(ax_a, roads)
annotate_school(ax_a)

ax_a.set_axis_off()
fig.suptitle(
    "A Speed limits on roads within 1.3km walking catchment",
    fontsize=28, fontweight='bold', y=0.92
)


# ------------------ Row 1 Legend ------------------
ax_legend1 = fig.add_subplot(gs[0, 1])
ax_legend1.axis('off')

ax_legend1.text(0.0, 0.98,
                "Speed limit before July 2025",
                fontsize=22,
                fontweight='bold',
                va='top',
                transform=ax_legend1.transAxes)

box_width = 0.08
box_height = 0.05
y_start = 0.85
y_step = 0.12

for i, sl in enumerate(reversed(speed_limits_sorted)):
    color = color_lookup[sl]
    label = legend_labels_speed.get(sl, f"{sl} km/h")
    y = y_start - i * y_step

    ax_legend1.add_patch(
        mpatches.Rectangle(
            (0, y - box_height/2),
            box_width,
            box_height,
            facecolor=color,
            edgecolor='none',
            transform=ax_legend1.transAxes
        )
    )

    ax_legend1.text(
        box_width + 0.02,
        y,
        label,
        fontsize=20,
        va='center',
        transform=ax_legend1.transAxes
    )


# =========================================================
# ROW 2 — 85th Percentile Speed
# =========================================================
ax_b1 = fig.add_subplot(gs[1, 0])
ax_c1 = fig.add_subplot(gs[1, 1])

for ax, df, title in zip(
    [ax_b1, ax_c1],
    [roads_mm, roads_f],
    ["B Speeding incidents\nbased on map-matched trajectories",
     "C Speeding incidents\nbased on filled trajectories"]
):
    df['color'] = df['mm_p85_over_maxspeed'].map(color_map) \
        if 'mm' in title else df['f_p85_over_maxspeed'].map(color_map)

    highlight = df[df['name'].isin(highlight_streets)]
    other_roads = df[~df['name'].isin(highlight_streets)]

    other_roads.plot(ax=ax, color=other_roads['color'], linewidth=2, alpha=0.5)
    highlight.plot(ax=ax, color=highlight['color'], linewidth=2, alpha=1)

    annotate_streets(ax, df)
    annotate_school(ax)

    ax.set_axis_off()
    ax.set_title(title, fontsize=28, fontweight='bold')


# Row 2 Legend
pos_b1 = ax_b1.get_position()
pos_c1 = ax_c1.get_position()

legend_ax2 = fig.add_axes(
    [pos_b1.x0, pos_b1.y0 - 0.03,
     pos_c1.x1 - pos_b1.x0, 0.03]
)
legend_ax2.axis('off')

handles2 = [
    mpatches.Patch(color=color_map[False], label='below speed limit'),
    mpatches.Patch(color=color_map[True], label='above speed limit')
]

legend_ax2.legend(handles=handles2,
                  loc='center',
                  ncol=2,
                  frameon=False,
                  fontsize=20)

legend_ax2.text(0.5, 1.2,
                "85th percentile speed",
                fontsize=22,
                fontweight='bold',
                ha='center',
                transform=legend_ax2.transAxes)


# =========================================================
# ROW 3 — % Vehicles Speeding
# =========================================================
ax_b2 = fig.add_subplot(gs[2, 0])
ax_c2 = fig.add_subplot(gs[2, 1])

for ax, col, title in zip(
    [ax_b2, ax_c2],
    ['mm_speeding_pct', 'f_speeding_pct'],
    ["D % vehicles speeding\nmap-matched trajectories",
     "E % vehicles speeding\nfilled trajectories"]
):
    highlight = roads_plot[roads_plot['name'].isin(highlight_streets)].copy()
    other_roads = roads_plot[~roads_plot['name'].isin(highlight_streets)].copy()

    other_roads['interval'] = pd.cut(other_roads[col], bins=intervals, include_lowest=True)
    highlight['interval'] = pd.cut(highlight[col], bins=intervals, include_lowest=True)

    other_roads['color_bin'] = other_roads['interval'].astype(str).map(bin_colors_str).fillna(nan_color)
    highlight['color_bin'] = highlight['interval'].astype(str).map(bin_colors_str).fillna(nan_color)

    other_roads.plot(ax=ax, color=other_roads['color_bin'], linewidth=2, alpha=0.9)
    highlight.plot(ax=ax, color=highlight['color_bin'], linewidth=2, alpha=1)

    annotate_streets(ax, roads_plot)
    annotate_school(ax)

    ax.set_axis_off()
    ax.set_title(title, fontsize=28, fontweight='bold')


# Row 3 Legend
pos_b2 = ax_b2.get_position()
pos_c2 = ax_c2.get_position()

legend_ax3 = fig.add_axes(
    [pos_b2.x0, pos_b2.y0 - 0.03,
     pos_c2.x1 - pos_b2.x0, 0.03]
)
legend_ax3.axis('off')

rounded_labels = {}
for interval_str in bin_colors_str.keys():
    nums = re.findall(r"[\d.]+", interval_str)
    left, right = map(int, map(float, nums))
    label = f"{left}-{right}%" if left == 0 else f">{left}-{right}%"
    rounded_labels[interval_str] = label

handles3 = [
    mpatches.Patch(color=col, label=rounded_labels[k])
    for k, col in bin_colors_str.items()
]

legend_ax3.legend(handles=handles3,
                  loc='center',
                  ncol=len(handles3),
                  frameon=False,
                  fontsize=20)

legend_ax3.text(0.5, 1.2,
                "% of vehicles speeding",
                fontsize=22,
                fontweight='bold',
                ha='center',
                transform=legend_ax3.transAxes)

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_ProportionOfSpeedingIncidents_legendLargeToSmall_2.svg", dpi=300, bbox_inches='tight') 
plt.show()


#%% manual breaks based on Jenks
# =========================================================
# Jenks Classification for % Speeding
# =========================================================
#all_vals = pd.concat([
#    roads_plot['mm_speeding_pct'].dropna(),
#    roads_plot['f_speeding_pct'].dropna()
#]).to_numpy()

#n_classes = 7
#jenks_breaks = jenkspy.jenks_breaks(all_vals, n_classes)
#intervals = pd.IntervalIndex.from_breaks(jenks_breaks, closed='right')

#colors_map_pct = plt.cm.viridis_r(np.linspace(0, 1, len(intervals)))
#bin_colors = dict(zip(intervals, colors_map_pct))
#bin_colors_str = {str(k): v for k, v in bin_colors.items()}


import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.gridspec as gridspec
import numpy as np
import pandas as pd
import math
import re

# -----------------------------
# Settings
# -----------------------------
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']
speed_limits_sorted = sorted(roads_plot['maxspeed'].dropna().unique())
colors_speed = plt.get_cmap("YlOrRd")(np.linspace(0.2, 0.9, len(speed_limits_sorted)))
color_lookup = dict(zip(speed_limits_sorted, colors_speed))

color_map = {False: 'grey', True: '#de2d26'}
legend_labels_speed = {
    30: "30 km/h ➜ 90% survival chance",
    50: "50 km/h ➜ 20% survival chance"
}

# -----------------------------
# Manual bins for % speeding (D & E)
# -----------------------------
manual_bins = [0, 5, 15, 20, 30, 45, 60, roads_plot[['mm_speeding_pct','f_speeding_pct']].max().max()]
intervals = pd.IntervalIndex.from_breaks(manual_bins, closed='right')

cmap_viridis = plt.cm.viridis_r  # reversed so yellow = min
colors_map_pct = [cmap_viridis(i / (len(intervals)-1)) for i in range(len(intervals))]
bin_colors = dict(zip(intervals, colors_map_pct))
bin_colors_str = {str(k): v for k, v in bin_colors.items()}
nan_color = '#d3d3d3'

legend_labels_pct = ["0–5%", ">5–15%", ">15–20%", ">20–30%", ">30–45%", ">45–60%", f">{manual_bins[-2]}–{manual_bins[-1]}%"]

# -----------------------------
# Prepare roads
# -----------------------------
roads = osm_roads_fbCatchment_speeds.copy()
roads['maxspeed'] = roads['maxspeed'].apply(lambda x: int(x) if not np.isnan(x) else np.nan)
roads['maxspeed'] = roads['maxspeed'].astype('category')
roads['maxspeed'] = roads['maxspeed'].cat.set_categories(sorted(roads['maxspeed'].dropna().unique()), ordered=True)

roads_mm = roads[roads['mm_p85_over_maxspeed'].notna()]
roads_f  = roads[roads['f_p85_over_maxspeed'].notna()]

roads_plot = speeding_prop_osm.copy()
roads_plot = roads_plot[roads_plot['maxspeed'].notna()]

# -----------------------------
# Helper functions
# -----------------------------
def annotate_streets(ax, gdf):
    highlight = gdf[gdf['name'].isin(highlight_streets)]
    highlight_merged = highlight.dissolve(by='name')
    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)
        start, end = line.coords[0], line.coords[-1]
        angle = math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))
        if angle > 90: angle -= 180
        if angle < -90: angle += 180
        ax.annotate(
            labels.get(name, name),
            xy=(midpoint.x, midpoint.y),
            xytext=offsets.get(name, (0,0)),
            textcoords='offset points',
            fontsize=16,
            fontweight='normal',
            rotation=angle,
            rotation_mode='anchor',
            ha='center',
            va='center',
            path_effects=[pe.withStroke(linewidth=2, foreground='white')]
        )

def annotate_school(ax):
    fb_school_poly.plot(ax=ax, color='grey', alpha=0.5)
    pt = fb_school.iloc[0].geometry.representative_point()
    ax.annotate(
        'Primary\nSchool',
        xy=(pt.x, pt.y),
        xytext=(-10, -20),
        textcoords='offset points',
        fontsize=16,
        fontweight='bold',
        path_effects=[pe.withStroke(linewidth=3, foreground='white')],
        alpha=0.8
    )

# -----------------------------
# Figure layout
# -----------------------------
fig = plt.figure(figsize=(22, 30))
gs = gridspec.GridSpec(3, 2, height_ratios=[1,1,1], figure=fig, hspace=0.28, wspace=0.02)

# -----------------------------
# Row 1: Speed limits (Map A)
# -----------------------------
ax_a = fig.add_subplot(gs[0, 0])
highlight = roads[roads['name'].isin(highlight_streets)]
other_roads = roads[~roads['name'].isin(highlight_streets)]
other_roads.plot(ax=ax_a, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, alpha=0.5, legend=False)
highlight.plot(ax=ax_a, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, alpha=1)
annotate_streets(ax_a, roads)
annotate_school(ax_a)
ax_a.set_axis_off()
fig.suptitle("A Speed limits on roads within 1.3km walking catchment", fontsize=28, fontweight='bold', y=0.92)

# Row 1 Legend
ax_legend1 = fig.add_subplot(gs[0,1])
ax_legend1.axis('off')
ax_legend1.text(0.0, 0.98, "Speed limit before July 2025", fontsize=22, fontweight='bold', va='top', transform=ax_legend1.transAxes)
box_width, box_height, y_start, y_step = 0.08, 0.05, 0.85, 0.12
for i, sl in enumerate(reversed(speed_limits_sorted)):
    color = color_lookup[sl]
    label = legend_labels_speed.get(sl, f"{sl} km/h")
    y = y_start - i*y_step
    ax_legend1.add_patch(mpatches.Rectangle((0,y-box_height/2), box_width, box_height, facecolor=color, edgecolor='none', transform=ax_legend1.transAxes))
    ax_legend1.text(box_width+0.02, y, label, fontsize=20, va='center', transform=ax_legend1.transAxes)

# -----------------------------
# Row 2: 85th percentile speed (Maps B & C)
# -----------------------------
ax_b1 = fig.add_subplot(gs[1,0])
ax_c1 = fig.add_subplot(gs[1,1])
for ax, df, title in zip([ax_b1, ax_c1],[roads_mm, roads_f],["B Speeding incidents\nbased on map-matched trajectories","C Speeding incidents\nbased on filled trajectories"]):
    df['color'] = df['mm_p85_over_maxspeed'].map(color_map) if 'mm' in title else df['f_p85_over_maxspeed'].map(color_map)
    highlight = df[df['name'].isin(highlight_streets)]
    other_roads = df[~df['name'].isin(highlight_streets)]
    other_roads.plot(ax=ax, color=other_roads['color'], linewidth=2, alpha=0.5)
    highlight.plot(ax=ax, color=highlight['color'], linewidth=2, alpha=1)
    annotate_streets(ax, df)
    annotate_school(ax)
    ax.set_axis_off()
    ax.set_title(title, fontsize=28, fontweight='bold')

# Row 2 Legend
pos_b1 = ax_b1.get_position()
pos_c1 = ax_c1.get_position()
legend_ax2 = fig.add_axes([pos_b1.x0, pos_b1.y0-0.03, pos_c1.x1-pos_b1.x0, 0.03])
legend_ax2.axis('off')
handles2 = [mpatches.Patch(color=color_map[False], label='below speed limit'),
            mpatches.Patch(color=color_map[True], label='above speed limit')]
legend_ax2.legend(handles=handles2, loc='center', ncol=2, frameon=False, fontsize=20)
legend_ax2.text(0.5, 1.2, "85th percentile speed", fontsize=22, fontweight='bold', ha='center', transform=legend_ax2.transAxes)

# -----------------------------
# Row 3: % Vehicles speeding (Maps D & E)
# -----------------------------
ax_b2 = fig.add_subplot(gs[2,0])
ax_c2 = fig.add_subplot(gs[2,1])
for ax, col, title in zip([ax_b2, ax_c2], ['mm_speeding_pct','f_speeding_pct'], ["D % vehicles speeding\nmap-matched trajectories","E % vehicles speeding\nfilled trajectories"]):
    highlight = roads_plot[roads_plot['name'].isin(highlight_streets)].copy()
    other_roads = roads_plot[~roads_plot['name'].isin(highlight_streets)].copy()
    other_roads['interval'] = pd.cut(other_roads[col], bins=intervals, include_lowest=True)
    highlight['interval'] = pd.cut(highlight[col], bins=intervals, include_lowest=True)
    other_roads['color_bin'] = other_roads['interval'].astype(str).map(bin_colors_str).fillna(nan_color)
    highlight['color_bin'] = highlight['interval'].astype(str).map(bin_colors_str).fillna(nan_color)
    other_roads.plot(ax=ax, color=other_roads['color_bin'], linewidth=2, alpha=0.9)
    highlight.plot(ax=ax, color=highlight['color_bin'], linewidth=2, alpha=1)
    annotate_streets(ax, roads_plot)
    annotate_school(ax)
    ax.set_axis_off()
    ax.set_title(title, fontsize=28, fontweight='bold')

# Row 3 Legend
pos_b2 = ax_b2.get_position()
pos_c2 = ax_c2.get_position()
legend_ax3 = fig.add_axes([pos_b2.x0, pos_b2.y0-0.03, pos_c2.x1-pos_b2.x0, 0.03])
legend_ax3.axis('off')

# Round only the last label to remove decimal
legend_labels_pct[-1] = legend_labels_pct[-1].replace(f"{roads_plot[['mm_speeding_pct','f_speeding_pct']].max().max():.1f}", 
                                                      f"{int(roads_plot[['mm_speeding_pct','f_speeding_pct']].max().max())}")

# Then create legend as before
handles3 = [mpatches.Patch(color=col, label=lbl) for col, lbl in zip(colors_map_pct, legend_labels_pct)]
legend_ax3.legend(handles=handles3, loc='center', ncol=len(handles3), frameon=False, fontsize=20)
legend_ax3.text(0.5, 1.2, "% of vehicles speeding", fontsize=22, fontweight='bold', ha='center', transform=legend_ax3.transAxes)


handles3 = [mpatches.Patch(color=col, label=lbl) for col, lbl in zip(colors_map_pct, legend_labels_pct)]
legend_ax3.legend(handles=handles3, loc='center', ncol=len(handles3), frameon=False, fontsize=20)
legend_ax3.text(0.5,1.2,"% of vehicles speeding", fontsize=22, fontweight='bold', ha='center', transform=legend_ax3.transAxes)

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_ProportionOfSpeedingIncidents_legendLargeToSmall_2.svg", dpi=300, bbox_inches='tight') 
plt.show()


#%% look at median speed instead to class speeding incidents
roads_mm_median = roads[roads['mm_median_over_maxspeed'].notna()]  # for B
roads_f_median  = roads[roads['f_median_over_maxspeed'].notna()]  # for C

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import math
import matplotlib.gridspec as gridspec

# Highlight streets
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']

# Color mapping for Boolean median-over-limit
color_map = {False: 'grey', True: '#de2d26'}

# -----------------------------
# Prepare roads
# -----------------------------
roads_mm_median = roads[roads['mm_median_over_maxspeed'].notna()]  # for B
roads_f_median  = roads[roads['f_median_over_maxspeed'].notna()]  # for C

# Figure
fig = plt.figure(figsize=(18, 12))
gs = gridspec.GridSpec(1, 2, width_ratios=[1, 1], figure=fig, wspace=0.05)

# -----------------------------
# Helper functions
# -----------------------------
def annotate_streets(ax, gdf):
    highlight = gdf[gdf['name'].isin(highlight_streets)]
    highlight_merged = highlight.dissolve(by='name')
    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)
        start, end = line.coords[0], line.coords[-1]
        angle = math.degrees(math.atan2(end[1]-start[1], end[0]-start[0]))
        if angle > 90: angle -= 180
        if angle < -90: angle += 180
        ax.annotate(
            labels.get(name,name),
            xy=(midpoint.x, midpoint.y),
            xytext=offsets.get(name,(0,0)),
            textcoords='offset points',
            fontsize=16,
            fontweight='normal',
            rotation=angle,
            rotation_mode='anchor',
            ha='center',
            va='center',
            path_effects=[pe.withStroke(linewidth=2, foreground='white')]
        )

def annotate_school(ax):
    fb_school_poly.plot(ax=ax, color='grey', alpha=0.5)
    pt = fb_school.iloc[0].geometry.representative_point()
    ax.annotate(
        'Primary\nSchool',
        xy=(pt.x, pt.y),
        xytext=(-10,-20),
        textcoords='offset points',
        fontsize=16,
        fontweight='bold',
        path_effects=[pe.withStroke(linewidth=3, foreground='white')],
        alpha=0.8
    )

# -----------------------------
# Plot B: Median map-matched
# -----------------------------
ax_b = fig.add_subplot(gs[0, 0])
highlight = roads_mm_median[roads_mm_median['name'].isin(highlight_streets)]
other_roads = roads_mm_median[~roads_mm_median['name'].isin(highlight_streets)]

# Assign colors
other_roads['color'] = other_roads['mm_median_over_maxspeed'].map(color_map)
highlight['color'] = highlight['mm_median_over_maxspeed'].map(color_map)

other_roads.plot(ax=ax_b, color=other_roads['color'], linewidth=2, alpha=0.5)
highlight.plot(ax=ax_b, color=highlight['color'], linewidth=2, alpha=1)

annotate_streets(ax_b, roads_mm_median)
annotate_school(ax_b)
ax_b.set_axis_off()
ax_b.set_title("A Median speed incidents\nmap-matched trajectories", fontsize=22, fontweight='bold')

# -----------------------------
# Plot C: Median filled
# -----------------------------
ax_c = fig.add_subplot(gs[0, 1])
highlight = roads_f_median[roads_f_median['name'].isin(highlight_streets)]
other_roads = roads_f_median[~roads_f_median['name'].isin(highlight_streets)]

# Assign colors
other_roads['color'] = other_roads['f_median_over_maxspeed'].map(color_map)
highlight['color'] = highlight['f_median_over_maxspeed'].map(color_map)

other_roads.plot(ax=ax_c, color=other_roads['color'], linewidth=2, alpha=0.5)
highlight.plot(ax=ax_c, color=highlight['color'], linewidth=2, alpha=1)

annotate_streets(ax_c, roads_f_median)
annotate_school(ax_c)
ax_c.set_axis_off()
ax_c.set_title("B Median speed incidents\nfilled trajectories", fontsize=22, fontweight='bold')

# -----------------------------
# Legend for B & C
# -----------------------------
pos_b = ax_b.get_position()
pos_c = ax_c.get_position()
legend_ax = fig.add_axes([pos_b.x0, pos_b.y0 - 0.05, pos_c.x1 - pos_b.x0, 0.03])
legend_ax.axis('off')
handles = [
    mpatches.Patch(color=color_map[False], label='Below speed limit'),
    mpatches.Patch(color=color_map[True], label='Above speed limit')
]
legend_ax.legend(handles=handles, loc='center', ncol=2, frameon=False, fontsize=16)
legend_ax.text(0.5, 1.2, "Median speed", fontsize=18, fontweight='bold', ha='center', transform=legend_ax.transAxes)

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_SpeedingIncidentsBasedOnMedianSpeed.svg", dpi=300, bbox_inches='tight') 
plt.show()


###########################################################
##########################################################
###########################################################
#%% update on speed stats
#%% (vi) CHANGES IN SPEED ON ROAD NETWORK
# get median speed per road segment
import geopandas as gpd
import pandas as pd

mapmatched_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/mapmatchedTraj_roadSegments_finalOSMID.parquet')
cloaked_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')
filled_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')

#calculate median speed by road segment
mm_speed_stats = mapmatched_gdf.groupby("osmid_final")["speed_kmh"].agg(
    mm_median_speed_kmh="median",
    mm_mean_speed_kmh="mean",
    mm_max_speed_kmh="max",
    mm_std_speed_kmh="std",
    n_mapmatched="count"
).reset_index()


c_speed_stats = cloaked_gdf.groupby("osmid_final")["speed_kmh"].agg(
    c_median_speed_kmh="median",
    c_mean_speed_kmh="mean",
    c_max_speed_kmh="max",
    c_std_speed_kmh="std",
    n_cloaked="count"
).reset_index()


filled_gdf['speed_kmh'] = filled_gdf['filled_speed_kmh'].copy()
f_speed_stats = filled_gdf.groupby("osmid_final")["speed_kmh"].agg(
    f_median_speed_kmh="median",
    f_mean_speed_kmh="mean",
    f_max_speed_kmh="max",
    f_std_speed_kmh="std",
    n_filled="count"
).reset_index()


speed_stats = mm_speed_stats.merge(c_speed_stats, on='osmid_final', how='left') # left because we only want osmids that had speed originally
speed_stats = speed_stats.merge(f_speed_stats, on='osmid_final', how='left')
speed_stats.head()

# %%
import pandas as pd

# Copy differences
speed_stats["diff_c_mm"] = speed_stats["c_median_speed_kmh"] - speed_stats["mm_median_speed_kmh"]
speed_stats["diff_f_mm"] = speed_stats["f_median_speed_kmh"] - speed_stats["mm_median_speed_kmh"]
diff = speed_stats["diff_f_mm"].copy()

# Define categories
conditions = [
    diff > 0,   # higher
    diff < 0,   # lower
    diff == 0   # unchanged
]
choices = ["Higher", "Lower", "Unchanged"]

categories = pd.Series(pd.NA, index=diff.index)
for cond, choice in zip(conditions, choices):
    categories.loc[cond] = choice

# Create summary table
summary_table = pd.DataFrame({
    "Category": choices,
    "Count": [ (categories == c).sum() for c in choices ]
})

# Fraction
summary_table["Fraction (%)"] = (summary_table["Count"] / len(diff) * 100).round(1)

# Median change in km/h
summary_table["Median Change (km/h)"] = [
    diff[categories == c].median() for c in choices
]

print(summary_table)

#
#    Category  Count  Fraction (%)  Median Change (km/h)
#0     Higher  24819          36.2          1.433640e-02
#1      Lower  20270          29.6         -8.196306e-10
#2  Unchanged  23077          33.7          0.000000e+00

#%%
import pandas as pd
import numpy as np

# We'll use the filled vs map-matched median speeds
df = speed_stats.copy()

# drop rows where mm_median_speed_kmh is 0 to avoid division by zero
df = df[df["mm_median_speed_kmh"] > 0].copy()

# calculate percent change
df["pct_change_f_mm"] = (df["f_median_speed_kmh"] - df["mm_median_speed_kmh"]) / df["mm_median_speed_kmh"] * 100

# categorize
def categorize(change):
    if change > 0:
        return "Higher"
    elif change < 0:
        return "Lower"
    else:
        return "Unchanged"

df["category"] = df["pct_change_f_mm"].apply(categorize)

# summarize
summary = df.groupby("category").agg(
    Count=("category", "size"),
    Fraction_Percent=("category", lambda x: 100 * len(x) / len(df)),
    Median_Change_pct=("pct_change_f_mm", "median")
).reset_index()

print(summary)
#    category  Count  Fraction_Percent  Median_Change_pct
#0     Higher  24412         38.360125       4.977871e-02
#1      Lower  20270         31.851538      -9.188522e-09
#2  Unchanged  18957         29.788337       0.000000e+00