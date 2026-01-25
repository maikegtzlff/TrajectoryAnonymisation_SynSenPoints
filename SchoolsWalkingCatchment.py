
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

#%%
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


#%% look at these max speeds in QGIS, what is the speed limit next to the school? 15? this is not what the news say
fb_school.to_parquet(r"E:\paper2\Data\SchoolsWalking/fb_school.parquet")
fb_catchment_roads.to_parquet(r"E:\paper2\Data\SchoolsWalking/fb_catchment_roads.parquet")


#%% must narrow it down to smaller case study area
import pandas as pd
speeds = pd.read_parquet(r"e:\paper2\Figures\RoadNetworkCoverage\Median_tidSpeedOnEdge\FINAL_speed_stats_basedOnTidMedianOnEdge.parquet") # noted in draft on  17th jam 

import geopandas as gpd
# roads isthmus gdf
osm_roads_akl = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus.gpkg')
osm_roads_akl["osm_id"] = osm_roads_akl["osm_id"].astype("int64")
osm_roads_akl.to_crs(2193, inplace=True) 
osm_roads_akl.head()

#%% roads isthmus - new speed limits downloaded Jan 26
osm_roads_akl_2026 = gpd.read_file(r'e:\paper2\Figures\RoadNetworkCoverage\Geofabrik_roads_isthmus_Jan26.gpkg')
osm_roads_akl_2026 = osm_roads_akl_2026[osm_roads_akl_2026["osm_id"].notna()]
osm_roads_akl_2026["osm_id"] = osm_roads_akl["osm_id"].astype("int64")

osm_roads_akl_2026.to_crs(2193, inplace=True) 

osm_roads_akl_2026_geom = osm_roads_akl_2026[['osm_id', 'name', 'maxspeed', 'geometry']]
osm_roads_akl_2026 = osm_roads_akl_2026[['osm_id', 'name', 'maxspeed']]
osm_roads_akl_2026.dtypes

#%% rename maxspeed and add to other df
# Rename a single column
osm_roads_akl_2026 = osm_roads_akl_2026.rename(columns={"maxspeed": "maxspeed_26", "name": "name_26"})
osm_roads_akl = osm_roads_akl.merge(osm_roads_akl_2026, on=['osm_id'], how='left')

#osm_roads_akl[osm_roads_akl.maxspeed_26.isna()] # must be the ones where osmid and road do not match
# 17376 

#%% osmid are the same, but are road names
print(osm_roads_akl[['name', 'name_26']].dtypes)                                # both object
print(osm_roads_akl)                                                            # 51,777 
print(len(osm_roads_akl[osm_roads_akl['name'] != osm_roads_akl['name_26']]))    # 51,278
# nearly all names are not a match
osm_roads_akl_names = osm_roads_akl[
    (osm_roads_akl['name'] != osm_roads_akl['name_26']) &
    ~(osm_roads_akl['name'].isna() & osm_roads_akl['name_26'].isna())
]

osm_roads_akl_names[['osm_id', 'name', 'name_26']]                              # 17,376 
# Ngaiwi Street vs Ngāiwi Street
# but also Park Edge Terrace vs  Saint Marks Road
# they seem to have shifted by one row?

#%% map these messed up osmids individually
osm_roads_akl_names_list = osm_roads_akl_names.osm_id.unique()
osm_roads_akl_osmid = osm_roads_akl[osm_roads_akl['osm_id'].isin(osm_roads_akl_names_list)]
osm_roads_akl_2026_geom_osmid = osm_roads_akl_2026_geom[osm_roads_akl_2026_geom['osm_id'].isin(osm_roads_akl_names_list)] # must inlcude geometry

#%%
import numpy as np

random_osmid = np.random.choice(osm_roads_akl_osmid['osm_id'].unique())
print(random_osmid)

gdf_2025 = osm_roads_akl_osmid[
    osm_roads_akl_osmid['osm_id'] == random_osmid
]

gdf_2026 = osm_roads_akl_2026_geom_osmid[
    osm_roads_akl_2026_geom_osmid['osm_id'] == random_osmid
]

gdf_2025 = gdf_2025.to_crs(epsg=3857)
gdf_2026 = gdf_2026.to_crs(epsg=3857)

import matplotlib.pyplot as plt
import contextily as ctx

fig, ax = plt.subplots(figsize=(10, 10))

# Old geometry
gdf_2025.plot(
    ax=ax,
    color='blue',
    linewidth=4,
    alpha=1,
    label='osm 2025'
)

