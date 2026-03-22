

#%% generate data
#t_segments_lines
#rank_clustered_stppts_red_3

t_segments_lines['id_day'] = t_segments_lines['tid'].str.extract(r'(^[^_]*_mgat)')
traj_3 = t_segments_lines[t_segments_lines['id_day'].isin(rank_clustered_stppts_red_3.traj_id.unique())].copy()
traj_3 = traj_3.to_crs(3857)

gdf_mcp = rank_clustered_stppts_red_3.copy()
centroid_point = centroid_geom.values[0]

gdf_mcp["dist"] = gdf_mcp.geometry.distance(centroid_point)
gdf_mcp_sorted = gdf_mcp.sort_values("dist")

n_keep = int(np.ceil(0.95 * len(gdf_mcp_sorted)))
subset = gdf_mcp_sorted.iloc[:n_keep]

mcp_geom = MultiPoint(list(subset.geometry)).convex_hull
mcp_gdf = gpd.GeoDataFrame(geometry=[mcp_geom], crs=rank_clustered_stppts_red_3.crs)


mcp_centroid_point = mcp_geom.centroid

minx, miny, maxx, maxy = mcp_geom.bounds
width = maxx - minx
height = maxy - miny

max_radius = min(width, height) * 0.5

displaced_centroids = []

for _ in range(10):
    radius = random.uniform(0, max_radius)
    angle = random.uniform(0, 2*np.pi)

    dx = radius * np.cos(angle)
    dy = radius * np.sin(angle)

    displaced_centroids.append(
        Point(mcp_centroid_point.x + dx, mcp_centroid_point.y + dy)
    )

displaced_gdf = gpd.GeoDataFrame(geometry=displaced_centroids, crs=rank_clustered_stppts_red_3.crs)



# buffers (200–300m)
buffers = []

for geom in displaced_gdf.geometry:
    radius = random.uniform(200, 300)
    buffers.append(geom.buffer(radius))

buffers_gdf = gpd.GeoDataFrame(geometry=buffers, crs=displaced_gdf.crs)

# ensure CRS consistency
traj_3 = traj_3.to_crs(3857)
buffers_gdf = buffers_gdf.to_crs(3857)
mcp_gdf = mcp_gdf.to_crs(3857)
displaced_gdf = displaced_gdf.to_crs(3857)

# buffer that cuts the trajectories
buffers_hit = buffers_gdf.geometry.sample(1)


traj_cut = traj_3.copy()

# apply difference per geometry
selected_buffer = buffers_hit.geometry.iloc[0]
traj_cut["geometry"] = traj_cut.geometry.apply(
    lambda geom: geom.difference(selected_buffer)
)
# remove empty geometries (fully removed lines)
traj_cut = traj_cut[~traj_cut.is_empty]


#%% export/import data
out_dir = r"\\tsclient\R\paper3\Figures\cloakingFigure\data"
os.makedirs(out_dir, exist_ok=True)

t_segments_lines.to_file(f"{out_dir}/t_segments_lines.gpkg", driver="GPKG")
rank_clustered_stppts_red_3.to_file(f"{out_dir}/rank_clustered_stppts_red_3.gpkg", driver="GPKG")

traj_3.to_file(f"{out_dir}/traj_3.gpkg", driver="GPKG")
gdf_mcp.to_file(f"{out_dir}/gdf_mcp.gpkg", driver="GPKG")
gdf_mcp_sorted.to_file(f"{out_dir}/gdf_mcp_sorted.gpkg", driver="GPKG")
subset.to_file(f"{out_dir}/subset_95pct.gpkg", driver="GPKG")

mcp_gdf.to_file(f"{out_dir}/mcp.gpkg", driver="GPKG")
displaced_gdf.to_file(f"{out_dir}/displaced_centroids.gpkg", driver="GPKG")
buffers_gdf.to_file(f"{out_dir}/buffers.gpkg", driver="GPKG")

traj_cut.to_file(f"{out_dir}/traj_cut.gpkg", driver="GPKG")



