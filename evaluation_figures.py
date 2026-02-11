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
# ---------------- Panel with aligned baselines ----------------
fig, axs = plt.subplots(1, 3, figsize=(18,5), sharey=False)

# Common settings
annotation_color = '#555555'
box_colors = ['#cb1f73', '#383a6b']
width = 0.4
letter_labels = ['A','B','C']

x_positions = [0, 1.2]  # consistent spacing for all plots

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

plt.tight_layout()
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
legend_elements = [
    Patch(facecolor='white', edgecolor='black', label='Median'),
    Patch(facecolor='white', edgecolor='black', hatch='///', label='85th Percentile')
]

ax.legend(
    handles=legend_elements,
    frameon=False,
    fontsize=13,
    loc='center left',
    bbox_to_anchor=(1.02, 0.5)  # outside right
)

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

# Horizontal dotted lines like boxplot style
ax.yaxis.grid(True, linestyle=':', color='grey', linewidth=0.8, alpha=0.5)

# Show only left spine as y-axis line
ax.spines['left'].set_visible(True)
ax.spines['left'].set_linewidth(1.5)
ax.spines['left'].set_color('black')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.spines['bottom'].set_visible(False)

# --- Legend underneath with numeric ranges ---
numeric_labels = [
    '0 to 5',      # walking
    '>5 to 20',     # Low-speed
    '>20 to 40',    # Mid-speed 1
    '>40 to 60',    # Mid-speed 2
    '>60 to 80',    # High-speed 1
    '>80 to 150'    # High-speed 2
]

legend_handles = [plt.Rectangle((0,0),1,1,color=colors[cls]) for cls in stack_order]
ax.legend(
    legend_handles,
    numeric_labels,
    title='Speed (km/h)',
    loc='upper center',
    bbox_to_anchor=(0.5, -0.15),
    ncol=len(stack_order),
    frameon=False
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig7_MedianSpeedUserTimeOfDay_stackedBars.svg", dpi=300, bbox_inches='tight')
plt.show()


#%% update the bar chart with matching speed classes from analysis later on

speed_class.head()
# mm_median_speed, c_median_speed, f_median_speed

#%%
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

ax.legend(
    legend_handles,
    numeric_labels,
    title='Speed (km/h)',
    loc='center left',
    bbox_to_anchor=(1.02, 0.5),  # right of axes, centered vertically
    ncol=1,
    frameon=False
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig7_MedianSpeedUserTimeOfDay_stackedBars_v2.svg",
            dpi=300, bbox_inches='tight')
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

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig11_speedingincidents4kmh_allAkl.svg",
            dpi=300, bbox_inches='tight')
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
# %%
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
titles = ["(A) t$_{m}$", "(B) t$_{c}$", "(C) t$_{f}$"]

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

# Colors for bins (skip very light yellow)
colors_list = [cmap(0.2 + 0.8 * j / n_bins) for j in range(n_bins)]

# ----------------------------
# FIGURE (vertical maps, side legend)
# ----------------------------
fig = plt.figure(figsize=(10, 12))  # taller and wider to fit legend
gs = fig.add_gridspec(3, 2, width_ratios=[1, 0.2], hspace=0.1, wspace=0.05)

for i, (col, title) in enumerate(zip(cols, titles)):
    ax = fig.add_subplot(gs[i, 0])  # left column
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

    # Plot
    gdf.plot(
        color=color_series,
        edgecolor='black',
        linewidth=0.3,
        ax=ax
    )
    ax.set_title(title, loc='left', pad=5, fontweight='bold',  fontsize=16)
    ax.set_axis_off()

# ----------------------------
# LEGEND (right side)
# ----------------------------
handles = [
    Patch(facecolor=nan_color, edgecolor='black', label='No data'),
    Patch(facecolor=zero_color, edgecolor='black', label='Zero')
]

for i in range(n_bins):
    label = f"{int(bins[i])} – {int(bins[i+1])}"
    handles.append(Patch(facecolor=colors_list[i], edgecolor='black', label=label))

from matplotlib.patches import Patch

# Create a "title" patch (invisible)
title_patch = Patch(facecolor='none', edgecolor='none', label='Points on road')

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
    labelspacing=1.2,   # vertical spacing
    fontsize=12 
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures/Figures_final/fig8_roadnetworkCogerage_pointsOnRoads.svg",
            dpi=300, bbox_inches='tight')
plt.show()

#%%