# New geometry
gdf_2026.plot(
    ax=ax,
    color='red',
    linewidth=4,
    alpha=1,
    label='osm 2026'
)

# Basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

ax.set_title(f"osm_id = {random_osmid}", fontsize=14)
ax.legend()
ax.set_axis_off()

plt.show() # very different geometries for the same osmid!


#%% are there differences in maxspeed
#%% change in speed limit in km/h
# how to hanlde 0 maxpseed after? -> missing value
# 0 represents na
osm_roads_akl['maxspeed'] = osm_roads_akl['maxspeed'].replace(0, np.nan)
osm_roads_akl['maxspeed_26'] = osm_roads_akl['maxspeed_26'].replace(0, np.nan)


#sm_roads_akl['maxspeed_updated'] = osm_roads_akl['maxspeed'] != osm_roads_akl['maxspeed_26'] 
osm_roads_akl['maxspeed_updated'] = np.where(
    osm_roads_akl['maxspeed_26'].isna(),  # condition: maxspeed_26 is missing
    "missing speed limit",                 # value if True
    osm_roads_akl['maxspeed'].fillna(-999) != osm_roads_akl['maxspeed_26'].fillna(-999)  # value if False
)

print(osm_roads_akl['maxspeed_updated'].unique())

osm_roads_akl['maxspeed_change'] = osm_roads_akl['maxspeed_26'] - osm_roads_akl['maxspeed']
osm_roads_akl[['name', 'maxspeed_updated', 'maxspeed_change', 'maxspeed', 'maxspeed_26']].head(500)




#%% 1.3k catchment edgsm_roads_akl_2026[['osm_id', 'maxpseed']]es Freemans Bay
import pickle
with open("E:\paper2\Data\SchoolsWalking/unique_osmids_fb.pkl", "rb") as f:
    unique_osmids_fb = pickle.load(f)

print(len(osm_roads_akl))
fb_catchment_roads = osm_roads_akl[osm_roads_akl['osm_id'].isin(unique_osmids_fb)]
print(len(fb_catchment_roads))

print(fb_catchment_roads['maxspeed_updated'].unique())

fb_catchment_roads.head()

#%% why does one habe na and the other doesn't
print(fb_catchment_roads.maxspeed.isna().any()) # has na, are these simplu  not shown on the map for better clarity?
# cannot identify speeding incident if no speed limit is given...
print(fb_catchment_roads.maxspeed_26.isna().any())

#%%  prep for mapping
akl = gpd.read_file(r"e:\paper2\Data\Geometries\AucklandCouncilBoundary\AucklandCouncil.shp")
akl = akl.to_crs(epsg=4326)

akl_boundary = akl.geometry.unary_union

# schools as polygon
import osmnx as ox

schools = ox.features_from_polygon(
    akl_boundary,
    tags={"amenity": "school"}
)


#%% school as polygon
fb_school = schools[schools['name'] == "Freemans Bay School"]
fb_school = fb_school.reset_index(drop=False)
fb_school

#%%
fb_school[["osmid", "name", "geometry"]].to_file(r"\\tsclient\R\Paper2_LinkingTrajectories\Data\extraData\osm_school_amenity\Schools_Auckland_FreemansBay_Poly.shp")
#%%
fb_school = fb_school.to_crs(2193)
fb_school.crs

#%% roads to map 
print(fb_catchment_roads.crs)

fb_catchment_roads.fclass.unique()
#array(['secondary', 'tertiary', 'residential', 'primary', 'service',
#       'secondary_link', 'living_street', 'primary_link', 'busway',
#       'unclassified', 'tertiary_link', 'pedestrian'], dtype=object)


#%% look at these roads, which ones are Hobson and Nelson
sorted([n for n in roads.name.unique() if n is not None])
#'Hobson Street'
# 'Franklin Road'
# 'Nelson Street'

#%%
osm_roads_akl_streets = osm_roads_akl[osm_roads_akl['name'].isin(highlight_streets)]
osm_roads_akl_streets[['name', 'maxspeed_updated', 'maxspeed_change', 'maxspeed', 'maxspeed_26']]
# shows missing speed updated as True when new speed is missing




#%% mapping
# could add a layer of different distances? but might be tricky. stick with 1.3km catchment for now - well justified in literature
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe # annotations
from matplotlib.lines import Line2D # lines in legend
import numpy as np

fig, ax = plt.subplots(figsize=(12, 12))

roads = fb_catchment_roads.copy()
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
    alpha=0.3, # fog effect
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