#%%
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import random
import matplotlib.pyplot as plt
import contextily as ctx
import geopandas as gpd
from shapely.geometry import MultiPoint, Point
from matplotlib_scalebar.scalebar import ScaleBar
import matplotlib.patheffects as path_effects

# ------------------------------------------------------------------------------
# FIGURE SETUP
# ------------------------------------------------------------------------------

fig, axs = plt.subplots(1, 6, figsize=(12, 4))

# ------------------------------------------------------------------------------
# (a) TRAJECTORIES
# ------------------------------------------------------------------------------
traj_3.plot(ax=axs[0], color='black', alpha=0.1)

bounds = rank_clustered_stppts_red_3.total_bounds
offset_x, offset_y = 300, 375

axs[0].set_xlim(bounds[0]-offset_x, bounds[2]+offset_x)
axs[0].set_ylim(bounds[1]-offset_y, bounds[3]+offset_y)

ctx.add_basemap(axs[0], source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)

axs[0].set_xticks([])
axs[0].set_yticks([])
axs[0].set_title('(a) trajectories\nbefore cloaking')

axs[0].add_artist(ScaleBar(1, location='lower left'))

# Save shared limits
xlim_a = axs[0].get_xlim()
ylim_a = axs[0].get_ylim()

# ------------------------------------------------------------------------------
# (b) STOP POINTS + CENTROID
# ------------------------------------------------------------------------------
rank_clustered_stppts_red_3.plot(ax=axs[1], color='#008482', alpha=0.3)
centroid_geom = rank_clustered_stppts_red_3.dissolve().centroid
centroid_geom.plot(
    ax=axs[1],
    color='#008482',
    markersize=100,
    marker='X'
)

axs[1].text(
    centroid_geom.x.values[0] + 5,
    centroid_geom.y.values[0] + 5,
    'Centroid',
    fontsize=10,
    color='#008482',
    ha='left',
    va='bottom',
    path_effects=[path_effects.withStroke(linewidth=3, foreground='white')]
)

axs[1].set_xlim(bounds[0]-50, bounds[2]+50)
axs[1].set_ylim(bounds[1]-50, bounds[3]+50)

xlim_b = axs[1].get_xlim()
ylim_b = axs[1].get_ylim()

axs[1].set_xticks([])
axs[1].set_yticks([])
axs[1].set_title('(b) cluster of\nstop points')

