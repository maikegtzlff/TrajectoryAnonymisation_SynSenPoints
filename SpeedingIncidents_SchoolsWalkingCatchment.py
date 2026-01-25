#%% run network analysis to identify roads within walking distance to school
import osmnx as ox

G = ox.graph_from_place(
    "Auckland, New Zealand",
    network_type="walk"
)

#%% export graph
import pickle

# Save
with open(r"E:\paper2\Data\SchoolsWalking/auckland_walk.pkl", "wb") as f:
    pickle.dump(G, f)

# Reload
#with open(r"E:\paper2\Data\SchoolsWalking/auckland_walk.pkl", "rb") as f:
#    G = pickle.load(f)

#%% schools as polygon first
import geopandas as gpd
akl = gpd.read_file(r"e:\paper2\Data\Geometries\AucklandCouncilBoundary\AucklandCouncil.shp")
akl = akl.to_crs(epsg=4326)
akl_boundary = akl.geometry.unary_union

# schools as polygon
import osmnx as ox
schools = ox.features_from_polygon(akl_boundary, tags={"amenity": "school"})

fb_school_poly = schools[schools['name'] == "Freemans Bay School"]
fb_school_poly = fb_school_poly.to_crs(2193)
print(fb_school_poly.crs)
print(fb_school_poly.head())
fb_school_poly.plot()
#fb_school_poly.to_parquet(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\extraData\osm_school_amenity\Schools_FreemansBay_Poly.parquet")
#%%
# represent schools by points
#from shapely.geometry import Point
# Convert all geometries to points (centroids for polygons, keep points)
#def to_point(geom):
#    if geom.type in ["Polygon", "MultiPolygon"]:
#        return geom.centroid
#    elif geom.type == "Point":
#        return geom
#    else:
#        return None
#schools["geometry"] = schools.geometry.apply(to_point)

import geopandas as gpd
schools = gpd.read_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\extraData\osm_school_amenity\Schools_Auckland.shp")

# schools are public knowledge - could plot schools
#schools_isthmus = gpd.read_file(r"E:/paper2/Data/SchoolsWalking/schoold_id_isthmus.gpkg")
#schools_isthmus = schools_isthmus.to_crs(2193)
print(schools.crs) # 4326
schools.head()

#%%
#%%
fb_school = schools[schools['name'] == "Freemans Bay School"]
fb_school = fb_school.to_crs(2193)
print(fb_school.crs)

#%%
list(G.nodes(data=True))[:1]
#[(715515,
#  {'y': -37.0059175,
#   'x': 174.85523,
#   'highway': 'traffic_signals',
#   'street_count': 4})]
# --> 4326
# %% check of osmid
# Get first edge with data
u, v, k, data = list(G.edges(keys=True, data=True))[0]

print("Edge from node", u, "to", v)
print(data) # ok has an osmid
# Edge from node 715515 to 316385126
# {'osmid': 28773906, 'oneway': False, 'lanes': '2', 'name': 'Wiri Station Road', 'highway': 'primary', 'maxspeed': '60', 'reversed': True, 'length': np.float64(13.733)}

#%% find edges within 1km walking distance to school
#%% (a) snap schools to nodes
import osmnx as ox

schools = schools.reset_index(drop=False)  
schools = schools.rename(columns={'index': 'school_id'})

schools['node'] = ox.nearest_nodes(
    G,
    schools.geometry.x.values,
    schools.geometry.y.values
)
schools.head()

#%% (b) pre-extacring all edges
edges_all = list(G.edges(keys=True))



#%% only look at Freemans Bay
sorted(schools.name.dropna().unique()) # Freemans Bay School
#https://archive.ph/em0xv
# Freemans Bay SchoolL mid-decile, about 550 studennts, suburban, motorway on-ramp 100m
# children travel from Hobson and Nelson street, residential dwellings (largest concentration in the cnountry)
# Hobson and Nelson are motorwaz ramps = no safe walking route, childrens are accompanied
# children must cross a complex and dangerous mess of streets
# affected by speed zonse change
# Franklin Rd west remains 30km/h safe speed zone



#%% (c) compute 1.3km walking catchment for each school
import networkx as nx
import osmnx as ox
import pandas as pd

results = []

for idx, row in fb_school.iterrows():
    orig = row['node']
    
    # nodes reachable within 1 km
    reachable_nodes = nx.single_source_dijkstra_path_length(
        G,
        orig,
        cutoff=1300,
        weight='length'
    )
    
    # create subgraph from these nodes
    subG = G.subgraph(reachable_nodes).copy()
    
    # skip if no edges
    if len(subG.edges) == 0:
        print(f"School {idx} has no reachable edges within catchment threshold km")
        continue
    
    # Convert edges to GeoDataFrame
    edges_gdf = ox.graph_to_gdfs(subG, nodes=False)
    edges_gdf['school_id'] = idx
    results.append(edges_gdf)

# Combine all results
catchment_edges = pd.concat(results, ignore_index=True)

#%%
catchment_edges.head() # has osmid, maxpseed, and school_id



#%% export both of these df
catchment_edges.to_pickle(r"E:\paper2\Data\SchoolsWalking\FreemansBay_SchoolCatchment_1pt3kWalking_edges.pkl") # lists of osmid might be a problem when merging speed data...
#schools.to_parquet(r"E:\paper2\Data\SchoolsWalking/schools_id.parquet")


#%% get speed stats for these catchments
# list of osmids
from itertools import chain

# Recursive flatten function
def flatten(x):
    if isinstance(x, list):
        flat = []
        for i in x:
            flat.extend(flatten(i))
        return flat
    else:
        return [x]

def get_unique_osmids(df, col='osmid'):
    # ensure every row is list
    df[col] = df[col].apply(lambda x: x if isinstance(x, list) else [x])
    # flatten fully
    all_osmids_flat = list(chain.from_iterable(df[col].apply(flatten)))
    # get unique
    return pd.unique(all_osmids_flat)

# Usage
unique_osmids_fb = get_unique_osmids(catchment_edges)
print(unique_osmids_fb[:20])

