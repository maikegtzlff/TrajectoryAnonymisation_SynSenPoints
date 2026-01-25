#%% load data
import geopandas as gpd
import pandas as pd

mapmatched_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/mapmatchedTraj_roadSegments_finalOSMID.parquet')
cloaked_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/cloakedTraj_roadSegments_finalOSMID.parquet')
filled_gdf = gpd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/finalTraj_roadSegments_finalOSMID.parquet')
filled_gdf['hour'] = pd.to_datetime(filled_gdf['unix_timestamp'], unit='s', utc=True).dt.tz_convert('Pacific/Auckland').dt.hour
filled_gdf['speed_kmh'] = filled_gdf['filled_speed_kmh'].copy()

# all crs in 2193
mapmatched_gdf = mapmatched_gdf.to_crs(2193)
cloaked_gdf = cloaked_gdf.to_crs(2193)
filled_gdf = filled_gdf.to_crs(2193)

#%% run some statistics on overall speed, not by segment
mapmatched_gdf.head()

# look at distirbution. which tests to apply







#%% look at 15th, 50th and 85th percentile and STD





#%% look at 10mph pace
import numpy as np

def speed_pace(speeds, pace_width=15, step=0.5, min_speed=None):
    """
    Calculate the speed pace (e.g. 15 km/h pace) for a 1D array of speeds.

    Parameters
    ----------
    speeds : array-like
        One speed per vehicle (or per trip–segment), in km/h.
    pace_width : float, default 15
        Width of the pace window in km/h.
    step : float, default 0.5
        Step size for sliding the window (km/h).
    min_speed : float or None, default None
        Optional lower cutoff to exclude very low speeds (e.g. stops).

    Returns
    -------
    pace_lo : float
        Lower bound of the pace (km/h).
    pace_hi : float
        Upper bound of the pace (km/h).
    pct_in_pace : float
        Percentage of observations within the pace.
    """

    speeds = np.asarray(speeds, dtype=float)
    speeds = speeds[~np.isnan(speeds)]

    if min_speed is not None:
        speeds = speeds[speeds >= min_speed]

    if len(speeds) == 0:
        return np.nan, np.nan, np.nan

    best_lo, best_hi, best_count = np.nan, np.nan, 0

    lo_vals = np.arange(
        speeds.min(),
        speeds.max() - pace_width + step,
        step
    )

    for lo in lo_vals:
        hi = lo + pace_width
        count = ((speeds >= lo) & (speeds <= hi)).sum()
        if count > best_count:
            best_lo, best_hi, best_count = lo, hi, count

    pct_in_pace = best_count / len(speeds) * 100

    return round(best_lo,2), round(best_hi,2), round(pct_in_pace,2)

#%% 10mph pace for map-macthed
speed_pace(mapmatched_gdf.speed_kmh.to_numpy())# (np.float64(0.0), np.float64(15.0), np.float64(61.393757266508885))

# (mapmatched_gdf["speed_kmh"] <= 1).mean() 
# np.float64(0.4661465866004885)

#%% for map-macthed over 5kmh
speed_pace(mapmatched_gdf.speed_kmh.to_numpy(), min_speed=5)
# (np.float64(5.0000264566959505),  np.float64(20.00002645669595),  np.float64(21.534583358114507))

#%%

#%%
trip_segment_speed = (
    mapmatched_gdf
    .groupby(["tid_subid", "osmid_final"], as_index=False)
    .agg(
        rep_speed_kmh=("speed_kmh", "median"),
        n_points=("speed_kmh", "size")
    )
)

#%%
trip_segment_speed.head()
#%%
print(speed_pace(trip_segment_speed.rep_speed_kmh.to_numpy()))
print(speed_pace(trip_segment_speed.rep_speed_kmh.to_numpy(), min_speed=5))





#%%
round(((trip_segment_speed["rep_speed_kmh"] <= 1).mean())*100,2)
#round(((mapmatched_gdf["speed_kmh"] <= 1).mean())*100,2)


#%%
import numpy as np

#speeds = trip_segment_speed_mm["rep_speed_kmh"]
#speeds = mapmatched_gdf["speed_kmh"]

#speeds = cloaked_gdf["speed_kmh"]
#print((cloaked_gdf["speed_kmh"] <= 1).mean())

#speeds = filled_gdf["speed_kmh"]

speeds = trip_segment_speed["rep_speed_kmh"]
speeds = speeds[speeds>=5]

agg_stats = {
    "15th_percentile": round(np.percentile(speeds, 15),2),
    "median_speed_kmh": round(np.median(speeds),2),
    "85th_percentile": round(np.percentile(speeds, 85),2),
    "max_speed_kmh": round(speeds.max(),2),
    "mean_speed_kmh": round(speeds.mean(),2),
    "std_speed_kmh": round(speeds.std(),2),
    "n": len(speeds)
}

agg_stats

#%%
print(speed_pace(filled_gdf.speed_kmh.to_numpy()))
print(speed_pace(filled_gdf.speed_kmh.to_numpy(), min_speed=5))








##########################################################################
#%% look at one representative speed per trip and road segment instead (for 10mph pace)
import pandas as pd

def agg_with_prefix(df, prefix):
    return (
        df.groupby(["tid_subid", "osmid_final"], as_index=False)
          .agg(
              rep_speed_kmh=("speed_kmh", "median"),
              n_points=("speed_kmh", "size")
          )
          .rename(columns={
              "rep_speed_kmh": f"{prefix}_rep_speed_kmh",
              "n_points": f"{prefix}_n_points"
          })
    )

mapmatched_gdf_agg = agg_with_prefix(mapmatched_gdf, "mm")
cloaked_gdf_agg = agg_with_prefix(cloaked_gdf, "c")
filled_gdf_agg = agg_with_prefix(filled_gdf, "f")

from functools import reduce

# Merge all three on ["tid_subid", "osmid_final"]
dfs_to_merge = [mapmatched_gdf_agg, cloaked_gdf_agg, filled_gdf_agg]

speed_tid_onEdge = reduce(lambda left, right: pd.merge(left, right, on=["tid_subid", "osmid_final"], how="outer"), dfs_to_merge)
speed_tid_onEdge.head()

#%% are there nan speeds? - yes
print(speed_tid_onEdge.mm_rep_speed_kmh.isna().any())
print(speed_tid_onEdge.c_rep_speed_kmh.isna().any())
print(speed_tid_onEdge.f_rep_speed_kmh.isna().any())

#%% export these speeds
speed_tid_onEdge.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge.parquet')





#%% 
import pandas as pd
speed_tid_onEdge = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge.parquet')
speed_tid_onEdge.head()

#%% make a figure to represent speed averages
print(round(speed_tid_onEdge.mm_rep_speed_kmh.mean(),2))
print(round(speed_tid_onEdge.c_rep_speed_kmh.mean(),2))
print(round(speed_tid_onEdge.f_rep_speed_kmh.mean(),2))

#%% 
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# Calculate statistics
stats = pd.DataFrame({
    "Median": [
        speed_tid_onEdge["mm_rep_speed_kmh"].median(),
        speed_tid_onEdge["c_rep_speed_kmh"].median(),
        speed_tid_onEdge["f_rep_speed_kmh"].median()
    ],
    "85th Percentile": [
        np.nanpercentile(speed_tid_onEdge["mm_rep_speed_kmh"], 85),
        np.nanpercentile(speed_tid_onEdge["c_rep_speed_kmh"], 85),
        np.nanpercentile(speed_tid_onEdge["f_rep_speed_kmh"], 85)
    ],
    "Std Dev": [
        speed_tid_onEdge["mm_rep_speed_kmh"].std(),
        speed_tid_onEdge["c_rep_speed_kmh"].std(),
        speed_tid_onEdge["f_rep_speed_kmh"].std()
    ]
}, index=["Map-matched", "Cloaked", "Filled"])


# apply ggplot style
plt.style.use('ggplot')