import math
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
ax.legend(handles=line_handles, title='Speed Limit before July 2025',
    fontsize=18,        # font size for the legend labels
    title_fontsize=20,   # font size for the legend title
    loc='upper center',  # position reference
    bbox_to_anchor=(0.5, -0.05),  # x=0.5 (center), y=-0.05 (just below the axes)
    ncol=len(line_handles),        # all legend items in one row
    frameon=False                 # optional, remove the box
)

ax.set_axis_off()
ax.set_title('Roads within 1.3km walking distance to school', fontsize=18, fontweight='bold')

plt.show()


#%% new speed limits
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe # annotations
from matplotlib.lines import Line2D # lines in legend
import numpy as np

fig, ax = plt.subplots(figsize=(12, 12))

roads = fb_catchment_roads.copy()
roads['maxspeed_26'] = roads['maxspeed_26'].astype('category')
roads['maxspeed_26'] = roads['maxspeed_26'].cat.set_categories(
    sorted(roads['maxspeed_26'].dropna().unique()),
    ordered=True
)

# dropping na speeds for better data vis
speeds = sorted(roads['maxspeed_26'].dropna().unique())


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
    column='maxspeed_26',
    categorical=True,
    cmap='YlOrRd',
    linewidth=2,
    alpha=0.3, # fog effect
    legend=False       
)

highlight.plot(
    ax=ax,
    column='maxspeed_26',
    categorical=True,
    cmap='YlOrRd',
    linewidth=2,      
    alpha=1 # full opacity
)

# Get unique maxspeeds sorted
speeds = sorted(roads['maxspeed_26'].dropna().unique())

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

import math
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
ax.legend(handles=line_handles, title='Speed Limit before July 2025',
    fontsize=18,        # font size for the legend labels
    title_fontsize=20,   # font size for the legend title
    loc='upper center',  # position reference
    bbox_to_anchor=(0.5, -0.05),  # x=0.5 (center), y=-0.05 (just below the axes)
    ncol=len(line_handles),        # all legend items in one row
    frameon=False                 # optional, remove the box
)

ax.set_axis_off()
ax.set_title('Roads within 1.3km walking distance to school', fontsize=18, fontweight='bold')

plt.show()



#%% change in speed limit - binary
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# Copy the roads df
roads = fb_catchment_roads.copy()
roads = roads.dropna(subset=['maxspeed', 'maxspeed_26'], how='all')
# Define boolean column
# Map colors manually
roads['color'] = roads['maxspeed_updated'].map({'True': 'red', 'False': 'black', 'missing speed limit': 'grey'})

# Start figure
fig, ax = plt.subplots(figsize=(12, 12))

# Plot roads
roads.plot(
    ax=ax,
    color=roads['color'],
    linewidth=2
)

# plot schools
pt = fb_school.geometry.representative_point().iloc[0]
fb_school.plot(ax=ax, color='grey', markersize=60, alpha=0.5)

# Custom legend
line_handles = [
    Line2D([0], [0], color='red', lw=3, label='True'),
    Line2D([0], [0], color='black', lw=3, label='False'),
    Line2D([0], [0], color='grey', lw=3, label='No data after July 2025')
]

ax.legend(
    handles=line_handles,
    title='updated speed limit',
    fontsize=16,
    title_fontsize=18,
    loc='upper center',
    bbox_to_anchor=(0.5, -0.05),
    ncol=2,
    frameon=False
)

ax.set_axis_off()
ax.set_title(
    'Roads within 1.3km walking distance to school',
    fontsize=18,
    fontweight='bold'
)

plt.show()



#%%
roads[roads['name']=='Wellington Street'][['osm_id', 'name', 'maxspeed', 'maxspeed_26', 'maxspeed_updated', 'maxspeed_change']]


# maxspeed new says 50
#%%  have osmids changed?! 
# Ensure CRS match
osm_roads_akl_2026 = osm_roads_akl_2026.to_crs(osm_roads_akl.crs)

# Merge
df1 = osm_roads_akl[['osm_id', 'geometry']].rename(columns={'geometry': 'geom_2025'})
df2 = osm_roads_akl_2026[['osm_id', 'geometry']].rename(columns={'geometry': 'geom_2026'})
merged = pd.merge(df1, df2, on='osm_id', how='inner')

# Compare geometries with tolerance
merged['geometry_same'] = merged.apply(
    lambda row: row['geom_2025'].almost_equals(row['geom_2026'], decimal=1),
    axis=1
)

# Check which rows differ
changed = merged[~merged['geometry_same']]
print(changed)


