#%%
import geopandas as gpd

#gdf = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_mapmatchedOnly.parquet')
#gdf = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_CLOAKED.parquet')
gdf = gpd.read_parquet(r'E:\paper2\Data\shortestpath_output\syntheticTrajPoints/traj_filled_RELEASE.parquet')

# ensure correct CRS
if gdf.crs is None or gdf.crs.to_epsg() != 2193:
    gdf = gdf.to_crs(2193)

print(gdf.crs)  


#%%
import geopandas as gpd
import numpy as np

def get_mcp_95(group):
    # centroid of all points
    centroid = group.geometry.unary_union.centroid

    # distance of each point to centroid
    distances = group.geometry.distance(centroid)

    # 95th percentile distance
    threshold = np.percentile(distances, 95)

    # keep inner 95%
    core_points = group.loc[distances <= threshold]

    # convex hull
    mcp95 = core_points.geometry.unary_union.convex_hull

    return mcp95


#%%
mcp_u = (
    gdf
    .groupby("uid", group_keys=False)
    .apply(get_mcp_95)
)


#%% get area of mcp
mcp_u_gdf = gpd.GeoDataFrame(
    mcp_u,
    geometry=0,
    crs=gdf.crs
).reset_index()


mcp_u_gdf["mcp_area_m2"] = mcp_u_gdf.geometry.area
mcp_u_gdf["mcp_area_km2"] = mcp_u_gdf["mcp_area_m2"] / 1_000_000
mcp_u_gdf.describe()



#%% rename according to trajectory release version
tversion ="filled"

mcp_u_gdf = mcp_u_gdf.rename(columns={
    0: "mcp_geometry",
    "mcp_area_m2": f"mcp_area_m2_{tversion}",
    "mcp_area_km2": f"mcp_area_km2_{tversion}"
})
mcp_u_gdf.head()

#%% write to parquet
mcp_u_gdf.to_parquet(fr"E:\paper2\Figures\MCP/{tversion}_95MCP.parquet")


#%% merge all three mcp trajectory release version
import pandas as pd
from shapely import wkb

mcp_u_mapmatched = pd.read_parquet(r"E:\paper2\Figures\MCP/mapmatched_95MCP.parquet")
mcp_u_cloaked = pd.read_parquet(r"E:\paper2\Figures\MCP/cloaked_95MCP.parquet")
mcp_u_filled = pd.read_parquet(r"E:\paper2\Figures\MCP/filled_95MCP.parquet")

mcp_u_mapmatched["mcp_geometry"] = mcp_u_mapmatched["mcp_geometry"].apply(lambda g: wkb.loads(g) if g is not None else None)
mcp_u_cloaked["mcp_geometry"] = mcp_u_cloaked["mcp_geometry"].apply(lambda g: wkb.loads(g) if g is not None else None)
mcp_u_filled["mcp_geometry"] = mcp_u_filled["mcp_geometry"].apply(lambda g: wkb.loads(g) if g is not None else None)

mcp_u_mapmatched = gpd.GeoDataFrame(mcp_u_mapmatched, geometry="mcp_geometry", crs="EPSG:2193")
mcp_u_cloaked = gpd.GeoDataFrame(mcp_u_cloaked, geometry="mcp_geometry", crs="EPSG:2193")
mcp_u_filled = gpd.GeoDataFrame(mcp_u_filled, geometry="mcp_geometry", crs="EPSG:2193")

#%%
mcp_u_change = mcp_u_mapmatched.merge(mcp_u_cloaked, on='uid', how='left')
mcp_u_change = mcp_u_change.merge(mcp_u_filled, on='uid', how='left')
mcp_u_change.head()
#%%
mcp_u_change.head()

#%% calculate change
base_mcp = mcp_u_change['mcp_area_m2_mapmatched']
mcp_u_change['pct_diff_cloaked_mcp'] = ((mcp_u_change['mcp_area_m2_cloaked'] - base_mcp) / base_mcp) * 100
mcp_u_change['pct_diff_filled_mcp'] = ((mcp_u_change['mcp_area_m2_filled'] - base_mcp) / base_mcp) * 100

mcp_u_change.head(20) # has nan and inf

#%%
mcp_u_change[['pct_diff_cloaked_mcp', 'pct_diff_filled_mcp']].describe()
#%% write to parquet
mcp_u_change.to_parquet(r'E:\paper2\Figures\MCP/MCP_change.parquet')

#%% visualise as boxplot
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

# apply ggplot style
plt.style.use('ggplot')

#%%
# Melted DataFrame
mcp_u_change_melt = mcp_u_change.melt(
    value_vars=['pct_diff_cloaked_mcp', 'pct_diff_filled_mcp'],
    var_name='type',
    value_name='dlength_value'
)

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(
    x='type',
    y='dlength_value',
    data=mcp_u_change_melt,
    palette='Set2',
    showfliers=False
)

# Get box positions (0,1,...)
xticks = ax.get_xticks()
columns = ['pct_diff_cloaked_mcp', 'pct_diff_filled_mcp']

for i, col in enumerate(columns):
    # Get finite values for this column
    values = mcp_u_change[col][np.isfinite(mcp_u_change[col])]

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
ax.set_title('95% MCP (by user)', fontsize=12)
ax.set_ylabel('Change in 95%MCP (%)', fontsize=10)
ax.set_xlabel('Trajectory release version')

# Custom x-tick labels
ax.set_xticklabels([
    'Cloaked\n2 significant locations, 100 to 150m',
    'Filled'
])

plt.savefig(r"E:\paper2\Figures/MCP_boxplot.png", dpi=300, bbox_inches='tight')

plt.show()