# order bars
bar_order = ["Map-matched", "Cloaked", "Filled"]
colors = ['#6baed6', '#3182bd', '#08519c']


fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)

xlabels = ["Median speed (km/h)", "85th Percentile (km/h)", "Std Dev (km/h)"]

for i, col in enumerate(stats.columns):
    axes[i].barh(bar_order, stats.loc[bar_order, col], color=colors, edgecolor='black')  # black edges like ggplot
    #axes[i].set_title(col, fontsize=18, fontweight='bold')
    axes[i].set_xlabel(xlabels[i], fontsize=16)  
    axes[i].tick_params(axis='y', labelsize=16)
    axes[i].tick_params(axis='x', labelsize=12)
    axes[i].invert_yaxis()  # Map-matched at top
    
    # Value labels
    for j, value in enumerate(stats.loc[bar_order, col]):
        #axes[i].text(value + 0.1, j, f"{value:.2f}", va='center', fontsize=16)
        axes[i].text(value - 0.5, j, f"{value:.2f}", va='center', ha='right', color='white', fontsize=16, fontweight='bold')

plt.tight_layout()
#plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Median_tidSpeedOnEdge_stats.png", dpi=300, bbox_inches='tight')
plt.show()


#%%
import matplotlib.pyplot as plt
from scipy.stats import skew

cols = [
    "mm_rep_speed_kmh",
    "c_rep_speed_kmh",
    "f_rep_speed_kmh",
]

titles = [
    "Speed on mapmatched roads",
    "Speed on cloaked roads",
    "Speed on filled roads",
]

fig, axes = plt.subplots(1, 3, figsize=(15, 4), sharey=True)

for ax, col, title in zip(axes, cols, titles):
    ax.hist(speed_tid_onEdge[col].dropna(), bins=40)
    # Skewness
    data = speed_tid_onEdge[col].dropna()
    s = skew(data, nan_policy="omit")

    # Labels
    ax.set_title(f"{title}\nSkewness = {s:.2f}")
    ax.set_xlabel("Speed (km/h)")

axes[0].set_ylabel("Frequency")

plt.tight_layout()
plt.show()

#%% looking at differneces in speed
# %%
from scipy.stats import skew

diff_A = speed_tid_onEdge["c_rep_speed_kmh"] - speed_tid_onEdge["mm_rep_speed_kmh"]
diff_B = speed_tid_onEdge["f_rep_speed_kmh"] - speed_tid_onEdge["mm_rep_speed_kmh"]

skew(diff_A.dropna()), skew(diff_B.dropna())

# %%
fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)

axes[0].hist(diff_A.dropna(), bins=40)
axes[0].set_title("Manip A − Original\nSkew = −2.72")
axes[0].set_xlabel("Speed difference (km/h)")

axes[1].hist(diff_B.dropna(), bins=40)
axes[1].set_title("Manip B − Original\nSkew = −1.00")
axes[1].set_xlabel("Speed difference (km/h)")

axes[0].set_ylabel("Frequency")
plt.tight_layout()
plt.show()


#%% boxplots
import matplotlib.pyplot as plt
import numpy as np

cols = ["mm_rep_speed_kmh", "c_rep_speed_kmh", "f_rep_speed_kmh"]
labels = ["map-matched", "cloaked", "filled"]

df_clean = speed_tid_onEdge[cols].dropna()

fig, ax = plt.subplots(figsize=(8, 5))

# Draw boxplot and make median line visible
bp = ax.boxplot(
    [df_clean[col] for col in cols],
    labels=labels,
    patch_artist=True,
    medianprops=dict(color='black', linewidth=2),  # <-- median line
    whiskerprops=dict(color='black', linewidth=1.5),
    capprops=dict(color='black', linewidth=1.5),
    boxprops=dict(facecolor='lightgrey', color='black')  # optional fill color
)

# Annotate Q1, Q2 (median), Q3, whiskers
for i, col in enumerate(cols, start=1):
    data = df_clean[col]
    q1 = np.percentile(data, 25)
    median = np.median(data)
    q3 = np.percentile(data, 75)
    
    whisker_low = bp['whiskers'][2*(i-1)].get_ydata()[1]
    whisker_high = bp['whiskers'][2*(i-1)+1].get_ydata()[1]
    
    ax.text(i, q1, f"Q1={q1:.1f}", ha='center', va='bottom', fontsize=9, color='black')
    ax.text(i, median, f"Q2={median:.1f}", ha='center', va='center', fontsize=9, fontweight='bold', color='white')
    ax.text(i, q3, f"Q3={q3:.1f}", ha='center', va='top', fontsize=9, color='black')
    
    ax.text(i, whisker_low, f"min={whisker_low:.1f}", ha='center', va='top', fontsize=8, color='black')
    ax.text(i, whisker_high, f"max={whisker_high:.1f}", ha='center', va='bottom', fontsize=8, color='black')

ax.set_ylabel("Speed (km/h)")
ax.grid(axis='y', linestyle='--', alpha=0.5)

plt.tight_layout()
plt.show()


#%% testing for any differences: friedman test
from scipy.stats import friedmanchisquare

df_clean = speed_tid_onEdge[["mm_rep_speed_kmh", "c_rep_speed_kmh", "f_rep_speed_kmh"]].dropna()

stat, p = friedmanchisquare(
    df_clean["mm_rep_speed_kmh"],
    df_clean["c_rep_speed_kmh"],
    df_clean["f_rep_speed_kmh"]
)

print(stat)
print(p)

#%% apirwise comparison: Wilcoxon signed-rank tests
from scipy.stats import wilcoxon
from statsmodels.stats.multitest import multipletests

pairs = [
    ("mm_rep_speed_kmh", "c_rep_speed_kmh"),
    ("mm_rep_speed_kmh", "f_rep_speed_kmh"),
    ("c_rep_speed_kmh", "f_rep_speed_kmh")
]

pvals = []

for a, b in pairs:
    stat, p = wilcoxon(df_clean[f"{a}"], df_clean[f"{b}"])
    pvals.append(p)

# Multiple-testing correction
_, p_adj, _, _ = multipletests(pvals, method="holm")

list(zip(pairs, p_adj))


#%% now look at scaterplots: 85th percentile of median tid speed on each edge
# i.e., one scatter point per osm edge id with the 85th percentile on that edge

#%% SPEED ON ROAD SEGMENT
import numpy as np
import pandas as pd

# List of columns to aggregate
speed_cols = ["mm_rep_speed_kmh", "c_rep_speed_kmh", "f_rep_speed_kmh"]

# Safe percentile function
def safe_percentile(x, q):
    x = x.dropna()
    return np.percentile(x, q) if len(x) > 0 else np.nan

# Build aggregation dictionary dynamically
agg_dict = {}
for col in speed_cols:
    agg_dict[col] = [
        ("median", "median"),
        ("p15", lambda x: safe_percentile(x, 15)),
        ("p85", lambda x: safe_percentile(x, 85)),
        ("mean", "mean"),
        ("std", "std"),
        ("n", "count")
    ]

# Perform groupby and aggregation
speed_stats = speed_tid_onEdge.groupby("osmid_final").agg(agg_dict)

# Flatten multi-level columns
speed_stats.columns = [f"{col}_{stat}" for col, stat in speed_stats.columns]

# Reset index for a clean dataframe
speed_stats = speed_stats.reset_index()
speed_stats.head()

#%% fill na std with 0
std_cols = [col for col in speed_stats.columns if col.endswith('_std')]
speed_stats[std_cols] = speed_stats[std_cols].fillna(0)

#%% but mot when n is 0
n_cols = [col for col in speed_stats.columns if col.endswith('_n')]
import numpy as np

for std_col in std_cols:
    prefix = std_col.replace('_std', '')
    n_col = f"{prefix}_n"
    
    if n_col in speed_stats.columns:
        speed_stats.loc[speed_stats[n_col] == 0, std_col] = np.nan