#%%
import pickle

# Save
#with open(r"E:\paper2\Data\SchoolsWalking/unique_osmids_fb.pkl", "wb") as f:
#    pickle.dump(unique_osmids_fb, f)

# Load
with open("E:\paper2\Data\SchoolsWalking/unique_osmids_fb.pkl", "rb") as f:
    unique_osmids_fb = pickle.load(f)

print(type(unique_osmids_fb))  # <class 'numpy.ndarray'>

#%%
import pickle

with open(
    r"E:\paper2\Data\SchoolsWalking\FreemansBay_SchoolCatchment_1pt3kWalking_edges.pkl",
    "rb"
) as f:
    catchment_edges = pickle.load(f)

catchment_edges.head() # all edges in Freemans bay catchment, inlcuding geometry and maxpseed has nan
#%%
catchment_edges.maxspeed.unique() # maxpseed includes lists because osmid also has lists
#%%
catchment_edges.explode('maxspeed')['maxspeed'].unique() # nan, but no 0km/h

#%%
list_cols = [
    col for col in catchment_edges.columns
    if catchment_edges[col].apply(lambda x: isinstance(x, list)).any()
]
print(list_cols)

print(len(catchment_edges))
catchment_edges_exploded = catchment_edges.explode(
    'osmid',
    ignore_index=True
)
print(len(catchment_edges_exploded))
catchment_edges_exploded
#%%
mask = catchment_edges_exploded['maxspeed'].apply(lambda x: isinstance(x, list))
catchment_edges_exploded[mask] # list for speed because there is  multiple lanes associated with somid
# multiple lanes = multiple directions
# speed for one diretion or time-based speed zones...

#%%
catchment_edges_exploded['maxspeed'].apply(
    lambda x: len(x) if isinstance(x, list) else 1
).max() # maximum two speeds per osmid...

#%% could have two maps, one with lower speeds, one with higher speeds

#%% must narrow it down to smaller case study area
import pandas as pd
speeds = pd.read_parquet(r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\FINAL_speed_stats_basedOnTidMedianOnEdge.parquet") # noted in draft on  17th jam 
print(len(speeds))
print(speeds.osmid_final.nunique())

import geopandas as gpd
# roads isthmus gdf
osm_roads_akl = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype("int64")
osm_roads_akl.to_crs(2193, inplace=True) 
osm_roads_akl.head() # osm_id, maxspeed, and geometry. maybe name


#%% only need the roads wihtin the walking catchment though
# compare osmids
print(len(unique_osmids_fb))
catchment_edges_exploded.osmid.nunique()
# same length
#%%
left = pd.Series(unique_osmids_fb).astype(str)
right = (
    catchment_edges_exploded['osmid']
    .explode()              # in case osmid is still list-like
    .astype(str)
    .unique()
)

left.isin(right).any() # they are all the same, good, doesn't matter which list I use to select speed limit data

#%%
osm_roads_fbCatchment = osm_roads_akl[osm_roads_akl['osm_id'].isin(unique_osmids_fb)]
osm_roads_fbCatchment # 2,087 edges
#%%
osm_roads_fbCatchment = osm_roads_fbCatchment[['osm_id', 'fclass', 'name', 'maxspeed', 'geometry']]
osm_roads_fbCatchment = osm_roads_fbCatchment.rename(columns={'maxspeed': 'maxspeed_osm'})

#%%
osm_roads_fbCatchment.maxspeed_osm.unique() # no lists, but 0 which needs to be replaces with nan

#%%



#%% get trajectory data on these edges
# speeds.columns # osmid_final and a lot of speed calculations, incl maxspeed and over maxpseed
speeds = speeds.rename(columns={'osmid_final': 'osm_id'})

osm_roads_fbCatchment_speeds = osm_roads_fbCatchment.merge(speeds, on='osm_id', how='left')
osm_roads_fbCatchment_speeds

#%% look at 0 maxspeed
osm_roads_fbCatchment_speeds[osm_roads_fbCatchment_speeds['maxspeed'] == 0][
    ['maxspeed', 
     'mm_median_over_maxspeed','mm_p85_over_maxspeed', 
     'c_median_over_maxspeed', 'c_p85_over_maxspeed',
     'f_median_over_maxspeed', 'f_p85_over_maxspeed',
     'incident_change_median_cloaked', 'incident_change_median_filled']]

# speeding incidents HAVE been calculated on 0 maxspeed

#%% look at maxpseed nan
osm_roads_fbCatchment_speeds[osm_roads_fbCatchment_speeds['maxspeed'].isna()][
    ['maxspeed', 
     'mm_median_over_maxspeed','mm_p85_over_maxspeed', 
     'c_median_over_maxspeed', 'c_p85_over_maxspeed',
     'f_median_over_maxspeed', 'f_p85_over_maxspeed',
     'incident_change_median_cloaked', 'incident_change_median_filled']]
# all missing values

#%% maxspeed 0 should be the same as maxspeed nan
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

#%% update maxpseed
osm_roads_fbCatchment_speeds['maxspeed'] = (
    osm_roads_fbCatchment_speeds['maxspeed'].replace(0, np.nan)
)







#%% when plotting, drop na
#%% mapping 
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
import numpy as np
import math

fig, ax = plt.subplots(figsize=(12, 12))

# --------------------------------------------------
# Data prep
# --------------------------------------------------
roads = osm_roads_fbCatchment_speeds.copy()
roads['maxspeed'] = roads['maxspeed'].astype('category')
roads['maxspeed'] = roads['maxspeed'].cat.set_categories(
    sorted(roads['maxspeed'].dropna().unique()),
    ordered=True
)

# --------------------------------------------------
# School polygon
# --------------------------------------------------
fb_school_poly.plot(
    ax=ax,
    color='grey',
    alpha=0.5,
    edgecolor='black'
)

school = fb_school.iloc[0]
pt = school.geometry.representative_point()

ax.annotate(
    'Primary\nSchool',
    xy=(pt.x, pt.y),
    xytext=(5, -20),
    textcoords='offset points',
    fontsize=18,
    fontweight='bold',
    path_effects=[pe.withStroke(linewidth=3, foreground='white')],
    alpha=0.6
)

# --------------------------------------------------
# Roads
# --------------------------------------------------
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']
highlight = roads[roads['name'].isin(highlight_streets)]
other_roads = roads[~roads['name'].isin(highlight_streets)]

other_roads.plot(
    ax=ax,
    column='maxspeed',
    categorical=True,
    cmap='YlOrRd',
    linewidth=2,
    alpha=0.5,
    legend=False
)

highlight.plot(
    ax=ax,
    column='maxspeed',
    categorical=True,
    cmap='YlOrRd',
    linewidth=2,
    alpha=1
)

# --------------------------------------------------
# Legend with annotations
# --------------------------------------------------
speeds = sorted(roads['maxspeed'].dropna().unique())
colors = plt.cm.YlOrRd(np.linspace(0, 1, len(speeds)))

legend_labels = {
    30: "\n30 km/h\n➜90% chance of survival",
    50: "\n50 km/h\n➜20% chance of survival"
}


line_handles = [
    Line2D(
        [0], [0],
        color=color,
        lw=3,
        label=legend_labels.get(speed, f"{int(speed)} km/h")  
    )
    for color, speed in zip(colors, speeds)
]



ax.legend(
    handles=line_handles,
    title='speed limit before July 2025',
    fontsize=16,
    title_fontsize=20,
    loc='upper center',
    bbox_to_anchor=(0.5, -0.08),
    ncol=len(line_handles),
    frameon=False,
    handlelength=2.5
)

# --------------------------------------------------
# Street labels
# --------------------------------------------------
highlight_merged = highlight.dissolve(by='name')

labels = {
    'Hobson Street': 'motorway ramp',
    'Franklin Road': 'safe speed zone',
    'Nelson Street': 'motorway ramp'
}

offsets = {
    'Hobson Street': (0, -25),
    'Franklin Road': (10, -10),
    'Nelson Street': (0, 30)
}

for name, row in highlight_merged.iterrows():
    geom = row.geometry
    line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
    midpoint = line.interpolate(0.5, normalized=True)

    start, end = line.coords[0], line.coords[-1]
    angle = math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))
    angle = angle - 180 if angle > 90 else angle + 180 if angle < -90 else angle

    ax.annotate(
        labels.get(name, name),
        xy=(midpoint.x, midpoint.y),
        xytext=offsets.get(name, (0, 0)),
        textcoords='offset points',
        fontsize=14,
        rotation=angle,
        rotation_mode='anchor',
        ha='center',
        va='center',
        path_effects=[pe.withStroke(linewidth=2, foreground='white')]
    )

