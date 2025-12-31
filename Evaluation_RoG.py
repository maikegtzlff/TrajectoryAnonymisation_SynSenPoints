# #%%(i)    Change in RoG and MCP (by user)
# skmob cannot handle parquet/ older versions of packages make VS code crash when creating tdf

#%% load libraries and data
import geopandas as gpd

gdf = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_mapmatchedOnly.parquet')
#gdf = gpd.read_parquet(r'E:\paper2\Data\trajectories/traj_cloaked_anotated_mapmatched_attributes_updatedMMsuccess_CLOAKED.parquet')
#gdf = gpd.read_parquet(r'E:\paper2\Data\shortestpath_output\syntheticTrajPoints/traj_filled_RELEASE.parquet')

# ensure correct CRS
if gdf.crs is None or gdf.crs.to_epsg() != 4326:
    gdf = gdf.to_crs(4326)

print(gdf.crs)                 

# get lat and lng columns for skmob
gdf["lng_4326_mapmatched"] = gdf.geometry.x
gdf["lat_4326_mapmatched"] = gdf.geometry.y


#%% timestamp as datetime
import pandas as pd

gdf["unix_timestamp"] = pd.to_datetime(gdf["unix_timestamp"], utc=True)
gdf = gdf.sort_values(["uid", "unix_timestamp"])



#%% rename geometry column
gdf = gdf.drop(columns=["geometry"])

gdf = gdf.rename(columns={"match_geometry": "geometry"})
gdf = gdf.set_geometry("geometry")
print(gdf.geometry)
print(gdf.crs)

#%% keep only what skmob needs
gdf = gdf[["uid", "unix_timestamp", "geometry", "lat_4326_mapmatched", "lng_4326_mapmatched"]].copy()
gdf.head()



#%% split trajectory sample for lower RAM usage during RoG calculation
import geopandas as gpd
import pandas as pd
from pathlib import Path

def split_to_gpkg(
    gdf,
    out_dir,
    uid_col="uid",
    max_rows=1_250_000,
    layer="points"
):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    chunks = []
    n_rows = 0
    part = 0

    for uid, grp in gdf.groupby(uid_col, sort=False):
        size = len(grp)

        if n_rows + size > max_rows and n_rows > 0:
            out = out_dir / f"traj_{part:02d}.gpkg"
            gpd.GeoDataFrame(
                pd.concat(chunks, ignore_index=True),
                crs=gdf.crs
            ).to_file(out, layer=layer, driver="GPKG")

            print(f"Wrote {out.name} – {n_rows:,} rows")
            part += 1
            chunks = []
            n_rows = 0

        chunks.append(grp)
        n_rows += size

    if chunks:
        out = out_dir / f"traj_{part:02d}.gpkg"
        gpd.GeoDataFrame(
            pd.concat(chunks, ignore_index=True),
            crs=gdf.crs
        ).to_file(out, layer=layer, driver="GPKG")

        print(f"Wrote {out.name} – {n_rows:,} rows")
#%%
%%time
#split_to_gpkg(gdf, r"E:\paper2\Data\RadiusOfGyration_splits/cloaked")
#split_to_gpkg(gdf, r"E:\paper2\Data\RadiusOfGyration_splits/filled")
split_to_gpkg(gdf, r"E:\paper2\Data\RadiusOfGyration_splits/mapmatched")





#%% calculate RoG
import geopandas as gpd
import pandas as pd 

from pathlib import Path

from skmob import TrajDataFrame
from skmob.measures.individual import radius_of_gyration

import gc
#%%
# input 
folders = [r"E:\paper2\Data\RadiusOfGyration_splits\cloaked", 
           r"E:\paper2\Data\RadiusOfGyration_splits\filled", 
           r"E:\paper2\Data\RadiusOfGyration_splits\mapmatched"]  