#%% export these aggregate statistics per osmid - based on median tid speed on osmid
speed_stats.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge_AggregatedToEdge.parquet')
#%%
import pandas as pd
speed_stats = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge_AggregatedToEdge.parquet')
speed_stats.head()

#%%
speed_stats.columns
# mm_rep_speed_kmh_median, c_rep_speed_kmh_median, f_rep_speed_kmh_median
# mm_rep_speed_kmh_p85, c_rep_speed_kmh_p85, f_rep_speed_kmh_p85

#%% look at median for each
print("median of map-matched median speed map-matched", speed_stats.mm_rep_speed_kmh_median.median())
print("median of cloaked median speed map-matched", speed_stats.c_rep_speed_kmh_median.median())
print("median of filled median speed map-matched", speed_stats.f_rep_speed_kmh_median.median())

print("median of map-matched 85th percentile speed map-matched", speed_stats.mm_rep_speed_kmh_p85.median())
print("median of cloaked 85th percentile speed map-matched", speed_stats.c_rep_speed_kmh_p85.median())
print("median of filled 85th percentile speed map-matched", speed_stats.f_rep_speed_kmh_p85.median())

#%%
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# Calculate statistics
stats = pd.DataFrame({
    "Median": [
        speed_stats["mm_rep_speed_kmh_median"].median(),
        speed_stats["c_rep_speed_kmh_median"].median(),
        speed_stats["f_rep_speed_kmh_median"].median()
    ],
    "85th Percentile": [
        np.nanpercentile(speed_stats["mm_rep_speed_kmh_median"], 85),
        np.nanpercentile(speed_stats["c_rep_speed_kmh_median"], 85),
        np.nanpercentile(speed_stats["f_rep_speed_kmh_median"], 85)
    ],
    "Std Dev": [
        speed_stats["mm_rep_speed_kmh_median"].std(),
        speed_stats["c_rep_speed_kmh_median"].std(),
        speed_stats["f_rep_speed_kmh_median"].std()
    ]
}, index=["Map-matched", "Cloaked", "Filled"])


# apply ggplot style
plt.style.use('ggplot')

# order bars
bar_order = ["Map-matched", "Cloaked", "Filled"]
colors = ['#6baed6', '#3182bd', '#08519c']


fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)

xlabels = ["Median speed (km/h)", "85th Percentile (km/h)", "Std Dev (km/h)"]

for i, col in enumerate(stats.columns):
    axes[i].barh(bar_order, stats.loc[bar_order, col], color=colors, edgecolor='black')  # black edges like ggplot
    #axes[i].set_title(col, fontsize=18, fontweight='bold')
    axes[i].set_xlabel(xlabels[i], fontsize=16)  
    axes[i].tick_params(axis='y', labelsize=16)
    axes[i].tick_params(axis='x', labelsize=12)
    axes[i].invert_yaxis()  # Map-matched at top
    
    # Value labels
    for j, value in enumerate(stats.loc[bar_order, col]):
        #axes[i].text(value + 0.1, j, f"{value:.2f}", va='center', fontsize=16)
        axes[i].text(value - 0.5, j, f"{value:.2f}", va='center', ha='right', color='white', fontsize=16, fontweight='bold')

plt.tight_layout()
#plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Median_tidSpeedOnEdge_stats.png", dpi=300, bbox_inches='tight')
plt.show()



#%%
# Calculate statistics
stats = pd.DataFrame({
    "Median": [
        speed_stats["mm_rep_speed_kmh_p85"].median(),
        speed_stats["c_rep_speed_kmh_p85"].median(),
        speed_stats["f_rep_speed_kmh_p85"].median()
    ],
    "85th Percentile": [
        np.nanpercentile(speed_stats["mm_rep_speed_kmh_p85"], 85),
        np.nanpercentile(speed_stats["c_rep_speed_kmh_p85"], 85),
        np.nanpercentile(speed_stats["f_rep_speed_kmh_p85"], 85)
    ],
    "Std Dev": [
        speed_stats["mm_rep_speed_kmh_p85"].std(),
        speed_stats["c_rep_speed_kmh_p85"].std(),
        speed_stats["f_rep_speed_kmh_p85"].std()
    ]
}, index=["Map-matched", "Cloaked", "Filled"])


# apply ggplot style
plt.style.use('ggplot')

# order bars
bar_order = ["Map-matched", "Cloaked", "Filled"]
colors = ['#6baed6', '#3182bd', '#08519c']


fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)

xlabels = ["Median speed (km/h)", "85th Percentile (km/h)", "Std Dev (km/h)"]

for i, col in enumerate(stats.columns):
    axes[i].barh(bar_order, stats.loc[bar_order, col], color=colors, edgecolor='black')  # black edges like ggplot
    #axes[i].set_title(col, fontsize=18, fontweight='bold')
    axes[i].set_xlabel(xlabels[i], fontsize=16)  
    axes[i].tick_params(axis='y', labelsize=16)
    axes[i].tick_params(axis='x', labelsize=12)
    axes[i].invert_yaxis()  # Map-matched at top
    
    # Value labels
    for j, value in enumerate(stats.loc[bar_order, col]):
        #axes[i].text(value + 0.1, j, f"{value:.2f}", va='center', fontsize=16)
        axes[i].text(value - 0.5, j, f"{value:.2f}", va='center', ha='right', color='white', fontsize=16, fontweight='bold')

plt.tight_layout()
#plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Median_tidSpeedOnEdge_stats.png", dpi=300, bbox_inches='tight')
plt.show()




#%% Friedman/Wilcoxon analysis
#%% testing for any differences: friedman test
from scipy.stats import friedmanchisquare

df_clean = speed_stats[["mm_rep_speed_kmh_median", "c_rep_speed_kmh_median", "f_rep_speed_kmh_median"]].dropna()

stat, p = friedmanchisquare(
    df_clean["mm_rep_speed_kmh_median"],
    df_clean["c_rep_speed_kmh_median"],
    df_clean["f_rep_speed_kmh_median"]
)

print(stat)
print(p)

#%% and for 85th percentile speed
df_clean = speed_stats[["mm_rep_speed_kmh_p85", "c_rep_speed_kmh_p85", "f_rep_speed_kmh_p85"]].dropna()

stat, p = friedmanchisquare(
    df_clean["mm_rep_speed_kmh_p85"],
    df_clean["c_rep_speed_kmh_p85"],
    df_clean["f_rep_speed_kmh_p85"]
)

print(stat)
print(p)


#%% pairwise comparison: Wilcoxon signed-rank tests
from scipy.stats import wilcoxon
from statsmodels.stats.multitest import multipletests
df_clean = speed_stats[["mm_rep_speed_kmh_median", "c_rep_speed_kmh_median", "f_rep_speed_kmh_median"]].dropna()

pairs = [
    ("mm_rep_speed_kmh_median", "c_rep_speed_kmh_median"),
    ("mm_rep_speed_kmh_median", "f_rep_speed_kmh_median"),
    ("c_rep_speed_kmh_median", "f_rep_speed_kmh_median")
]

pvals = []

for a, b in pairs:
    stat, p = wilcoxon(df_clean[f"{a}"], df_clean[f"{b}"])
    pvals.append(p)

# Multiple-testing correction
_, p_adj, _, _ = multipletests(pvals, method="holm")

list(zip(pairs, p_adj))

#%% and 85th percetile
df_clean = speed_stats[["mm_rep_speed_kmh_p85", "c_rep_speed_kmh_p85", "f_rep_speed_kmh_p85"]].dropna()

pairs = [
    ("mm_rep_speed_kmh_p85", "c_rep_speed_kmh_p85"),
    ("mm_rep_speed_kmh_p85", "f_rep_speed_kmh_p85"),
    ("c_rep_speed_kmh_p85", "f_rep_speed_kmh_p85")
]

pvals = []

for a, b in pairs:
    stat, p = wilcoxon(df_clean[f"{a}"], df_clean[f"{b}"])
    pvals.append(p)