ax.set_axis_off()
ax.set_title('Roads within 1.3km walking distance to school', fontsize=18, fontweight='bold')
fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_SpeedLimits.png", dpi=300, bbox_inches='tight') 

plt.show()







#%% now map change


#%% must also look at 
# percentage of vehicles exceeding the legal speed limit by 3km/h in this df
# percentage of vehicles exceeding the 30km/h safe speed
# report 85th percentile speeds
# mean speed on these road segments
# std
# compliance with speed limits
#   +0kmh
#   +5
#   +10
#   +15
# max and min
speeds

#but
speeds = pd.read_parquet(r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\FINAL_speed_stats_basedOnTidMedianOnEdge.parquet") # noted in draft on  17th jam 
print(len(speeds))                      # 71,633
print(speeds.osmid_final.nunique())     # 71,633
# --> one record per edge
# not what we need to calculate these edges


#%% so what does this df show?
osm_roads_fbCatchment_speeds[
    [# speed limits
     'maxspeed', 
     # speeding incidents of aggregate map-matched trajectories
     'mm_median_over_maxspeed','mm_p85_over_maxspeed', 
     # speeding incidents of aggregate cloaked trajectories
     'c_median_over_maxspeed', 'c_p85_over_maxspeed', # not interested in these
     # speeding incidents of aggregate filled trajectories
     'f_median_over_maxspeed', 'f_p85_over_maxspeed',
     # changes in speeding incidents
     'incident_change_median_cloaked', 'incident_change_median_filled']]
     # dod mpy calculate change in speeding incidents for 85th percentile



#%% the median/85th percentile of all time and all trajectories on that road segment in relation to the speed limit
# for mapmatched, cloaked, and filled
#       mm_median_over_maxspeed 
#       f_median_over_maxspeed
# show map-matched speeding incidents based on median speed vs filled median - could include incident_change_median_filled as a thrid map
#       incident_change_median_filled


import numpy as np
import math
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D

# -----------------------------
# Copy data
roads = osm_roads_fbCatchment_speeds.copy()

# Keep only valid values for mm_median_over_maxspeed and filled_median_over_maxspeed
roads_mm = roads[roads['mm_median_over_maxspeed'].notna()]
roads_f  = roads[roads['f_median_over_maxspeed'].notna()]

# Highlight streets
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']

# Plot setup
fig, axes = plt.subplots(1, 2, figsize=(24, 12))
plot_titles = ["(A) map-matched trajectories", "(B) filled trajectories"]
columns = ['mm_median_over_maxspeed', 'f_median_over_maxspeed'] 

for ax, title, col in zip(axes, plot_titles, columns):
    # Choose filtered df
    df = roads_mm if col == 'mm_median_over_maxspeed' else roads_f

    # Map colors
    color_map = {False: '#2ca25f', True: '#de2d26'}
    df['color'] = df[col].map(color_map)

    # Split highlighted vs other roads
    highlight = df[df['name'].isin(highlight_streets)]
    other_roads = df[~df['name'].isin(highlight_streets)]

    # Plot roads
    other_roads.plot(ax=ax, color=other_roads['color'], linewidth=2, alpha=0.5)
    highlight.plot(ax=ax, color=highlight['color'], linewidth=2, alpha=1)

    # Street labels
    highlight_merged = highlight.dissolve(by='name')
    labels = {
        'Hobson Street': 'motorway ramp',
        'Franklin Road': 'safe speed zone',
        'Nelson Street': 'motorway ramp'
    }
    offsets = {
        'Hobson Street': (0, -25),
        'Franklin Road': (10, -10),
        'Nelson Street': (0, 30)
    }

    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)
        start, end = line.coords[0], line.coords[-1]
        dx, dy = end[0] - start[0], end[1] - start[1]
        angle = math.degrees(math.atan2(dy, dx))
        if angle > 90: angle -= 180
        if angle < -90: angle += 180
        xytext = offsets.get(name, (0, 0))
        label_text = labels.get(name, name)
        ax.annotate(
            label_text,
            xy=(midpoint.x, midpoint.y),
            xytext=xytext,
            textcoords='offset points',
            fontsize=14,
            color='black',
            rotation=angle,
            rotation_mode='anchor',
            ha='center',
            va='center',
            path_effects=[pe.withStroke(linewidth=2, foreground='white')]
        )

    # Plot school on top (same for both subplots)
    fb_school.plot(ax=ax, color='grey', markersize=60, alpha=0.5)
    school = fb_school.iloc[0]
    pt = school.geometry.representative_point()
    ax.annotate(
        'Primary \nSchool',
        xy=(pt.x, pt.y),
        xytext=(5, -20),
        textcoords='offset points',
        fontsize=18,
        fontweight='bold',
        color='black',
        ha='left',
        va='bottom',
        path_effects=[pe.withStroke(linewidth=3, foreground='white')],
        alpha=0.5
    )

    ax.set_axis_off()
    ax.set_title(title, fontsize=18, fontweight='bold')