ctx.add_basemap(axs[1], source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
axs[1].add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (c) 95% MCP
# ------------------------------------------------------------------------------

rank_clustered_stppts_red_3.plot(ax=axs[2], color='#008482', alpha=0.3)
mcp_gdf.plot(ax=axs[2], color='#564148', alpha=0.5)

centroid_geom.plot(ax=axs[2], color='black', markersize=100, marker='X')

axs[2].set_xlim(xlim_b)
axs[2].set_ylim(ylim_b)

axs[2].set_xticks([])
axs[2].set_yticks([])
axs[2].set_title('(c) 95% MCP\nof cluster')

ctx.add_basemap(axs[2], source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
axs[2].add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (d) DISPLACED CENTROIDS
# ------------------------------------------------------------------------------

mcp_gdf.plot(ax=axs[3], color='#564148', alpha=0.5)

gpd.GeoDataFrame(geometry=[mcp_centroid_point], crs=mcp_gdf.crs).plot(
    ax=axs[3], color='black', markersize=100, marker='X'
)

displaced_gdf.plot(ax=axs[3], color='#564148', markersize=100, alpha=0.4, marker='x')

axs[3].set_xlim(xlim_b)
axs[3].set_ylim(ylim_b)

axs[3].set_xticks([])
axs[3].set_yticks([])
axs[3].set_title('(d) displaced\nMCP centroids')

ctx.add_basemap(axs[3], source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
axs[3].add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (e) BUFFERS + HIGHLIGHT
# ------------------------------------------------------------------------------

# plot buffers
buffers_gdf.plot(ax=axs[4], color='#cb1f73', alpha=0.1)

# highlight hit buffer
buffers_hit.plot(ax=axs[4], facecolor='none', edgecolor='#cb1f73', linewidth=2.5)

displaced_gdf.plot(ax=axs[4], color='black', markersize=50, marker='x', alpha=0.4)
mcp_gdf.plot(ax=axs[4], color='#564148', alpha=0.4)

axs[4].set_xlim(xlim_a)
axs[4].set_ylim(ylim_a)

axs[4].set_xticks([])
axs[4].set_yticks([])
axs[4].set_title('(e) random\ncloaking regions')

ctx.add_basemap(axs[4], source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
axs[4].add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (f) COOKIE-CUT TRAJECTORIES
# ------------------------------------------------------------------------------

traj_cut.plot(ax=axs[5], color='#cb1f73', alpha=0.1)

axs[5].set_xlim(xlim_a)
axs[5].set_ylim(ylim_a)

axs[5].set_xticks([])
axs[5].set_yticks([])
axs[5].set_title('(f) trajectories\nafter cloaking')

ctx.add_basemap(axs[5], source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
axs[5].add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
plt.savefig(r"\\tsclient\R\Figures/cloaking_Figure.svg", format="svg", bbox_inches="tight", dpi=300)
plt.show()





#%% EXPAND FIGURE TO INCLUDE FILLING THE GAP
# need more data to show filling of  cloaking gaps
# pick one cut trajectory
print(len(traj_cut))
print(traj_cut.tid.nunique())
# pick traj manually in Q
traj_cut.to_parquet(r"E:\paper2\Figures\FillingTheGaps/traj_cut.parquet")

#%% (B1) one trajectory
import geopandas as gpd

tail = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/mapmatched_traj_cut_head.gpkg")
head = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/traj_cut_tail_final.gpkg")

head = head.to_crs(3857)
tail = tail.to_crs(3857)

#%% (B2) map-matching trajectory points 
tail_mm = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/mapmatched_traj_cut_head.gpkg")
head_mm = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/mapmatched_traj_cut_tail.gpkg")

head_mm = head_mm.to_crs(3857)
tail_mm = tail_mm.to_crs(3857)

#%% add points
tail_points = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/mapmatched_traj_cut_head_POINTS.gpkg")
head_points = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/mapmatched_traj_cut_tail_POINTS.gpkg")

shortestpath = gpd.read_file(r"E:/paper2/Figures/FillingTheGaps/shortestPath_headTail_27700.gpkg")

head_points = head_points.to_crs(3857)
tail_points = tail_points.to_crs(3857)
shortestpath = shortestpath.to_crs(3857)

head_points
#%% (B5) adding syn points to shortest path
import geopandas as gpd
from shapely.geometry import Point
import numpy as np

def interpolate_points_at_speed(gdf, speed_kmh=30, time_step_s=1):
    """
    Generate points along LineStrings spaced according to a constant speed.

    Parameters:
        gdf: GeoDataFrame with LineString geometries (projected CRS!)
        speed_kmh: speed in km/h
        time_step_s: time step in seconds (default = 1 second)

    Returns:
        GeoDataFrame of interpolated points with time index
    """

    # convert speed to meters per second
    speed_mps = speed_kmh * 1000 / 3600

    # distance per time step
    step_distance = speed_mps * time_step_s

    points = []

    for _, row in gdf.iterrows():
        line = row.geometry
        line_length = line.length

        num_steps = int(line_length // step_distance) + 1

        for i in range(num_steps + 1):
            d = i * step_distance
            if d <= line_length:
                pt = line.interpolate(d)
                points.append(pt)

    return gpd.GeoDataFrame(geometry=points, crs=gdf.crs)

syn_points = interpolate_points_at_speed(shortestpath, speed_kmh=30, time_step_s=1)
syn_points

#%% (B6) downampling filled trajectories
syn_points_d10 = syn_points.sample(frac=0.1)
syn_points_d10.plot()







#%%
import matplotlib.patheffects as pe

# ------------------------------------------------------------------------------
# FIGURE SETUP
# ------------------------------------------------------------------------------
fig, axs = plt.subplots(2, 6, figsize=(12, 8))

# ------------------------------------------------------------------------------
# (A1) TRAJECTORIES
# ------------------------------------------------------------------------------
ax = axs[0, 0]

traj_3.plot(ax=ax, color='black', alpha=0.1)

bounds = rank_clustered_stppts_red_3.total_bounds
offset_x, offset_y = 300, 375

ax.set_xlim(bounds[0]-offset_x, bounds[2]+offset_x)
ax.set_ylim(bounds[1]-offset_y, bounds[3]+offset_y)

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(A1) trajectories\nbefore cloaking')
ax.add_artist(ScaleBar(1, location='lower left'))

xlim_a = ax.get_xlim()
ylim_a = ax.get_ylim()

# ------------------------------------------------------------------------------
# (A2) STOP POINTS + CENTROID
# ------------------------------------------------------------------------------
ax = axs[0, 1]

rank_clustered_stppts_red_3.plot(ax=ax, color='#008482', alpha=0.3)

centroid_geom = rank_clustered_stppts_red_3.dissolve().centroid
centroid_geom.plot(ax=ax, color='#008482', markersize=100, marker='X')

ax.text(
    centroid_geom.x.values[0] + 5,
    centroid_geom.y.values[0] + 5,
    'Centroid',
    fontsize=10,
    color='#008482',
    ha='left',
    va='bottom',
    path_effects=[path_effects.withStroke(linewidth=3, foreground='white')]
)

ax.set_xlim(bounds[0]-50, bounds[2]+50)
ax.set_ylim(bounds[1]-50, bounds[3]+50)

xlim_b = ax.get_xlim()
ylim_b = ax.get_ylim()

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(A2) cluster of\nstop points')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (A3) 95% MCP
# ------------------------------------------------------------------------------
ax = axs[0, 2]

rank_clustered_stppts_red_3.plot(ax=ax, color='#008482', alpha=0.3)
mcp_gdf.plot(ax=ax, color='#564148', alpha=0.5)
centroid_geom.plot(ax=ax, color='black', markersize=100, marker='X')

ax.set_xlim(xlim_b)
ax.set_ylim(ylim_b)

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(A3) 95% MCP\nof cluster')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (A4) DISPLACED CENTROIDS
# ------------------------------------------------------------------------------
ax = axs[0, 3]

mcp_gdf.plot(ax=ax, color='#564148', alpha=0.5)

gpd.GeoDataFrame(geometry=[mcp_centroid_point], crs=mcp_gdf.crs).plot(
    ax=ax, color='black', markersize=100, marker='X'
)

displaced_gdf.plot(ax=ax, color='#564148', markersize=100, alpha=0.4, marker='x')

ax.set_xlim(xlim_b)
ax.set_ylim(ylim_b)

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(A4) displaced\nMCP centroids')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (A5) BUFFERS
# ------------------------------------------------------------------------------
ax = axs[0, 4]

buffers_gdf.plot(ax=ax, color='#cb1f73', alpha=0.1)
buffers_hit.plot(ax=ax, facecolor='none', edgecolor='#cb1f73', linewidth=2.5)

displaced_gdf.plot(ax=ax, color='black', markersize=50, marker='x', alpha=0.4)
mcp_gdf.plot(ax=ax, color='#564148', alpha=0.4)

ax.set_xlim(xlim_a)
ax.set_ylim(ylim_a)

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(A5) random\ncloaking regions')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# (A6) TRAJ CUT
# ------------------------------------------------------------------------------
ax = axs[0, 5]

traj_cut.plot(ax=ax, color='#cb1f73', alpha=0.1)

ax.set_xlim(xlim_a)
ax.set_ylim(ylim_a)

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(A6) trajectories\nafter cloaking')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='lower left'))

# ------------------------------------------------------------------------------
# SECOND ROW (B1–B6)
# ------------------------------------------------------------------------------
# (B1)
ax = axs[1, 0]

# plot head and tail
head.plot(ax=ax, color='#cb1f73', linewidth=2, label='Head')
tail.plot(ax=ax, color='#cb1f73', linewidth=2, label='Tail')


xmin, xmax = xlim_b
ymin, ymax = ylim_b
pad_factor = 0.4
x_pad = (xmax - xmin) * pad_factor
y_pad = (ymax - ymin) * pad_factor
#ax.set_xlim(xmin - x_pad, xmax + x_pad)
#ax.set_ylim(ymin - y_pad, ymax + y_pad)
#manual shift
x_shift = 200   # moveing left (-)
y_shift = 200   # moving up (+)
ax.set_xlim(xmin - x_pad - x_shift, xmax + x_pad - x_shift)
ax.set_ylim(ymin - y_pad + y_shift, ymax + y_pad + y_shift)  

ax.set_aspect('equal')

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(B1) one trajectory\nafter cloaking')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='upper left'))

# (B2)
ax = axs[1, 1]

# plot head and tail
head_mm.plot(ax=ax, color='#e03a3c', linewidth=2, label='Head')
tail_mm.plot(ax=ax, color='#e03a3c', linewidth=2, label='Tail')

head_points.plot(ax=ax, color='#e03a3c')
tail_points.plot(ax=ax, color='#e03a3c')

# annotate origin and destination
head_geom = head_points.geometry.iloc[2]
tail_geom = tail_points.geometry.iloc[5]

hx, hy = head_geom.x, head_geom.y
tx, ty = tail_geom.x, tail_geom.y

txt1 = ax.annotate(
    'first',
    xy=(hx, hy),
    xytext=(hx -200, hy), 
    color='#e03a3c',
    arrowprops=dict(arrowstyle='-|>', color='#e03a3c', lw=1.5, mutation_scale=12)
)

txt2 = ax.annotate(
    'last',
    xy=(tx, ty),
    xytext=(tx-200, ty +100),
    color='#e03a3c',
    arrowprops=dict(arrowstyle='-|>', color='#e03a3c', lw=1.5, mutation_scale=12)
)


for txt in (txt1, txt2):
    txt.set_path_effects([
        pe.withStroke(linewidth=3, foreground='white')
    ])

ax.set_xlim(xmin - x_pad - x_shift, xmax + x_pad - x_shift)
ax.set_ylim(ymin - y_pad + y_shift, ymax + y_pad + y_shift)  

ax.set_aspect('equal')

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(B2) map-matched\ntrajectory points')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='upper left'))




# (B3) shortest path
ax = axs[1, 2]

shortestpath.plot(ax=ax, color='#383a6b', linewidth=2, zorder=1)

head_points.plot(ax=ax, color='#e03a3c', zorder=2)
tail_points.plot(ax=ax, color='#e03a3c', zorder=2)

# annotate edge ids
# --- Segment 0 ---
line0 = shortestpath.geometry.iloc[0]
mid0 = line0.interpolate(0.5, normalized=True)  # midpoint
x0, y0 = mid0.x, mid0.y

txt0 = ax.annotate(
    'edge A',
    xy=(x0, y0),
    xytext=(x0 - 300, y0 + 50), 
    color='#383a6b', 
    arrowprops=dict(
        arrowstyle='-|>',
        color='#383a6b',
        lw=1.5,
        mutation_scale=12
    )
)

# --- Segment 1 ---
line1 = shortestpath.geometry.iloc[1]
mid1 = line1.interpolate(0.5, normalized=True)
x1, y1 = mid1.x, mid1.y

txt1 = ax.annotate(
    'edge B',
    xy=(x1, y1),
    xytext=(x1-300, y1+150),
    color='#383a6b',
    arrowprops=dict(
        arrowstyle='-|>',
        color='#383a6b',
        lw=1.5,
        mutation_scale=12
    )
)

# Add white halo to both labels
for txt in (txt0, txt1):
    txt.set_path_effects([
        pe.withStroke(linewidth=3, foreground='white')
    ])


ax.set_xlim(xmin - x_pad - x_shift, xmax + x_pad - x_shift)
ax.set_ylim(ymin - y_pad + y_shift, ymax + y_pad + y_shift)  

ax.set_aspect('equal')

ax.set_xticks([])
ax.set_yticks([])
ax.set_title('(B3) shortest path\nclosing the cloaking gap')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='upper left'))




# (B4) synthetic points on shortest path
ax = axs[1, 3]

#shortestpath.plot(ax=ax, color='#383a6b', linewidth=2, zorder=1)

head_points.plot(ax=ax, color='#e03a3c', zorder=2)
tail_points.plot(ax=ax, color='#e03a3c', zorder=2)

syn_points.plot(
    ax=ax,
    color='#383a6b',
    markersize=20,
    alpha=0.4,
    zorder=2
)

#ax.set_xlim(xmin - x_pad - x_shift, xmax + x_pad - x_shift)
#ax.set_ylim(ymin - y_pad + y_shift, ymax + y_pad + y_shift)  
xmin_s, ymin_s, xmax_s, ymax_s = syn_points.total_bounds
target_width = (xlim_b[1] - xlim_b[0])
target_height = (ylim_b[1] - ylim_b[0])
center_x = (xmin_s + xmax_s) / 2
center_y = (ymin_s + ymax_s) / 2
half_w = target_width / 2
half_h = target_height / 2
ax.set_xlim(center_x - half_w, center_x + half_w)
ax.set_ylim(center_y - half_h, center_y + half_h)

ax.set_aspect('equal')

ax.set_xticks([])
ax.set_yticks([])

ax.set_title('(B4) synthetic points\non shortest path')

ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='upper left'))

# (B5)
ax = axs[1, 4]

head_points.plot(ax=ax, color='#e03a3c', zorder=2)
tail_points.plot(ax=ax, color='#e03a3c', zorder=2)

syn_points_d10.plot(ax=ax, color='#383a6b', zorder=2)

ax.set_xlim(xmin - x_pad - x_shift, xmax + x_pad - x_shift)
ax.set_ylim(ymin - y_pad + y_shift, ymax + y_pad + y_shift)  

ax.set_aspect('equal')

ax.set_xticks([])
ax.set_yticks([])

ax.set_title('(B5) downsampled\nsynthetic points')
ctx.add_basemap(ax, source=ctx.providers.CartoDB.PositronNoLabels, attribution=False)
ax.add_artist(ScaleBar(1, location='upper left'))





#------------------------------------------------------------------------------
# a legend for all
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
ax = axs[1, 5]

# turn off basemap/data
ax.set_xticks([])
ax.set_yticks([])
ax.set_xlim(xlim_a)
ax.set_ylim(ylim_a)
ax.set_aspect('equal')

# create legend handles 
legend_elements = [
    Line2D([0], [0], color='black', lw=2, label=r'Trajectory $t$'),
    Line2D([0], [0], color='#cb1f73', lw=2, label=r'Cloaked $t_c$'),
    Line2D([0], [0], color='#e03a3c', lw=2, label=r'Map-matched $t_m$'),
    Line2D([0], [0], color='#383a6b', lw=2, label='Shortest path'),

    Patch(facecolor='#564148', edgecolor='#564148', alpha=0.5, label='MCP'),
    Patch(facecolor='#cb1f73', edgecolor='#cb1f73', alpha=0.3, label='Cloaking area'),

    Line2D([0], [0], color='#008482', marker='o', lw=0, markersize=6, alpha=0.3, label='Stop point'),
    Line2D([0], [0], color='black', marker='x', lw=0, markersize=6, label='Centroid'),
    Line2D([0], [0], color='#cb1f73', marker='o', lw=0, markersize=6, label=r'Trajectory point $t_m$'),
    Line2D([0], [0], color='#383a6b', marker='o', lw=0, markersize=5, label=r'Synthetic point $t_f$')
]

# standard legend with frame
ax.legend(
    handles=legend_elements,
    loc='center',
    frameon=False,
    fontsize=10,
)

for spine in ax.spines.values():
    spine.set_visible(False)
ax.set_facecolor('none')
#ax.set_title('Legend')


# ------------------------------------------------------------------------------
plt.tight_layout()
plt.savefig(r"\\tsclient\R\Figures/cloakingFilled_Figure.svg", format="svg", bbox_inches="tight", dpi=300)
plt.show()