# Multiple-testing correction
_, p_adj, _, _ = multipletests(pvals, method="holm")

list(zip(pairs, p_adj))


#%% boxplot
import matplotlib.pyplot as plt
import numpy as np

# Columns in your dataframe
cols_median = ["mm_rep_speed_kmh_median", "c_rep_speed_kmh_median", "f_rep_speed_kmh_median"]
cols_p85 = ["mm_rep_speed_kmh_p85", "c_rep_speed_kmh_p85", "f_rep_speed_kmh_p85"]
labels = ["Original", "Cloaked", "Filled"]

# Separate clean dataframes
df_median = speed_stats[cols_median].dropna()
df_p85 = speed_stats[cols_p85].dropna()

# Wilcoxon pairwise p-values (replace with your actual results)
p_values_median = {
    ('Original','Cloaked'): 4.12e-23,
    ('Original','Filled'): 2.52e-147,
    ('Cloaked','Filled'): 3.20e-222
}

p_values_p85 = {
    ('Original','Cloaked'): 2.32e-15,
    ('Original','Filled'): 0.0,
    ('Cloaked','Filled'): 0.0
}

def p_to_stars(p):
    if p < 0.001:
        return '***'
    elif p < 0.01:
        return '**'
    elif p < 0.05:
        return '*'
    else:
        return 'ns'

# --- Create figure ---
fig, axes = plt.subplots(1, 2, figsize=(14, 6), sharey=True)

for ax, df, cols, title, p_vals in zip(
    axes,
    [df_median, df_p85],
    [cols_median, cols_p85],
    ["Median Speed per Segment", "85th Percentile Speed per Segment"],
    [p_values_median, p_values_p85]
):
    # Draw boxplot
    bp = ax.boxplot(
        [df[col] for col in cols],
        labels=labels,
        patch_artist=True,
        medianprops=dict(color='black', linewidth=2),
        whiskerprops=dict(color='black', linewidth=1.5),
        capprops=dict(color='black', linewidth=1.5),
        boxprops=dict(facecolor='lightgrey', color='black')
    )
    
    # Annotate quartiles, whiskers, and mean
    for i, col in enumerate(cols, start=1):
        data = df[col]
        q1 = np.percentile(data, 25)
        median = np.median(data)
        q3 = np.percentile(data, 75)

        whisker_low = bp['whiskers'][2*(i-1)].get_ydata()[1]
        whisker_high = bp['whiskers'][2*(i-1)+1].get_ydata()[1]

        # Quartiles
        ax.text(i, q1, f"Q1={q1:.1f}", ha='center', va='bottom', fontsize=9)
        ax.text(i, median, f"Q2={median:.1f}", ha='center', va='center', fontsize=9, fontweight='bold', color = 'red')
        ax.text(i, q3, f"Q3={q3:.1f}", ha='center', va='top', fontsize=9)
        # Whiskers
        ax.text(i, whisker_low, f"min={whisker_low:.1f}", ha='center', va='top', fontsize=8)
        ax.text(i, whisker_high, f"max={whisker_high:.1f}", ha='center', va='bottom', fontsize=8)
 
    # Significance stars
    y_max = df.max().max()
    h = y_max*0.05

    # Original vs Cloaked
    ax.plot([1,1,2,2],[y_max+h, y_max+2*h, y_max+2*h, y_max+h], lw=1.5, c='k')
    ax.text(1.5, y_max+2*h, p_to_stars(p_vals[('Original','Cloaked')]), ha='center', va='bottom')

    # Original vs Filled
    ax.plot([1,1,3,3],[y_max+3*h, y_max+4*h, y_max+4*h, y_max+3*h], lw=1.5, c='k')
    ax.text(2, y_max+4*h, p_to_stars(p_vals[('Original','Filled')]), ha='center', va='bottom')

    # Cloaked vs Filled
    ax.plot([2,2,3,3],[y_max+5*h, y_max+6*h, y_max+6*h, y_max+5*h], lw=1.5, c='k')
    ax.text(2.5, y_max+6*h, p_to_stars(p_vals[('Cloaked','Filled')]), ha='center', va='bottom')

    ax.set_title(title)
    ax.set_ylabel("Speed (km/h)")
    ax.grid(axis='y', linestyle='--', alpha=0.5)

plt.tight_layout()
plt.show()







#%% make scatterplot
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import pearsonr

def scatter_with_regression(ax, x, y, color='blue', xlabel='', ylabel='', title=''):
    # Drop NaNs for safety
    mask = np.isfinite(x) & np.isfinite(y)
    x_clean = x[mask]
    y_clean = y[mask]

    ax.scatter(x_clean, y_clean, alpha=0.6, color=color)

    if len(x_clean) > 1:
        # Linear regression
        m, b = np.polyfit(x_clean, y_clean, 1)
        ax.plot(x_clean, m*x_clean + b, color='black')

        # Pearson correlation
        r, _ = pearsonr(x_clean, y_clean)
        # Display equation and r on plot
        ax.text(0.05, 0.95,
                f'y = {m:.2f}x + {b:.2f}\nr = {r:.2f}',
                transform=ax.transAxes,
                fontsize=10,
                verticalalignment='top',
                bbox=dict(facecolor='white', alpha=0.5, edgecolor='none'))

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)

# Create figure with 2 subplots
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# MM vs C
scatter_with_regression(
    axes[0],
    speed_stats['mm_rep_speed_kmh_p85'].values, # independent on x
    speed_stats['c_rep_speed_kmh_p85'].values, # dependedn on y
    color='#3182bd', # same colour as in bar plot
    xlabel='Map-matched 85th percentile speed (km/h)',
    ylabel='Cloaked 85th percentile speed (km/h)',
)

