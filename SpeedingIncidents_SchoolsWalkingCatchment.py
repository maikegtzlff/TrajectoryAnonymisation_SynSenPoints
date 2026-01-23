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

#%% schools
#akl = gpd.read_file(r"e:\paper2\Data\Geometries\AucklandCouncilBoundary\AucklandCouncil.shp")
#akl = akl.to_crs(epsg=4326)
#akl_boundary = akl.geometry.unary_union

# schools as polygon
#import osmnx as ox
#schools = ox.features_from_polygon(akl_boundary, tags={"amenity": "school"})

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

#%%
fb_school = schools[schools['name'] == "Freemans Bay School"]
fb_school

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
with open(r"E:\paper2\Data\SchoolsWalking/unique_osmids_fb.pkl", "wb") as f:
    pickle.dump(unique_osmids_fb, f)

# Load
#with open("unique_osmids_1pt6k.pkl", "rb") as f:
#    loaded_osmids = pickle.load(f)

#print(type(loaded_osmids))  # <class 'numpy.ndarray'>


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



#%% only need the roads witin the walking catchment though
osm_roads_fbCatchment = osm_roads_akl[osm_roads_akl['osm_id'].isin(unique_osmids_fb)]
osm_roads_fbCatchment # 2,087 edges
#%%
osm_roads_fbCatchment = osm_roads_fbCatchment[['osm_id', 'fclass', 'name', 'maxspeed', 'geometry']]
osm_roads_fbCatchment = osm_roads_fbCatchment.rename(columns={'maxspeed': 'maxspeed_osm'})

#%% get trajectory data on these edges
# speeds.columns # osmid_final and a lot of speed calculations, incl maxspeed and over maxpseed
speeds = speeds.rename(columns={'osmid_final': 'osm_id'})

osm_roads_fbCatchment_speeds = osm_roads_fbCatchment.merge(speeds, on='osm_id', how='left')
osm_roads_fbCatchment_speeds

#%% set geometry and crs
osm_roads_fbCatchment_speeds.plot() # can plot whetever attribute I want
# but make sure speeding incidents are based on maxspeed not being 0

#%%
osm_roads_fbCatchment_speeds.maxspeed.unique() # nan and 0
#%% look at 0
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
import matplotlib.patheffects as pe # annotations
from matplotlib.lines import Line2D # lines in legend
import numpy as np
import math


fig, ax = plt.subplots(figsize=(12, 12))

roads = osm_roads_fbCatchment_speeds.copy()
roads['maxspeed'] = roads['maxspeed'].astype('category')
roads['maxspeed'] = roads['maxspeed'].cat.set_categories(
    sorted(roads['maxspeed'].dropna().unique()),
    ordered=True
)

# dropping na speeds for better data vis
speeds = sorted(roads['maxspeed'].dropna().unique())


# Plot schools on top
fb_school.plot(
    ax=ax,
    color='grey',
    markersize=60,
    label='School',
    alpha = 0.5
)

# Get the single school row
#school = fb_school.iloc[0]
# Use an interior point (safer than centroid)
#pt = school.geometry.representative_point()
# Choose label text
#label = school.get('name', 'Primary School')  # fallback if no name column
label = 'Primary \nSchool'

ax.annotate(
    label,
    xy=(pt.x, pt.y),
    xytext=(5, -20),
    textcoords='offset points',
    fontsize=18,
    fontweight='bold',
    color='black',
    ha='left',
    va='bottom',
    path_effects=[pe.withStroke(linewidth=3, foreground='white')],
    alpha = 0.5
)

# Plot the roads (lines)
#ax = roads.plot(ax=ax, column='maxspeed', categorical=True, cmap='YlOrRd', linewidth=2, legend=False)
# highlight Hobson, Franklin and Nelson
highlight_streets = ['Hobson Street', 'Franklin Road', 'Nelson Street']  # example
highlight = roads[roads['name'].isin(highlight_streets)]
other_roads = roads[~roads['name'].isin(highlight_streets)]

# Background roads (dimmed)
other_roads.plot(
    ax=ax,
    column='maxspeed',
    categorical=True,
    cmap='YlOrRd',
    linewidth=2,
    alpha=0.5, # fog effect
    legend=False       
)

highlight.plot(
    ax=ax,
    column='maxspeed',
    categorical=True,
    cmap='YlOrRd',
    linewidth=2,      
    alpha=1 # full opacity
)

# Get unique maxspeeds sorted
speeds = sorted(roads['maxspeed'].dropna().unique())

# Generate colors matching the colormap
colors = plt.cm.YlOrRd(np.linspace(0, 1, len(speeds)))

# Create custom line handles with "km/h"
line_handles = [
    Line2D([0], [0], color=color, lw=3, label=f"{speed} km/h")
    for color, speed in zip(colors, speeds)
]


highlight_merged = highlight.dissolve(by='name')

labels = {
    'Hobson Street': 'motorway ramp',
    'Franklin Road': 'safe speed zone',
    'Nelson Street': 'motorway ramp'
}
# Define custom offsets (in points) for each street
offsets = {
    'Hobson Street': (0, -25),
    'Franklin Road': (10, -10),
    'Nelson Street': (0, 30)  
}

for name, row in highlight_merged.iterrows():
    geom = row.geometry

    if geom.geom_type == 'MultiLineString':
        line = list(geom.geoms)[0]
    else:
        line = geom

    midpoint = line.interpolate(0.5, normalized=True)

    start = line.coords[0]
    end = line.coords[-1]
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    angle = math.degrees(math.atan2(dy, dx))

    # keep labels upright
    if angle > 90:
        angle -= 180
    elif angle < -90:
        angle += 180

    # get custom offset for this street
    xytext = offsets.get(name, (0, 0))  # default (0,0) if not specified

    label = labels.get(name, name)  # default to original name if not in labels dict
    
    ax.annotate(
        label, #name,
        xy=(midpoint.x, midpoint.y),
        xytext=xytext,
        textcoords='offset points',
        fontsize=14,
        #fontweight='bold',
        color='black',
        rotation=angle,
        rotation_mode='anchor',
        ha='center',
        va='center',
        path_effects=[plt.matplotlib.patheffects.withStroke(linewidth=2, foreground='white')]
    )


# Add the legend manually
ax.legend(handles=line_handles, title='speed limit before July 2025',
    fontsize=18,        # font size for the legend labels
    title_fontsize=20,   # font size for the legend title
    loc='upper center',  # position reference
    bbox_to_anchor=(0.5, -0.05),  # x=0.5 (center), y=-0.05 (just below the axes)
    ncol=len(line_handles),        # all legend items in one row
    frameon=False                 # optional, remove the box
)

ax.set_axis_off()
ax.set_title('Roads within 1.3km walking distance to school', fontsize=18, fontweight='bold')

fig.savefig(r"E:\paper2\Figures\RoadNetworkCoverage\final/FreemansBay_Speedlimits.png", dpi=300, bbox_inches='tight') 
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




#%% must also look at desciptive stats of speeding around FB school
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