for folder in folders:
    folder_path = Path(folder)
    out_file = folder_path / "rog_results.csv"  # output CSV per folder

    # remove existing file if present
    if out_file.exists():
        out_file.unlink()

    for gpkg_file in sorted(folder_path.glob("*.gpkg")):
        print(f"Processing {gpkg_file.name} ...")

        # read GeoPackage
        gdf = gpd.read_file(gpkg_file)

        # create TrajectoryDataFrame
        tdf = TrajDataFrame(
            gdf,
            user_id="uid",           
            latitude="lat_4326_mapmatched",   
            longitude="lng_4326_mapmatched",  
            datetime="unix_timestamp"     
        )

        # calculate RoG
        rog = radius_of_gyration(tdf)

        # append results to CSV
        if not out_file.exists():
            rog.to_csv(out_file, index=False)  # first write with header
        else:
            rog.to_csv(out_file, index=False, mode="a", header=False)  # append

        # free memory
        del gdf, tdf, rog
        gc.collect()

# ran in under 10 minutes...

#%%
rog_mapmatched = pd.read_csv(r"E:\paper2\Data\RadiusOfGyration_splits\mapmatched/rog_results.csv")
rog_cloaked = pd.read_csv(r"E:\paper2\Data\RadiusOfGyration_splits\cloaked/rog_results.csv")
rog_filled = pd.read_csv(r"E:\paper2\Data\RadiusOfGyration_splits\filled/rog_results.csv")

#%%
print(rog_mapmatched.uid.nunique()) # 97 users, none lost, for all
print(rog_cloaked.uid.nunique())
print(rog_filled.uid.nunique())

#%% rename radius of gyration column
rog_mapmatched = rog_mapmatched.rename(columns={"radius_of_gyration": "rog_mapmatched"})
rog_cloaked = rog_cloaked.rename(columns={"radius_of_gyration": "rog_cloaked"})
rog_filled = rog_filled.rename(columns={"radius_of_gyration": "rog_filled"})

#%% merge to one df to calculate diff
rog_all = rog_mapmatched.merge(rog_cloaked, on='uid', how='left')
rog_all = rog_all.merge(rog_filled, on='uid', how='left')
rog_all.head()

#%% calculate differences
base_rog = rog_all['rog_mapmatched']
rog_all['pct_diff_cloaked_rog'] = ((rog_all['rog_cloaked'] - base_rog) / base_rog) * 100
rog_all['pct_diff_filled_rog'] = ((rog_all['rog_filled'] - base_rog) / base_rog) * 100

rog_all.head(20) # has nan and inf
#%% save as csv
rog_all.to_csv(r"E:\paper2\Data\RadiusOfGyration_splits\rog.csv", index=False)

#%% are cloaked and filled

#%% now visualise as boxplot 
# back in trajectories enviroment to not mess up skmob
import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

rog_all = pd.read_csv(r"E:\paper2\Data\RadiusOfGyration_splits\rog.csv")

#%%
# apply ggplot style
plt.style.use('ggplot')

# Melted DataFrame
rog_all_melt = rog_all.melt(
    value_vars=['pct_diff_cloaked_rog', 'pct_diff_filled_rog'],
    var_name='type',
    value_name='dlength_value'
)

fig, ax = plt.subplots(figsize=(6, 4))
sns.boxplot(
    x='type',
    y='dlength_value',
    data=rog_all_melt,
    palette='Set2',
    showfliers=False
)

# Get box positions (0,1,...)
xticks = ax.get_xticks()
columns = ['pct_diff_cloaked_rog', 'pct_diff_filled_rog']

for i, col in enumerate(columns):
    # Get finite values for this column
    values = rog_all[col][np.isfinite(rog_all[col])]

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
ax.set_title('Radius of Gyration (by user)', fontsize=12)
ax.set_ylabel('Change in RoG (%)', fontsize=10)
ax.set_xlabel('Trajectory release version')

# Custom x-tick labels
ax.set_xticklabels([
    'Cloaked\n2 significant locations, 100 to 150m',
    'Filled'
])

plt.savefig(r"E:\paper2\Figures/Ro_boxplot.png", dpi=300, bbox_inches='tight')

plt.show()