# MM vs F
scatter_with_regression(
    axes[1],
    speed_stats['mm_rep_speed_kmh_p85'].values,
    speed_stats['f_rep_speed_kmh_p85'].values,
    color='#08519c',
    xlabel='Map-matched 85th percentile speed (km/h)',
    ylabel='Filled 85th percentile speed (km/h)',
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/85th_Median_tidSpeedOnEdge_stats_scatter.png", dpi=300, bbox_inches='tight')
plt.show()

#%% same for median speed
# Create figure with 2 subplots
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# MM vs C
scatter_with_regression(
    axes[0],
    speed_stats['mm_rep_speed_kmh_median'].values, # independent on x
    speed_stats['c_rep_speed_kmh_median'].values, # dependedn on y
    color='#3182bd', # same colour as in bar plot
    xlabel='Map-matched median speed (km/h)',
    ylabel='Cloaked median speed (km/h)',
)

# MM vs F
scatter_with_regression(
    axes[1],
    speed_stats['mm_rep_speed_kmh_median'].values,
    speed_stats['c_rep_speed_kmh_median'].values,
    color='#08519c',
    xlabel='Map-matched median speed (km/h)',
    ylabel='Filled median speed (km/h)',
)

plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Median_Median_tidSpeedOnEdge_stats_scatter.png", dpi=300, bbox_inches='tight')
plt.show()


#%%
prop_filled_higher = (diff_filled_orig > 0).mean()
prop_equal = (diff_filled_orig == 0).mean()
prop_lower = (diff_filled_orig < 0).mean()

print(f"Filled > Original: {prop_filled_higher*100:.1f}%")
print(f"Filled = Original: {prop_equal*100:.1f}%")
print(f"Filled < Original: {prop_lower*100:.1f}%")

# Paired differences
diff_filled_orig = (
    speed_stats["f_rep_speed_kmh_median"]
    - speed_stats["mm_rep_speed_kmh_median"]
)

median_diff = diff_filled_orig.median()
print("Median of paired differences (Filled - Original):", median_diff)



#%% want some stats on all road segments before clipping down 
# add maxspeed data
nz_roads = gpd.read_file(r'd:\paper2\Data\extraData\Geofabrik\new-zealand-latest-free.shp\gis_osm_roads_free_1.shp')

# only keep columns of interes: osm_id and maxspeed
nz_roads = nz_roads[["osm_id", "maxspeed"]].copy()
nz_roads["osmid_final"] = nz_roads.pop("osm_id").astype("int64")
print(nz_roads.dtypes)
nz_roads.head()






#%% add max speed to speed stats
speed_stats = speed_stats.merge(nz_roads, on="osmid_final", how='left')
speed_stats


#%% Classify speeding incidents
#%% speeding incidents = 3km/h over speed limit
import numpy as np

cols_to_check = {
    "mm_rep_speed_kmh_median": "mm_median",
    "mm_rep_speed_kmh_p85": "mm_p85",
    "c_rep_speed_kmh_median": "c_median",
    "c_rep_speed_kmh_p85": "c_p85",
    "f_rep_speed_kmh_median": "f_median",
    "f_rep_speed_kmh_p85": "f_p85",
}

for col, label in cols_to_check.items():
    new_col_name = f"{label}_over_maxspeed"
    speed_stats[new_col_name] = speed_stats[col] >= speed_stats["maxspeed"] + 3


speed_stats.head()

#%% look at road segments with speeding incidents
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

cols = [
    "mm_median_over_maxspeed",
    "mm_p85_over_maxspeed",
    "c_median_over_maxspeed",
    "c_p85_over_maxspeed",
    "f_median_over_maxspeed",
    "f_p85_over_maxspeed",
]

# Proportion of True
prop = speed_stats[cols].mean()

df = prop.reset_index()
df.columns = ["metric", "value"]

# Parse method + statistic
df["method"] = df["metric"].str.extract(r"^(mm|c|f)")
df["stat"] = df["metric"].str.extract(r"(median|p85)")

method_map = {
    "mm": "Map-matched",
    "c": "Cloaked",
    "f": "Filled"
}

df["method"] = df["method"].map(method_map)

#%%bar_order = ["Map-matched", "Cloaked", "Filled"]
colors = ['#6baed6', '#3182bd', '#08519c']

stats = ["median", "p85"]
x = np.arange(len(stats))
width = 0.25

plt.figure(figsize=(8, 5))

for i, method in enumerate(bar_order):
    vals = (
        df[df["method"] == method]
        .set_index("stat")
        .loc[stats, "value"]
    )
    bars = plt.bar(
        x + i * width,
        vals,
        width,
        label=method,
        color=colors[i]
    )
    
    # Add labels
    for bar in bars:
        height = bar.get_height()
        plt.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{height:.0%}",
            ha="center",
            va="bottom",
            fontsize=9
        )

plt.xticks(x + width, ["Median speed (km/h)", "85th percentile speed (km/h)"])
plt.ylabel("Proportion of road segments over speed limit")
plt.legend(title="Trajectory release")
plt.tight_layout()
plt.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/Average_Median_tidSpeedOnEdge_SpeedingIncident.png", dpi=300, bbox_inches='tight')

plt.show()


#%% look at change in speeding incidents

# Define corresponding choices
choices = ["no change", "false positive", "false negative"]

# Define conditions
conditions_cloaked_median = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_median_over_maxspeed"] == True) & (speed_stats["c_median_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["c_median_over_maxspeed"] == True) & (speed_stats["mm_median_over_maxspeed"] == False),
    (speed_stats["c_median_over_maxspeed"] == False) & (speed_stats["mm_median_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_cloaked"] = np.select(conditions_cloaked_median, choices, default="other")


# Define conditions
conditions_filled_median = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_median_over_maxspeed"] == True) & (speed_stats["f_median_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["f_median_over_maxspeed"] == True) & (speed_stats["mm_median_over_maxspeed"] == False),
    (speed_stats["f_median_over_maxspeed"] == False) & (speed_stats["mm_median_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_filled"] = np.select(conditions_filled_median, choices, default="other")



# Define conditions
conditions_cloaked_85 = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_p85_over_maxspeed"] == True) & (speed_stats["c_median_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["c_p85_over_maxspeed"] == True) & (speed_stats["c_p85_over_maxspeed"] == False),
    (speed_stats["c_p85_over_maxspeed"] == False) & (speed_stats["c_p85_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_cloaked"] = np.select(conditions_cloaked_85, choices, default="other")


# Define conditions
conditions_filled_85 = [
    #all_roads_akl_speeds["85th_percentile_over_max_mm"] == all_roads_akl_speeds["85th_percentile_over_max_c"],  # same
    (speed_stats["mm_p85_over_maxspeed"] == True) & (speed_stats["f_p85_over_maxspeed"] == True),  # speeding before and after
    (speed_stats["f_p85_over_maxspeed"] == True) & (speed_stats["mm_p85_over_maxspeed"] == False),
    (speed_stats["f_p85_over_maxspeed"] == False) & (speed_stats["mm_p85_over_maxspeed"] == True)
]
# Create new column
speed_stats["incident_change_median_filled"] = np.select(conditions_filled_85, choices, default="other")

speed_stats.head()









#%% calcualte difference in speed on road segment
import numpy as np

# Define the sets of columns to process
column_groups = [
    ("mm_rep_speed_kmh_median", "c_rep_speed_kmh_median", "f_rep_speed_kmh_median"),
    ("mm_rep_speed_kmh_p15", "c_rep_speed_kmh_p15", "f_rep_speed_kmh_p15"),
    ("mm_rep_speed_kmh_p85", "c_rep_speed_kmh_p85", "f_rep_speed_kmh_p85"),
    ("mm_rep_speed_kmh_std", "c_rep_speed_kmh_std", "f_rep_speed_kmh_std")
]

for mm_col, c_col, f_col in column_groups:
    # Absolute difference (km/h)
    speed_stats[f"diff_{mm_col}_to_c_kmh"] = speed_stats[c_col] - speed_stats[mm_col]
    speed_stats[f"diff_{mm_col}_to_f_kmh"] = speed_stats[f_col] - speed_stats[mm_col]

    # Percentage difference
    speed_stats[f"diff_{mm_col}_to_c_pct"] = (speed_stats[c_col] - speed_stats[mm_col]) / speed_stats[mm_col] * 100
    speed_stats[f"diff_{mm_col}_to_f_pct"] = (speed_stats[f_col] - speed_stats[mm_col]) / speed_stats[mm_col] * 100

    # Mapping for visualization: handle mm=0 & inf
    speed_stats[f"diff_{mm_col}_to_c_pct_mapping"] = np.where(
        (speed_stats[mm_col] == 0) & (speed_stats[f"diff_{mm_col}_to_c_kmh"] == 0),
        0,  # special case: mm=0 and no change → 0%
        np.where(
            np.isinf(speed_stats[f"diff_{mm_col}_to_c_pct"]),
            999,  # inf → 999
            speed_stats[f"diff_{mm_col}_to_c_pct"]
        )
    )

    speed_stats[f"diff_{mm_col}_to_f_pct_mapping"] = np.where(
        (speed_stats[mm_col] == 0) & (speed_stats[f"diff_{mm_col}_to_f_kmh"] == 0),
        0,  # special case: mm=0 and no change → 0%
        np.where(
            np.isinf(speed_stats[f"diff_{mm_col}_to_f_pct"]),
            999,  # inf → 999
            speed_stats[f"diff_{mm_col}_to_f_pct"]
        )
    )


# check if cleaning worked - worked
#print(np.isinf(speed_stats["diff_mm_to_f_pct_mapping"]).any())
#speed_stats[(speed_stats["mm_rep_speed_kmh_median"] == 0) & (speed_stats["diff_mm_to_f_kmh"] == 0)]

# should be able to map these based on classifications in notes
# must add geometries first

speed_stats.head()

#%% EXPORT THIS DF
speed_stats.to_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/FINAL_speed_stats_basedOnTidMedianOnEdge.parquet')
#%%
import geopandas as gpd
import pandas as pd
speed_stats = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/FINAL_speed_stats_basedOnTidMedianOnEdge.parquet')

#%% changes in speeding incidents
speed_stats[['mm_median_over_maxspeed', 'c_median_over_maxspeed', 'f_median_over_maxspeed', 
            'mm_p85_over_maxspeed', 'c_p85_over_maxspeed', 'f_p85_over_maxspeed']].head()

#%%
from scipy.stats import friedmanchisquare

cols_median = ["mm_median_over_maxspeed", "c_median_over_maxspeed", "f_median_over_maxspeed"]

stat, p = friedmanchisquare(
    speed_stats[cols_median[0]].astype(int),
    speed_stats[cols_median[1]].astype(int),
    speed_stats[cols_median[2]].astype(int)
)

print("Median over max - Friedman stat:", stat, "p-value:", p)

#%%
cols_p85 = ["mm_p85_over_maxspeed", "c_p85_over_maxspeed", "f_p85_over_maxspeed"]

stat_p85, p_p85 = friedmanchisquare(
    speed_stats[cols_p85[0]].astype(int),
    speed_stats[cols_p85[1]].astype(int),
    speed_stats[cols_p85[2]].astype(int)
)

print("85th percentile over max - Friedman stat:", stat_p85, "p-value:", p_p85)


#%% 
from scipy.stats import wilcoxon

# Median over max
pairs_median = [("Original","Cloaked"), ("Original","Filled"), ("Cloaked","Filled")]
cols_median_pairs = [("mm_median_over_maxspeed","c_median_over_maxspeed"),
                     ("mm_median_over_maxspeed","f_median_over_maxspeed"),
                     ("c_median_over_maxspeed","f_median_over_maxspeed")]

for (a,b), (col1,col2) in zip(pairs_median, cols_median_pairs):
    stat, p = wilcoxon(speed_stats[col1].astype(int), speed_stats[col2].astype(int))
    print(f"{a} vs {b} - Wilcoxon stat: {stat}, p-value: {p}")


cols_p85_pairs = [("mm_p85_over_maxspeed","c_p85_over_maxspeed"),
                  ("mm_p85_over_maxspeed","f_p85_over_maxspeed"),
                  ("c_p85_over_maxspeed","f_p85_over_maxspeed")]

for (a,b), (col1,col2) in zip(pairs_median, cols_p85_pairs):
    stat, p = wilcoxon(speed_stats[col1].astype(int), speed_stats[col2].astype(int))
    print(f"{a} vs {b} (p85) - Wilcoxon stat: {stat}, p-value: {p}")






#%% look at speed data on different map scales:
import geopandas as gpd
import pandas as pd
speed_stats = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge/FINAL_speed_stats_basedOnTidMedianOnEdge.parquet')

#%% only look at data within the Auckland isthimus - for maps
# add counts to road geometry
# (1)
# (2) osm_roads_akl = gpd.read_file(r'e:\paper2\Data\Geometries\Geofabrik_roads_AklCouncilBoundary.gpkg')
# (3) isthmus only for maps - clipped in Qgis
osm_roads_isthmus = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_isthmus["osm_id"] = osm_roads_isthmus["osm_id"].astype("int64")
osm_roads_isthmus.to_crs(2193, inplace=True) 

speed_stats.rename(columns={"osmid_final": "osm_id"}, inplace=True)
all_roads_isthmus_speeds = osm_roads_isthmus.merge(speed_stats, on='osm_id', how="left")
all_roads_isthmus_speeds.head() 


#%% Mapping speeds and speeding incidents
all_roads_isthmus_speeds.columns

#%% first map: CHANGE IN SPEED ON ROAD SEGMENTS in PER CENT

from Functions_evaluation_maps import plot_speedchange_maps
#import importlib
#importlib.reload(plot_speedchange_maps)

# map on the left: map-matched median speed 
# map in the middle: cloaked vs map-matched
# map on the right: filled vs map-matched

# (a) change in median speed
#mm_rep_speed_kmh_median
#diff_mm_rep_speed_kmh_median_to_c_pct_mapping
#diff_mm_rep_speed_kmh_median_to_f_pct_mapping

plot_speedchange_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_median",
    bl_col="diff_mm_rep_speed_kmh_median_to_c_pct_mapping",
    br_col="diff_mm_rep_speed_kmh_median_to_f_pct_mapping",
    statspeed = "median"#,
    #bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    #save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    #no_change_color="red"
)