# -----------------------------
# -----------------------------
# Single legend for both plots (centered under the figure)
legend_handles = [
    Line2D([0], [0], color='#2ca25f', lw=3, label='below speed limit'),
    Line2D([0], [0], color='#de2d26', lw=3, label='above speed limit')
]

fig.legend(
    handles=legend_handles,
    title='Median speed',
    fontsize=16,
    title_fontsize=18,
    loc='lower center',
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.5, -0.02)  # slightly below the subplots
)

plt.tight_layout(rect=[0, 0.05, 1, 1])  # leave space at bottom for legend
fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_SpeedingIncidents_medians.png", dpi=300, bbox_inches='tight') 

plt.show()






#%% speeding incidents based on 85th speed
# Copy data
roads = osm_roads_fbCatchment_speeds.copy()

# Keep only valid values for mm_median_over_maxspeed and filled_median_over_maxspeed
roads_mm = roads[roads['mm_p85_over_maxspeed'].notna()]
roads_f  = roads[roads['f_p85_over_maxspeed'].notna()]

# Highlight streets
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']

# Plot setup
fig, axes = plt.subplots(1, 2, figsize=(24, 12))
plot_titles = ["(A) map-matched trajectories", "(B) filled trajectories"]
columns = ['mm_p85_over_maxspeed', 'f_p85_over_maxspeed'] 

for ax, title, col in zip(axes, plot_titles, columns):
    # Choose filtered df
    df = roads_mm if col == 'mm_p85_over_maxspeed' else roads_f

    # Map colors
    color_map = {False: '#2ca25f', True: '#de2d26'}
    df['color'] = df[col].map(color_map)

    # Split highlighted vs other roads
    highlight = df[df['name'].isin(highlight_streets)]
    other_roads = df[~df['name'].isin(highlight_streets)]

    # Plot roads
    other_roads.plot(ax=ax, color=other_roads['color'], linewidth=2, alpha=0.5)
    highlight.plot(ax=ax, color=highlight['color'], linewidth=2, alpha=1)

    # Street labels
    highlight_merged = highlight.dissolve(by='name')
    labels = {
        'Hobson Street': 'motorway ramp',
        'Franklin Road': 'safe speed zone',
        'Nelson Street': 'motorway ramp'
    }
    offsets = {
        'Hobson Street': (0, -25),
        'Franklin Road': (10, -10),
        'Nelson Street': (0, 30)
    }

    for name, row in highlight_merged.iterrows():
        geom = row.geometry
        line = list(geom.geoms)[0] if geom.geom_type == 'MultiLineString' else geom
        midpoint = line.interpolate(0.5, normalized=True)
        start, end = line.coords[0], line.coords[-1]
        dx, dy = end[0] - start[0], end[1] - start[1]
        angle = math.degrees(math.atan2(dy, dx))
        if angle > 90: angle -= 180
        if angle < -90: angle += 180
        xytext = offsets.get(name, (0, 0))
        label_text = labels.get(name, name)
        ax.annotate(
            label_text,
            xy=(midpoint.x, midpoint.y),
            xytext=xytext,
            textcoords='offset points',
            fontsize=14,
            color='black',
            rotation=angle,
            rotation_mode='anchor',
            ha='center',
            va='center',
            path_effects=[pe.withStroke(linewidth=2, foreground='white')]
        )

    # Plot school on top (same for both subplots)
    fb_school.plot(ax=ax, color='grey', markersize=60, alpha=0.5)
    school = fb_school.iloc[0]
    pt = school.geometry.representative_point()
    ax.annotate(
        'Primary \nSchool',
        xy=(pt.x, pt.y),
        xytext=(5, -20),
        textcoords='offset points',
        fontsize=18,
        fontweight='bold',
        color='black',
        ha='left',
        va='bottom',
        path_effects=[pe.withStroke(linewidth=3, foreground='white')],
        alpha=0.5
    )

    ax.set_axis_off()
    ax.set_title(title, fontsize=18, fontweight='bold')

# -----------------------------
# -----------------------------
# Single legend for both plots (centered under the figure)
legend_handles = [
    Line2D([0], [0], color='#2ca25f', lw=3, label='below speed limit'),
    Line2D([0], [0], color='#de2d26', lw=3, label='above speed limit')
]

fig.legend(
    handles=legend_handles,
    title='85th percentile speed',
    fontsize=16,
    title_fontsize=18,
    loc='lower center',
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.5, -0.02)  # slightly below the subplots
)

