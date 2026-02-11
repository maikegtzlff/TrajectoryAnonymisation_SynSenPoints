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
# Ensure legend text is black
for text in legend.get_texts():
    text.set_color("black")

plt.tight_layout()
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