#%% (b) change in 85th percentile speed
#mm_rep_speed_kmh_p85
#diff_mm_rep_speed_kmh_p85_to_c_pct_mapping
#diff_mm_rep_speed_kmh_p85_to_f_pct_mapping


plot_speedchange_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_p85",
    bl_col="diff_mm_rep_speed_kmh_p85_to_c_pct_mapping",
    br_col="diff_mm_rep_speed_kmh_p85_to_f_pct_mapping",
    statspeed = "85th percentile"#,
    #bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    #save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    #no_change_color="red"
)



#%% (c) change in 15th percentile speed
#mm_rep_speed_kmh_p15
#diff_mm_rep_speed_kmh_p15_to_c_pct_mapping
#diff_mm_rep_speed_kmh_p15_to_f_pct_mapping

plot_speedchange_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_p15",
    bl_col="diff_mm_rep_speed_kmh_p15_to_c_pct_mapping",
    br_col="diff_mm_rep_speed_kmh_p15_to_f_pct_mapping",
    statspeed = "15th percentile",
    #bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    #save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    no_change_color="red"
)



#%% change in km/h
import importlib
importlib.reload(plot_speedchange_maps)

#%% explore data
print(all_roads_isthmus_speeds.diff_mm_rep_speed_kmh_median_to_c_kmh.min())
print(all_roads_isthmus_speeds.diff_mm_rep_speed_kmh_median_to_c_kmh.max())

print(all_roads_isthmus_speeds.diff_mm_rep_speed_kmh_median_to_f_kmh.min())
print(all_roads_isthmus_speeds.diff_mm_rep_speed_kmh_median_to_f_kmh.max())

# look at nan rows
all_roads_isthmus_speeds[all_roads_isthmus_speeds["diff_mm_rep_speed_kmh_median_to_c_kmh"].isna()][["mm_rep_speed_kmh_median", "c_rep_speed_kmh_median", "diff_mm_rep_speed_kmh_median_to_c_kmh"]]
# both mm and cloaked are nan, so difference is nan = no Data
# mm can have value, but c does not
#%% what about the filled ones
all_roads_isthmus_speeds[all_roads_isthmus_speeds["diff_mm_rep_speed_kmh_median_to_f_kmh"].isna()][["mm_rep_speed_kmh_median", "f_rep_speed_kmh_median", "diff_mm_rep_speed_kmh_median_to_f_kmh"]]
# mm is nan, f can be nan but not always
# or mm has value but f has not

# decided to drop na changes, shown as no data on map

#%%
manual_breaks_percentiles = {
    "bins": [-np.inf, -50, -33, -15, 0, 0.00001, 15, 33, 50, np.inf],
    "labels": [
        ">-50", 
        ">-50 to -33", 
        ">-33 to -15", 
        ">-15 to 0", 
        "no change", 
        "0 to 15", 
        ">15 to 33", 
        ">33 to 50", 
        ">50 "
    ],
    "colors": [
        "#8c510a",  # <-50
        "#bf812d",  # -50 to -33
        "#dfc27d",  # -33 to -15
        "#f6e8c3",  # -15 to 0
        "#f5f5f5",  # 0
        "#c7eae5",  # 0 to 15
        "#80cdc1",  # 15 to 33
        "#35978f",  # 33 to 50
        "#01665e"   # >50
    ]
}
 