plt.tight_layout(rect=[0, 0.05, 1, 1])  # leave space at bottom for legend

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_SpeedingIncidents_85thspeeds.png", dpi=300, bbox_inches='tight') 
plt.show()




#%% FINAL SPEEDING INCIDENTS MAP: one figure for all three maps
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
import numpy as np
import math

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
    30: "\n30 km/h\n➜90% chance of survival",
    50: "\n50 km/h\n➜20% chance of survival"
}

highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']

# --------------------------------------------------
# Prepare speeding incident data for Map 2 & 3
# --------------------------------------------------
roads_mm = roads[roads['mm_p85_over_maxspeed'].notna()]
roads_f  = roads[roads['f_p85_over_maxspeed'].notna()]

color_map = {False: '#2ca25f', True: '#de2d26'}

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

# Legend for Map 1 (speed limits)
line_handles_map1 = [
    Line2D([0],[0], color=color, lw=3, label=legend_labels_speed.get(speed, f"{int(speed)} km/h"))
    for color, speed in zip(colors, speeds)
]
fig.legend(
    handles=line_handles_map1,
    title='Speed limit before July 2025',
    fontsize=24,
    title_fontsize=26,
    loc='lower center',
    bbox_to_anchor=(0.18, 0.05),  # under first subplot
    ncol=len(line_handles_map1),
    frameon=False,
    handlelength=2.5,
    handletextpad=0.1
)

# Shared legend for Map 2 & 3
line_handles_map23 = [
    Line2D([0],[0], color='#2ca25f', lw=3, label='below speed limit'),
    Line2D([0],[0], color='#de2d26', lw=3, label='above speed limit')
]
fig.legend(
    handles=line_handles_map23,
    title='85th percentile speed',
    fontsize=24,
    title_fontsize=26,
    loc='lower center',
    bbox_to_anchor=(0.75, 0.05),  # under last two subplots
    ncol=2,
    frameon=False
)


plt.tight_layout(rect=[0, 0.12, 1, 1])  # leave room for both legends

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_3maps.png", dpi=300, bbox_inches='tight')
plt.show()



#%% ACTUALLY, FINAL SPEEDING INCIDENTS MAP: vertical legends
#%%
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
import numpy as np
import math
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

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

color_map = {False: '#2ca25f', True: '#de2d26'}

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
    axes[0], 
    width="5%",       
    height="50%",     
    loc='center left', 
    bbox_to_anchor=(-0.15, 0, 1, 1),  
    bbox_transform=axes[0].transAxes,
    borderpad=0
)
ax_legend1.axis('off')

# Add title manually
ax_legend1.text(0, len(speeds), "Speed limit\nbefore July 2025", fontsize=24, fontweight='bold', va='bottom')

#for i, (color, speed) in enumerate(zip(colors, speeds)):
#    ax_legend1.hlines(y=i, xmin=0, xmax=1, color=color, lw=6)
#    ax_legend1.text(1.2, i, legend_labels_speed.get(speed,f"{int(speed)} km/h"), va='center', fontsize=20)
#ax_legend1.set_ylim(-0.5, len(speeds)+1)  # add extra space for title

# Reverse for legend: 5 at top, 50 at bottom
speeds_sorted = sorted(speeds)          # ascending: 5, 10, 20, ...
colors_sorted = [colors[list(speeds).index(s)] for s in speeds_sorted]
# Reverse both lists
speeds_sorted = speeds_sorted[::-1]
colors_sorted = colors_sorted[::-1]
for i, (color, speed) in enumerate(zip(colors_sorted, speeds_sorted)):
    ax_legend1.hlines(y=i, xmin=0, xmax=1, color=color, lw=6)
    ax_legend1.text(1.2, i, legend_labels_speed.get(speed,f"{int(speed)} km/h"), va='center', fontsize=24)
ax_legend1.set_ylim(-0.5, len(speeds_sorted)-0.5)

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

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_3maps_legends.png", dpi=300, bbox_inches='tight')
plt.show()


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

color_map = {False: '#2ca25f', True: '#de2d26'}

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

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_SpeedingIncidentsYesNo_LegendLagreToSmall.png", dpi=300, bbox_inches='tight')
plt.show()



#%% must also look at desciptive stats of speeding around FB school
# what I can calculate now: percentage of road segments with speeding incidents
# but road segments can be short, so more meaingful if measured based on road segment length
# calculate length per road segment in m

#osm_roads_fbCatchment_speeds.crs # 2192, in meters
osm_roads_fbCatchment_speeds['length_m'] = osm_roads_fbCatchment_speeds.geometry.length
osm_roads_fbCatchment_speeds[['osm_id', 'length_m']].head()

#%% now calculate % of road segments with speeding incidents
columns_to_check = [
    'mm_median_over_maxspeed', 'f_median_over_maxspeed',
    'mm_p85_over_maxspeed', 'f_p85_over_maxspeed'
]

length_percentages = {}

for col in columns_to_check:
    # Drop NaNs for this column
    df = osm_roads_fbCatchment_speeds.dropna(subset=[col])
    
    # Sum lengths by unique value
    summed = df.groupby(col)['length_m'].sum()
    
    # Convert to percentage of total length
    percentages = 100 * summed / summed.sum()
    
    # Store in dictionary
    length_percentages[col] = percentages.sort_index()

# Display results
for col, perc in length_percentages.items():
    print(f"\nColumn: {col}")
    print(perc)


#%% what is the median and 85th percentile speed for these road segments
print(round(osm_roads_fbCatchment_speeds.mm_rep_speed_kmh_median.median(),2))
print(round(osm_roads_fbCatchment_speeds.f_rep_speed_kmh_median.median(),2))
print(round(osm_roads_fbCatchment_speeds.mm_rep_speed_kmh_median.min(),2))
print(round(osm_roads_fbCatchment_speeds.f_rep_speed_kmh_median.min(),2))
print(round(osm_roads_fbCatchment_speeds.mm_rep_speed_kmh_median.max(),2))
print(round(osm_roads_fbCatchment_speeds.f_rep_speed_kmh_median.max(),2))