#%%
import geopandas as gpd
import contextily as ctx
import matplotlib.pyplot as plt

# Pick 5 changed osm_ids
sample_changed = changed['osm_id'].head(1)

# Select those rows from the merged GeoDataFrame
sample_gdf = merged[merged['osm_id'].isin(sample_changed)]

# Create GeoDataFrames for old and new geometries
gdf_old = gpd.GeoDataFrame(sample_gdf, geometry='geom_2025', crs=osm_roads_akl.crs)
gdf_new = gpd.GeoDataFrame(sample_gdf, geometry='geom_2026', crs=osm_roads_akl.crs)

# Reproject to Web Mercator for basemap
gdf_old = gdf_old.to_crs(epsg=3857)
gdf_new = gdf_new.to_crs(epsg=3857)

# Plot
fig, ax = plt.subplots(figsize=(12, 12))
gdf_old.plot(ax=ax, color='blue', linewidth=6, alpha=0.3, label='Old Geometry')
gdf_new.plot(ax=ax, color='red', linewidth=3, alpha=0.3, label='New Geometry')

# Add basemap
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

# Legend and clean up
ax.legend()
ax.set_axis_off()
plt.show()





#%% map wellington street
import contextily as ctx
import matplotlib.pyplot as plt

# Select the road(s)
wellingtonSt = roads[roads['name'] == 'Wellington Street']

# Reproject to Web Mercator for basemap
wellingtonSt = wellingtonSt.to_crs(epsg=3857)

# Plot
ax = wellingtonSt.plot(figsize=(10, 10), color='red', linewidth=2, alpha=0.7)

# Add basemap using a provider that exists
ctx.add_basemap(ax, source=ctx.providers.CartoDB.Positron)

# Optional: remove axis
ax.set_axis_off()

plt.show()

#%% but problem is that qgis shows speed as 30 on Wellington Street, but not here
wellingtonSt26 = osm_roads_akl_2026[osm_roads_akl_2026['name']=='Wellington Street']
wellingtonSt25 = osm_roads_akl_2026[osm_roads_akl['name']=='Wellington Street']
print(wellingtonSt26.maxspeed.unique()) # 2026 has no 50
print(wellingtonSt25.maxspeed.unique()) # 2025 has 50



#%% diff in kmh
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import pandas as pd

# Copy your roads df
roads = fb_catchment_roads.copy()
roads = roads.dropna(subset=['maxspeed', 'maxspeed_26'], how='all')

# Define bins and labels
bins = [-np.inf, -40, -30, -10, 0, 10, 30, 40, 50, 70]
labels = [
    "<-30 to -40",
    "<-10 to -30",
    "<0 to -10",
    "0",
    ">0 to 10",
    ">10 to 30",
    ">30 to 40",
    ">40 to 50",
    ">50 to 70"
]

# Bin the maxspeed_change column
roads['change_cat'] = pd.cut(
    roads['maxspeed_change'],
    bins=bins,
    labels=labels,
    include_lowest=True
)

# Assign 'No data' for NaNs
roads['change_cat'] = roads['change_cat'].cat.add_categories('No data')
roads['change_cat'] = roads['change_cat'].fillna('No data')

# Better contrasting colors
colors_dict = {
    "<-30 to -40": '#313695',   # dark blue
    "<-10 to -30": '#4575b4',
    "<0 to -10": '#91bfdb',
    "0": 'black',               # unchanged
    ">0 to 10": '#fee08b',      # lighter orange
    ">10 to 30": '#fdae61',
    ">30 to 40": '#f46d43',
    ">40 to 50": '#d73027',
    ">50 to 70": '#a50026',     # lighter than before for contrast
    "No data": 'lightgrey'
}

roads['color'] = roads['change_cat'].map(colors_dict)

# --- Plot ---
fig, ax = plt.subplots(figsize=(12, 12))
roads.plot(ax=ax, color=roads['color'], linewidth=2)

# Plot school
pt = fb_school.geometry.representative_point().iloc[0]
fb_school.plot(ax=ax, color='grey', markersize=60, alpha=0.5)

# Custom legend
line_handles = [Line2D([0], [0], color=c, lw=3, label=l) for l, c in colors_dict.items()]
ax.legend(handles=line_handles, title='Maxspeed Change',
          fontsize=16, title_fontsize=18, loc='upper center',
          bbox_to_anchor=(0.5, -0.05), ncol=5, frameon=False)

ax.set_axis_off()
ax.set_title('Roads within 1.3km walking distance to school',
             fontsize=18, fontweight='bold')

plt.show()