manual_breaks_breakingimpact = {
    "bins": [-np.inf, -30, -20, -10, 0, 0.00001, 10, 20, 30, np.inf],
    "labels": [
        "< -30",          # (-inf, -30]
        "-30 to <-20",    # (-30, -20]
        "-20 to <-10",    # (-20, -10]
        "-10 to < 0",      # (-10, 0]
        "no change",       # (0, 0.00001] (tiny bin for exactly 0)
        "> 0 to 10",       # (0.00001, 10]
        "> 10 to 20",      # (10, 20]
        "> 20 to 30",      # (20, 30]
        "> 30"             # (30, inf)
    ],
    "colors": [
        "#8c510a",  
        "#bf812d",  
        "#dfc27d",  
        "#f6e8c3",  
        "#f5f5f5",  
        "#c7eae5",  
        "#80cdc1",  
        "#35978f",  
        "#01665e"   
    ]
}


manual_breaks_std = {
    "bins": [-np.inf, -99, -66, -33, 0, 0.00001, 33, 66, 99, np.inf],
    "labels": [
        "<= -99",         # anything <= -99
        ">-99 to -66",     # >-99 up to -66
        ">-66 to -33",     # >-66 up to -33
        ">-33 to 0",       # >-33 up to 0
        "0",              # exactly 0 (no change)
        ">0 to 33",        # >0 up to 33
        ">33 to 66",       # >33 up to 66
        ">66 to 99",       # >66 up to 99
        "> 99"            # anything >99
    ],
    "colors": [
        "#8c510a",
        "#bf812d",
        "#dfc27d",
        "#f6e8c3",
        "#f5f5f5",
        "#c7eae5",
        "#80cdc1",
        "#35978f",
        "#01665e"
    ]
}



# median
#m_rep_speed_kmh_median
#diff_mm_rep_speed_kmh_median_to_c_kmh
#diff_mm_rep_speed_kmh_median_to_f_kmh

# 85th percentile
#mm_rep_speed_kmh_p85
#diff_mm_rep_speed_kmh_p85_to_c_kmh
#diff_mm_rep_speed_kmh_p85_to_f_kmh
# 15th percentile

# manual_breaks_std
# manual_breaks_breakingimpact
# manual_breaks_percentiles


#%% original figure design
import importlib
import Functions_evaluation_maps as evmaps

importlib.reload(evmaps)

evmaps.plot_speedchangeKmh_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_p85",
    bl_col="diff_mm_rep_speed_kmh_p85_to_c_kmh",
    br_col="diff_mm_rep_speed_kmh_p85_to_f_kmh",
    statspeed = "85th percentile",
    #classification_method="quantiles", # "manual", "quantiles", "naturalbreaks"
    bl_manual=manual_breaks_breakingimpact,
    br_manual=manual_breaks_breakingimpact,
    bottom_legend_title="Change (km/h) in speed compared to map-matched trajectories",
    save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    #no_change_color="red"
)

#%% for median speed
evmaps.plot_speedchangeKmh_maps(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_median",
    bl_col="diff_mm_rep_speed_kmh_median_to_c_kmh",
    br_col="diff_mm_rep_speed_kmh_median_to_f_kmh",
    statspeed = "Median",
    #classification_method="quantiles", # "manual", "quantiles", "naturalbreaks"
    bl_manual=manual_breaks_breakingimpact,
    br_manual=manual_breaks_breakingimpact,
    bottom_legend_title="Change (km/h) in speed compared to map-matched trajectories",
    save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\MedianSpeed_Changes.png"
    #no_change_color="red"
)



#%%
#%%
import importlib
import Functions_evaluation_maps as evmaps

importlib.reload(evmaps)

evmaps.plot_speedchangeKmh_3maps_testing(
    gdf=all_roads_isthmus_speeds,
    top_col="mm_rep_speed_kmh_p85",
    bl_col="diff_mm_rep_speed_kmh_p85_to_c_kmh",
    br_col="diff_mm_rep_speed_kmh_p85_to_f_kmh",
    statspeed = "85th percentile",
    #classification_method="quantiles", # "manual", "quantiles", "naturalbreaks"
    bl_manual=manual_breaks_breakingimpact,
    br_manual=manual_breaks_breakingimpact,
    bottom_legend_title="Change (km/h) in speed\ncompared to map-matched\ntrajectories",
    #save_path=r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\p85thSpeed_Changes.png"
    #no_change_color="red"
)

#%% 
# diff_mm_rep_speed_kmh_p85_to_c_kmh_class and diff_mm_rep_speed_kmh_p85_to_f_kmh_class were created in the function!

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches

# -------------------------
# Figure layout: 1 row, 5 columns
# -------------------------
fig = plt.figure(figsize=(20, 6))
gs = gridspec.GridSpec(1, 5, width_ratios=[0.3, 1, 1, 1, 0.3], wspace=0.05)

# -------------------------
# Legend 1 (far left)
# -------------------------
ax_leg1 = fig.add_subplot(gs[0, 0])
ax_leg1.axis('off')
handles1 = [mpatches.Patch(color=speed_colors[label], label=label) for label in speed_labels]
ax_leg1.legend(
    handles=handles1,
    loc='center',
    ncol=1,
    title="85th percentile\nspeed (km/h)",
    frameon=False,
    fontsize=24
)

# -------------------------
# Map 1
# -------------------------
ax1 = fig.add_subplot(gs[0, 1])
ax1.set_title("(A) 85th percentile map-matched speed")
for label in speed_labels:
    subset = gdf[gdf["speed_class"] == label]
    subset.plot(ax=ax1, color=speed_colors[label], linewidth=2)
ax1.set_axis_off()

# -------------------------
# Map 2
# -------------------------
ax2 = fig.add_subplot(gs[0, 2])
ax2.set_title("(B) After cloaking")
for label in manual_breaks_breakingimpact["labels"]:
    subset = gdf[gdf["diff_mm_rep_speed_kmh_p85_to_c_kmh_class"] == label]
    subset.plot(ax=ax2, color=impact_colors[label], linewidth=2)
ax2.set_axis_off()

# -------------------------
# Map 3
# -------------------------
ax3 = fig.add_subplot(gs[0, 3])
ax3.set_title("(C) After filling cloaking gaps")
for label in manual_breaks_breakingimpact["labels"]:
    subset = gdf[gdf["diff_mm_rep_speed_kmh_p85_to_f_kmh_class"] == label]
    subset.plot(ax=ax3, color=impact_colors[label], linewidth=2)
ax3.set_axis_off()

# -------------------------
# Legend 2 (far right)
# -------------------------
ax_leg2 = fig.add_subplot(gs[0, 4])
ax_leg2.axis('off')
handles2 = [mpatches.Patch(color=impact_colors[label], label=label) for label in manual_breaks_breakingimpact["labels"]]
ax_leg2.legend(
    handles=handles2,
    loc='center',
    ncol=1,
    title="Change (km/h) in speed\ncompared to map-matched\ntrajectories",
    frameon=False,
    fontsize=24
)

plt.show()



# %% FINAL THREE MAPS IN ONE ROW - 85th percentile speed
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches

# -------------------------
# figure layout: 1 row, 5 columns
# -------------------------
fig = plt.figure(figsize=(30, 10))  # bigger figure to accommodate large fonts
gs = gridspec.GridSpec(1, 5, width_ratios=[0.35, 1, 1, 1, 0.35], wspace=0.08)

# -------------------------
# Legend 1 (far left)
# -------------------------
#ax_leg1 = fig.add_subplot(gs[0, 0])
#ax_leg1.axis('off')
#handles1 = [mpatches.Patch(color=speed_colors[label], label=label) for label in speed_labels]
#ax_leg1.legend(
#    handles=handles1,
#    loc='center',
#    ncol=1,
#    title="85th percentile\nspeed (km/h)",
#    frameon=False,
#    fontsize=24,
#    title_fontsize=24 
#)
# Footnotes mapping
footnotes = {
    ">20 to 30": "*",  
    ">30 to 50": "**",  
    ">50 to 70": "***",  
    ">110": "****"
}

# Create legend labels with asterisks
legend_labels = [f"{label} {footnotes[label]}" if label in footnotes else label for label in speed_labels]

# Create handles
handles1 = [mpatches.Patch(color=speed_colors[label], label=l) for label, l in zip(speed_labels, legend_labels)]