print('')
print(round(osm_roads_fbCatchment_speeds.mm_rep_speed_kmh_p85.median(),2))
print(round(osm_roads_fbCatchment_speeds.f_rep_speed_kmh_p85.median(),2))
print(round(osm_roads_fbCatchment_speeds.mm_rep_speed_kmh_p85.min(),2))
print(round(osm_roads_fbCatchment_speeds.f_rep_speed_kmh_p85.min(),2))
print(round(osm_roads_fbCatchment_speeds.mm_rep_speed_kmh_p85.max(),2))
print(round(osm_roads_fbCatchment_speeds.f_rep_speed_kmh_p85.max(),2))




#%%
# percentage of vehicles exceeding the legal speed limit by 3km/h in this df
# percentage of vehicles exceeding the 30km/h safe speed
# report 85th percentile speeds
# mean speed on these road segments
# std
# compliance with speed limits
#   +0kmh
#   +5
#   +10
#   +15
# max and min

#but
speeds = pd.read_parquet(r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\FINAL_speed_stats_basedOnTidMedianOnEdge.parquet") # noted in draft on  17th jam 
print(len(speeds))                      # 71,633
print(speeds.osmid_final.nunique())     # 71,633
# --> one record per edge

#%% must find alternaive speed df, more detailed
# one speed per trajectory on segment
# one trajectory = one vehicle 




#%% 
# find trajectory speed per road segment
tid_speed = pd.read_parquet(r'E:\paper2\Figures\RoadNetworkCoverage/final/Speed_TrajReleases_MedianSpeedOnEdge.parquet')
print(len(tid_speed) == tid_speed.osmid_final.nunique()) # want this to be False, should be less nunique() osmid_finals than length of df
print(len(tid_speed)) # 2,466,223
print(tid_speed.osmid_final.nunique()) #71,633
tid_speed.head() # must add speed limit to this df!

#%% this is the speed limit data I used before
print(osm_roads_fbCatchment_speeds.maxspeed_osm.unique()) # why is there still 0 for masxpeed?!
print(osm_roads_fbCatchment_speeds.maxspeed.unique()) # no 0, so base analysis on this column

#%% 
print(osm_roads_fbCatchment_speeds.osm_id.nunique())
print(tid_speed.osmid_final.nunique()) # not the FB catchment yet
#%%
# Convert both to string to avoid mismatches
osm_ids = osm_roads_fbCatchment_speeds['osm_id']
tid_ids = tid_speed['osmid_final']

# Boolean mask: True if tid_speed ID exists in OSM roads
mask = tid_ids.isin(osm_ids)

# How many match?
print(mask.sum(), "out of", len(tid_ids))

# Which ones are missing?
missing = tid_ids[~mask]
print("Missing OSM IDs:", missing.tolist())


#%% adding speed limits
# only keep speed limit and osmid
osm_roads_fbCatchment_speedlimits = osm_roads_fbCatchment_speeds[['osm_id', 'fclass', 'name', 'maxspeed', 'geometry']].copy()
print(len(osm_roads_fbCatchment_speedlimits) == osm_roads_fbCatchment_speedlimits.osm_id.nunique()) # no duplicate osmid, good
osm_roads_fbCatchment_speedlimits = osm_roads_fbCatchment_speedlimits.rename(columns={'osm_id': 'osmid_final'})

#%% prep for merge
tid_speed['osmid_final'] = tid_speed['osmid_final'].astype('int64')
osm_roads_fbCatchment_speedlimits['osmid_final'] = osm_roads_fbCatchment_speedlimits['osmid_final'].astype('int64')

print(tid_speed.osmid_final.dtypes)
print(osm_roads_fbCatchment_speedlimits.osmid_final.dtypes)

#%% add speed limit to trajectory speeds
print(osm_roads_fbCatchment_speedlimits.crs)
print(len(osm_roads_fbCatchment_speedlimits))
print(len(tid_speed))
tid_speed_sl = osm_roads_fbCatchment_speedlimits.merge(tid_speed, on='osmid_final', how='left')
print(len(tid_speed_sl)) # looks good, more than osm_roads_fbCatchment_speedlimits, i.e., we have multiple speeds per osmid
print(type(tid_speed_sl)) 
tid_speed_sl.head()


#%% run stats for Freemans Bay Catchment
# ---------------------------------------------------------------------------
# bar plot of for map-matched and filled trajectories (Freemans Bay and all schools)
# ---------------------------------------------------------------------------
# map-matched speed: 'mm_rep_speed_kmh'
# filled speed: 'f_rep_speed_kmh'
# vehicle on road segment: 'tid_subid'

# percentage of vehicles exceeding the legal speed limit by 3km/h in this df
# percentage of vehicles exceeding the 30km/h safe speed
df = tid_speed_sl.copy()
#speed_col = 'mm_rep_speed_kmh'   
speed_col = 'f_rep_speed_kmh'   

# (a) % of vehicles exceeding the speed limit by ≥ 3 km/h at any time
df['over_limit_3'] = df[speed_col] >= (df['maxspeed'] + 3)

vehicle_over_3 = (
    df.groupby('tid_subid')['over_limit_3']
      .any()
)
pct_over_3 = vehicle_over_3.mean() * 100

# (b) % of vehicles exceeding 30 km/h absolute speed at any time
df['over_30_abs'] = df[speed_col] > 30
vehicle_over_30 = (
    df.groupby('tid_subid')['over_30_abs']
      .any()
)

pct_over_30 = vehicle_over_30.mean() * 100

#mm_pct_over_3 = pct_over_3.copy()
#mm_pct_over_30 = pct_over_30.copy()

f_pct_over_3 = pct_over_3.copy()
f_pct_over_30 = pct_over_30.copy()

#%% results
print(f"mm: vehicles ≥3 km/h over speed limit (any time): {mm_pct_over_3:.1f}%")
print(f"f: vehicles ≥3 km/h over speed limit (any time): {f_pct_over_3:.1f}%")

print(f"mm: vehicles >30 km/h (any time): {mm_pct_over_30:.1f}%")
print(f"f: vehicles >30 km/h (any time): {f_pct_over_30:.1f}%")


#%% 85th percentile speed
mm_85thspeed = tid_speed_sl['mm_rep_speed_kmh'].quantile(0.85)
f_85thspeed = tid_speed_sl['f_rep_speed_kmh'].quantile(0.85)

print(f"mm: 85th percentile speed (any time): {mm_85thspeed:.1f}km/h")
print(f"f: 85th percentile speed {f_85thspeed:.1f}km/h")


#%% bar plot of these
#mm_pct_over_3, f_pct_over_3
#mm_pct_over_30, f_pct_over_30
#mm_85thspeed, f_85thspeed

# %%
import matplotlib.pyplot as plt
import numpy as np

plt.style.use('ggplot')
# choose a color scheme 3-class YlGnBu - colorbrewer
mm_color = '#edf8b1'
# could use '#7fcdbb' for cloaked
f_color  = '#2c7fb8'

metrics = [
    'Vehicles (%)\nexceeding the speed limit\n by at least 3 km/h',
    'Vehicles (%)\nover the safe speed\n(30 km/h)',
    '85th\npercentile speed\n(km/h)'
]

mm_values = [
    mm_pct_over_3,
    mm_pct_over_30,
    mm_85thspeed
]

f_values = [
    f_pct_over_3,
    f_pct_over_30,
    f_85thspeed
]

x = np.arange(len(metrics))
width = 0.35

fig, ax = plt.subplots(figsize=(8, 5))

bars_mm = ax.bar(
    x - width/2, mm_values, width,
    label='map-matched trajectories',
    color=mm_color
)

bars_f = ax.bar(
    x + width/2, f_values, width,
    label='filled trajectories',
    color=f_color
)

ax.set_xticks(x)
ax.set_xticklabels(metrics)
ax.legend()

ax.set_axisbelow(True)
ax.grid(True, axis='y')
ax.grid(False, axis='x')

# -----------------------------
# Add annotations with % or km/h
# -----------------------------
for i, bar in enumerate(bars_mm):
    height = bar.get_height()
    unit = '%' if i < 2 else 'km/h'
    ax.annotate(
        f'{height:.1f}{unit}',
        xy=(bar.get_x() + bar.get_width()/2, height),
        xytext=(0, 3),       # slightly above the bar top
        textcoords='offset points',
        ha='center',
        va='bottom',
        color='black',
        fontsize=9
    )

for i, bar in enumerate(bars_f):
    height = bar.get_height()
    unit = '%' if i < 2 else 'km/h'
    ax.annotate(
        f'{height:.1f}{unit}',
        xy=(bar.get_x() + bar.get_width()/2, height),
        xytext=(0, 3),
        textcoords='offset points',
        ha='center',
        va='bottom',
        color='black',
        fontsize=9
    )

plt.tight_layout()
plt.show()



#%%
# ---------------------------------------------------------------------------
# a table of map-matched vs filled trajectories for all school catchments
# ---------------------------------------------------------------------------
# 'tid_speed_fbCatchment'
# 'mm_rep_speed_kmh
# 'f_rep_speed_kmh'
# 'maxspeed'


# median speed (xy school catchments overall)
# 85th percentile speeds
# standard deviation (and mean speed)
# maximum median speed out of all catchments
# minmimum median speed out of all catchments
# maximum 85th percentile speed out of all catchments
# minmimum 85th percentile out of all catchments
# compliance rate to speed limit +0 km/h
# compliance rate to speed limit +3 km/h
# compliance rate to speed limit +10 km/h
# compliance rate to speed limit +15 km/h

import pandas as pd

# Copy to avoid modifying original
df = tid_speed_sl.copy()

speed_cols = ['mm_rep_speed_kmh', 'f_rep_speed_kmh']

# ------------------------
# 1️⃣ Descriptive statistics
# ------------------------
desc_stats = pd.DataFrame(index=['Median speed','85th percentile speed','Standard deviation','Mean','Maximum','Minimum'])

for col in speed_cols:
    desc_stats[col] = [
        f"{df[col].median():.1f} km/h",
        f"{df[col].quantile(0.85):.1f} km/h",
        f"{df[col].std():.1f} km/h",
        f"{df[col].mean():.1f} km/h",
        f"{df[col].max():.1f} km/h",
        f"{df[col].min():.1f} km/h"
    ]


# ------------------------
# 2️⃣ Compliance statistics
# ------------------------
compliance_metrics = {
    'Compliance rate to speed limit ≤ 0km/h': lambda s: (s <= df['maxspeed']).mean() * 100,
    'Compliance rate to speed limit ≤ +3km/h':    lambda s: (s <= df['maxspeed'] + 3).mean() * 100,
    'Compliance rate to speed limit ≤ +10km/h':   lambda s: (s <= df['maxspeed'] + 10).mean() * 100,
    'Compliance rate to speed limit ≤ +15km/h':   lambda s: (s <= df['maxspeed'] + 15).mean() * 100
}

compliance_stats = pd.DataFrame(index=compliance_metrics.keys())

for col in speed_cols:
    # format as string with 1 decimal + %
    compliance_stats[col] = [f"{func(df[col]):.1f}%" for func in compliance_metrics.values()]

# ------------------------
# 3️⃣ Combine into one table
# ------------------------
summary_table = pd.concat([desc_stats, compliance_stats])

# Optional: round values for readability
summary_table = summary_table.round(2)
summary_table = summary_table.reset_index()
summary_table = summary_table.rename(columns={
    'index': 'Speed metric',  
    'mm_rep_speed_kmh': 'Map-matched trajectories',
    'f_rep_speed_kmh': 'Filled Speed (km/h)'
})

summary_table.to_csv(r'\\tsclient\R\Paper2_LinkingTrajectories\FiguresTables/tid_speed_summary.csv', index=False)
summary_table




#%% MAP THE PROPORTION OF TRAFFIC THAT IS SPEEDING ON EACH ROAD SEGMENt
# map (a) speed limits
# map (b) proportion of map-matched trajectories over speed limit
# map (c) proportion of filled trajectories over speed limit

tid_speed_sl.head()
# must add geometry to these now that I am mapping!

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

#%% compare the speed limits for osmids
print(len(osm_roads_fbCatchment_speeds))
print(len(speeding_prop_osm))

print(osm_roads_fbCatchment_speeds.osm_id.nunique())
print(speeding_prop_osm.osmid_final.nunique())

df1 = osm_roads_fbCatchment_speeds.sort_values('osm_id').reset_index(drop=True)
df2 = speeding_prop_osm.sort_values('osmid_final').reset_index(drop=True)
df1 = df1.rename(columns={'osm_id': 'osmid_final'})

# compare speeds
print(df1['maxspeed'].dtypes)
print(df2['maxspeed'].dtypes)

same_speed = (
    (df1['maxspeed'] == df2['maxspeed']) | 
    (df1['maxspeed'].isna() & df2['maxspeed'].isna())
)

# How many match?
print(same_speed.value_counts()) # all true
# then why is the map showing different on both

#%% look at the histogram too figure out bins!
print(speeding_prop_osm.mm_speeding_pct.max()) # 75
print(speeding_prop_osm.mm_speeding_pct.min()) # 0 
print(speeding_prop_osm.f_speeding_pct.max()) #75
print(speeding_prop_osm.f_speeding_pct.min()) #0




#%% MAPPING
#%% now map NATURAL BREAKS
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
ax_legend1 = inset_axes(
    axes[0], width="5%", height="50%",
    loc='center left', bbox_to_anchor=(-0.15, 0, 1, 1),
    bbox_transform=axes[0].transAxes)
ax_legend1.axis('off')
ax_legend1.text(0, len(speed_limits),
                "Speed limit\nbefore July 2025",
                fontsize=24, fontweight='bold', va='bottom')

#for idx, speed in enumerate(speed_limits[::-1]):
#    color = color_dict_speed[speed]
#    ax_legend1.hlines(y=idx, xmin=0, xmax=1, color=color, lw=6)
#    ax_legend1.text(1.2, idx, f"{int(speed)} km/h", va='center', fontsize=24)
legend_labels_speed = {
    30: "\n30 km/h\n➜90% survival chance",
    50: "\n50 km/h\n➜20% survival chance"
}
for i, (color, speed) in enumerate(zip(colors_sorted, speeds_sorted)):
    ax_legend1.hlines(y=i, xmin=0, xmax=1, color=color, lw=6)
    ax_legend1.text(1.2, i, legend_labels_speed.get(speed,f"{int(speed)} km/h"), va='center', fontsize=24)

ax_legend1.set_ylim(-0.5, len(speed_limits)-0.5)
ax_legend1.set_xlim(0, 1.5)

# -------------------------
# Shared legend for Maps 2 & 3 (% speeding)
# -------------------------
#ax_legend23 = inset_axes(axes[2], width="5%", height="50%", loc='center right', bbox_to_anchor=(0.1, 0, 1, 1), bbox_transform=axes[2].transAxes)
#ax_legend23.axis('off')

# Title slightly above top bin
#ax_legend23.text(0, len(intervals) + 0.3, "% of\nvehicles speeding", fontsize=24, fontweight='bold', va='bottom')

#for idx, iv in enumerate(intervals):
#    left = int(round(iv.left))
#    right = int(round(iv.right))

#    if idx == 0:
#        label = f"{left}–{right}%"
#    else:
#        label = f">{left}–{right}%"

#    color = bin_colors[iv]
#    ax_legend23.hlines(y=idx, xmin=0, xmax=1, color=color, lw=6)
#    ax_legend23.text(1.2, idx, label, va='center', fontsize=24)

#ax_legend23.set_ylim(-0.5, len(intervals)-0.5)
#ax_legend23.set_xlim(0, 1.5)

ax_legend23 = inset_axes(
    axes[2], width="5%", height="50%",
    loc='center right', bbox_to_anchor=(0.1, 0, 1, 1),
    bbox_transform=axes[2].transAxes)
ax_legend23.axis('off')

# Title slightly above top bin
ax_legend23.text(0, len(intervals) + 0.3, "% of\nvehicles speeding",
                 fontsize=24, fontweight='bold', va='bottom')

for idx, iv in enumerate(intervals):
    left = int(round(iv.left))
    right = int(round(iv.right))

    if idx == 0:
        label = f"{left}–{right}%"
    else:
        label = f">{left}–{right}%"

    color = bin_colors[iv]

    # Reverse y-axis order: smallest bin at bottom
    y_pos = len(intervals) - 1 - idx

    ax_legend23.hlines(y=y_pos, xmin=0, xmax=1, color=color, lw=6)
    ax_legend23.text(1.2, y_pos, label, va='center', fontsize=24)

ax_legend23.set_ylim(-0.5, len(intervals)-0.5)
ax_legend23.set_xlim(0, 1.5)

plt.tight_layout()
fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_ProportionOfSpeedingIncidents_legendSmallToLarge.png", dpi=300, bbox_inches='tight') 
plt.show()


#%% same figure, but legends not reversed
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
fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_ProportionOfSpeedingIncidents_legendLargeToSmall.png", dpi=300, bbox_inches='tight') 
plt.show()




#%% find roads within all catchments
# ---------------------------------------------------------------------------
# bar plot of for map-matched and filled trajectories (Freemans Bay and all schools)
# ---------------------------------------------------------------------------
# percentage of vehicles exceeding the legal speed limit by 3km/h in this df
# percentage of vehicles exceeding the 30km/h safe speed
# 85th percentile speed




# ---------------------------------------------------------------------------
# a table of map-matched vs filled trajectories for all school catchments
# ---------------------------------------------------------------------------
# median speed (xy school catchments overall)
# 85th percentile speeds
# standard deviation (and mean speed)
# maximum median speed out of all catchments
# minmimum median speed out of all catchments
# maximum 85th percentile speed out of all catchments
# minmimum 85th percentile out of all catchments
# compliance rate to speed limit +0 km/h
# compliance rate to speed limit +3 km/h
# compliance rate to speed limit +10 km/h
# compliance rate to speed limit +15 km/h