# Plot legend
ax_leg1 = fig.add_subplot(gs[0, 0])
ax_leg1.axis('off')
leg1 = ax_leg1.legend(
    handles=handles1,
    loc='center',
    ncol=1,
    title="85th percentile\nspeed (km/h)",
    frameon=False,
    fontsize=28,
    title_fontsize=24
)
leg1.get_title().set_ha('left')  # left-align title

# Footnote text
footnote_text = (
    "* 90% survival chance at 30 km/h; "
    "** 20% survival chance at 50 km/h; "
    "*** 0% survival chance at 60 km/h; "
    "**** over the legal speed limit"
)

# Place footnote just below legend
ax_leg1.text(
    -0.5,        # x = left edge
    0.1,          # y = slightly above bottom of axes (closer to legend)
    footnote_text,
    fontsize=22,
    va='top',      # top of text aligns with y
    ha='left',
    wrap=True,
    transform=ax_leg1.transAxes
)

# -------------------------
# Map 1
# -------------------------
ax1 = fig.add_subplot(gs[0, 1])
ax1.set_title("(A) 85th percentile\nmap-matched speed", fontsize=28)
for label in speed_labels:
    subset = gdf[gdf["speed_class"] == label]
    subset.plot(ax=ax1, color=speed_colors[label], linewidth=2)
ax1.set_axis_off()

# -------------------------
# Map 2
# -------------------------
ax2 = fig.add_subplot(gs[0, 2])
ax2.set_title("(B) After cloaking\n", fontsize=28)
for label in manual_breaks_breakingimpact["labels"]:
    subset = gdf[gdf["diff_mm_rep_speed_kmh_p85_to_c_kmh_class"] == label]
    subset.plot(ax=ax2, color=impact_colors[label], linewidth=2)
ax2.set_axis_off()

# -------------------------
# Map 3
# -------------------------
ax3 = fig.add_subplot(gs[0, 3])
ax3.set_title("(C) After filling\ncloaking gaps", fontsize=28)
for label in manual_breaks_breakingimpact["labels"]:
    subset = gdf[gdf["diff_mm_rep_speed_kmh_p85_to_f_kmh_class"] == label]
    subset.plot(ax=ax3, color=impact_colors[label], linewidth=2)
ax3.set_axis_off()

# -------------------------
# Legend 2 (far right)
# -------------------------
ax_leg2 = fig.add_subplot(gs[0, 4])
ax_leg2.axis('off')
handles2 = [mpatches.Patch(color=impact_colors[label], label=label) for label in manual_breaks_breakingimpact["labels"]]
ax_leg2.legend(
    handles=handles2,
    loc='center',
    ncol=1,
    title="Change (km/h) in speed\ncompared to map-matched\ntrajectories",
    frameon=False,
    fontsize=24,
    title_fontsize=24 
)

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/Changein85thpercentileSpeed.png", dpi=300, bbox_inches='tight') 

plt.show()





#%% do the same for median speeds
# Create classes from numeric differences
gdf["diff_mm_rep_speed_kmh_median_to_c_kmh_class"] = pd.cut(
    gdf["diff_mm_rep_speed_kmh_median_to_c_kmh"],   # numeric column of differences
    bins=manual_breaks_breakingimpact["bins"],   # numeric bin edges
    labels=manual_breaks_breakingimpact["labels"]  # categorical labels
)

gdf["diff_mm_rep_speed_kmh_median_to_f_kmh_class"] = pd.cut(
    gdf["diff_mm_rep_speed_kmh_median_to_f_kmh"],   # numeric column of differences
    bins=manual_breaks_breakingimpact["bins"],   # numeric bin edges
    labels=manual_breaks_breakingimpact["labels"]  # categorical labels
)



# -------------------------
# figure layout: 1 row, 5 columns
# -------------------------
fig = plt.figure(figsize=(30, 10))  # bigger figure to accommodate large fonts
gs = gridspec.GridSpec(1, 5, width_ratios=[0.35, 1, 1, 1, 0.35], wspace=0.08)

# -------------------------
# Legend 1 (far left)
# -------------------------
#ax_leg1 = fig.add_subplot(gs[0, 0])
#ax_leg1.axis('off')
#handles1 = [mpatches.Patch(color=speed_colors[label], label=label) for label in speed_labels]
#ax_leg1.legend(
#    handles=handles1,
#    loc='center',
#    ncol=1,
#    title="85th percentile\nspeed (km/h)",
#    frameon=False,
#    fontsize=24,
#    title_fontsize=24 
#)
# Footnotes mapping
footnotes = {
    ">20 to 30": "*",  
    ">30 to 50": "**",  
    ">50 to 70": "***",  
    ">110": "****"
}

# Create legend labels with asterisks
legend_labels = [f"{label} {footnotes[label]}" if label in footnotes else label for label in speed_labels]

# Create handles
handles1 = [mpatches.Patch(color=speed_colors[label], label=l) for label, l in zip(speed_labels, legend_labels)]

# Plot legend
ax_leg1 = fig.add_subplot(gs[0, 0])
ax_leg1.axis('off')
leg1 = ax_leg1.legend(
    handles=handles1,
    loc='center',
    ncol=1,
    title="Median speed\n(km/h)",
    frameon=False,
    fontsize=28,
    title_fontsize=24
)
leg1.get_title().set_ha('left')  # left-align title

# Footnote text
footnote_text = (
    "* 90% survival chance at 30 km/h; "
    "** 20% survival chance at 50 km/h; "
    "*** 0% survival chance at 60 km/h; "
    "**** over the legal speed limit"
)

# Place footnote just below legend
ax_leg1.text(
    -0.5,        # x = left edge
    0.1,          # y = slightly above bottom of axes (closer to legend)
    footnote_text,
    fontsize=22,
    va='top',      # top of text aligns with y
    ha='left',
    wrap=True,
    transform=ax_leg1.transAxes
)

# -------------------------
# Map 1
# -------------------------
ax1 = fig.add_subplot(gs[0, 1])
ax1.set_title("(A) Median\nmap-matched speed", fontsize=28)
for label in speed_labels:
    subset = gdf[gdf["speed_class"] == label]
    subset.plot(ax=ax1, color=speed_colors[label], linewidth=2)
ax1.set_axis_off()

# -------------------------
# Map 2
# -------------------------
ax2 = fig.add_subplot(gs[0, 2])
ax2.set_title("(B) After cloaking\n", fontsize=28)
for label in manual_breaks_breakingimpact["labels"]:
    subset = gdf[gdf["diff_mm_rep_speed_kmh_median_to_c_kmh_class"] == label]
    subset.plot(ax=ax2, color=impact_colors[label], linewidth=2)
ax2.set_axis_off()

# -------------------------
# Map 3
# -------------------------
ax3 = fig.add_subplot(gs[0, 3])
ax3.set_title("(C) After filling\ncloaking gaps", fontsize=28)
for label in manual_breaks_breakingimpact["labels"]:
    subset = gdf[gdf["diff_mm_rep_speed_kmh_median_to_f_kmh_class"] == label]
    subset.plot(ax=ax3, color=impact_colors[label], linewidth=2)
ax3.set_axis_off()

# -------------------------
# Legend 2 (far right)
# -------------------------
ax_leg2 = fig.add_subplot(gs[0, 4])
ax_leg2.axis('off')
handles2 = [mpatches.Patch(color=impact_colors[label], label=label) for label in manual_breaks_breakingimpact["labels"]]
ax_leg2.legend(
    handles=handles2,
    loc='center',
    ncol=1,
    title="Change (km/h) in speed\ncompared to map-matched\ntrajectories",
    frameon=False,
    fontsize=24,
    title_fontsize=24 
)

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/ChangeinMedianSpeed.png", dpi=300, bbox_inches='tight') 

plt.show()


#%% then, find road segments within 1km walking distance from schools
# new python files
# SchoolsWalkingCatchment.py
# and SpeedingIncidents_SchoolsWalkingCatchment.py






