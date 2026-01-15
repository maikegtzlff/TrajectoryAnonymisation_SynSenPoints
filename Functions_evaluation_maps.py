#%% function for mapping change in speed (%)
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec

def plot_speedchange_maps(
    gdf,
    top_col,
    bl_col,
    br_col,
    statspeed, 
    bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    save_path=None,
    no_change_color="#f5f5f5"
):
    """
    Plot a three-map layout with a top speed map and two bottom maps showing differences.

    Parameters
    ----------
    gdf : GeoDataFrame
        GeoDataFrame with line geometries and speed columns.
    top_col : str
        Column name for top map speeds.
    bl_col : str
        Column name for bottom-left change map.
    br_col : str
        Column name for bottom-right change map.
    bottom_legend_title : str, optional
        Title for the bottom maps legend.
    save_path : str or None, optional
        If provided, saves the figure to this path.
    no_change_color : str, optional
        Color to use for "no change" bin in bottom maps (default: "red").
    """
    # -------------------
    # Top map: classify speeds
    # -------------------
    speed_bins = [0, 5, 20, 30, 50, 70, 80, 110, float("inf")]
    speed_labels = [
        "0 to 5",
        ">5 to 20",
        ">20 to 30",
        ">30 to 50",
        ">50 to 70",
        ">70 to 80",
        ">80 to 110",
        ">110"
    ]
    
    gdf["speed_class"] = pd.cut(
        gdf[top_col],
        bins=speed_bins,
        labels=speed_labels,
        include_lowest=True
    )

    # viridis color ramp
    n_classes = len(speed_labels)
    viridis = mpl.cm.get_cmap("viridis", n_classes)
    speed_colors = {label: viridis(i) for i, label in enumerate(speed_labels)}

    # -------------------
    # Figure layout
    # -------------------
    fig = plt.figure(figsize=(18, 14))
    gs = GridSpec(2, 4, height_ratios=[2.2, 1.5], wspace=0.05, hspace=0.15)

    ax_top = fig.add_subplot(gs[0, :3])
    ax_bl1 = fig.add_subplot(gs[1, :2])
    ax_bl2 = fig.add_subplot(gs[1, 2:])

    # -------------------
    # Top map: base and speed layers
    # -------------------
    gdf.plot(ax=ax_top, color="lightgrey", linewidth=0.3, alpha=1, zorder=1)

    for label, color in speed_colors.items():
        subset = gdf[gdf["speed_class"] == label]
        subset.plot(ax=ax_top, color=color, linewidth=1.4, zorder=2)

    # Legend
    base_patch = mpatches.Patch(color="lightgrey", label="no data")
    speed_patches = [mpatches.Patch(color=speed_colors[label], label=label) for label in speed_labels]

    legend = ax_top.legend(
        handles=[base_patch] + speed_patches,
        title=f"{statspeed} speed (km/h)",
        loc="center right",
        bbox_to_anchor=(1.15, 0.5),
        fontsize=16,          # legend item text
        title_fontsize=18     # legend title
    )



    # -------------------
    # Annotate legend
    # -------------------
    highlight_labels = [">20 to 30", ">30 to 50", ">50 to 70", ">110"]
    callout_text = {
        ">20 to 30": "90% chance of survival at 30km/h",
        ">30 to 50": "20% chance of survival at 50km/h",
        ">50 to 70": "0% chance of survival at 60km/h",
        ">110": "over the legal speed limit"
    }

    fig.canvas.draw()
    legend_texts = legend.get_texts()
    for text in legend_texts:
        label = text.get_text()
        if label in highlight_labels:
            bbox = text.get_window_extent(renderer=fig.canvas.get_renderer())
            bbox_fig = bbox.transformed(fig.transFigure.inverted())
            ax_top.annotate(
                callout_text[label],
                xy=(bbox_fig.x1, bbox_fig.y0 + bbox_fig.height / 2),
                xytext=(bbox_fig.x1 + 0.04, bbox_fig.y0 + bbox_fig.height / 2),
                xycoords=fig.transFigure,
                textcoords=fig.transFigure,
                fontsize=16,
                ha="left",
                va="center",
                arrowprops=dict(arrowstyle="->", lw=1),
                zorder=100
            )
    ax_top.set_title(f"{statspeed} map-matched speed", fontsize=16)
    ax_top.set_axis_off()

    # -------------------
    # Bottom-left map
    # -------------------
    gdf.plot(ax=ax_bl1, color="lightgrey", linewidth=0.3, alpha=1, zorder=1)

    bins = [-np.inf, -10, -5, 0, 0.00001, 5.00001, 10, np.inf]
    labels = ["-10 and greater", "-10 to <-5", "-5 to <0", "no change", ">0 to 5", ">5 to 10", ">10 and greater"]
    colors = ["#8c510a", "#d8b365", "#f6e8c3", no_change_color, "#c7eae5", "#5ab4ac", "#01665e"]

    gdf[f"{bl_col}_class"] = pd.cut(gdf[bl_col], bins=bins, labels=labels, include_lowest=True)

    for label, color in zip(labels, colors):
        subset = gdf[gdf[f"{bl_col}_class"] == label]
        subset.plot(ax=ax_bl1, color=color, linewidth=1.5, alpha=0.8, zorder=2)

    ax_bl1.set_axis_off()
    ax_bl1.set_title("After cloaking", fontsize=12)

    # -------------------
    # Bottom-right map
    # -------------------
    gdf.plot(ax=ax_bl2, color="lightgrey", linewidth=0.3, alpha=1)

    gdf[f"{br_col}_class"] = pd.cut(gdf[br_col], bins=bins, labels=labels, include_lowest=True)

    for label, color in zip(labels, colors):
        subset = gdf[gdf[f"{br_col}_class"] == label]
        subset.plot(ax=ax_bl2, color=color, linewidth=1.5, alpha=0.8, zorder=2)

    ax_bl2.set_axis_off()
    ax_bl2.set_title("After filling cloaking gaps", fontsize=12)

    # -------------------
    # Bottom maps legend
    # -------------------
    patches = [mpatches.Patch(color=c, label=l) for c, l in zip(colors, labels)]
    fig.legend(
        handles=patches,
        title=bottom_legend_title,
        loc="lower center",
        ncol=len(labels),
        fontsize=12,
        title_fontsize=14,
        bbox_to_anchor=(0.5, 0.02),
        frameon=False
    )

    # -------------------
    # Save if requested
    # -------------------
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    plt.show()




#%% function for change in kmh
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec

# For natural breaks
try:
    import mapclassify
except ImportError:
    mapclassify = None

def plot_speedchangeKmh_maps(
    gdf,
    top_col,
    bl_col,
    br_col,
    statspeed="median",
    classification_method="manual",  # manual, quantiles, naturalbreaks
    bl_manual=None,
    br_manual=None,
    bottom_legend_title="Change (%) in speed compared to map-matched trajectories",
    save_path=None,
    no_change_color="#f5f5f5"
):
    """
    Plot a top speed map and two bottom change maps with flexible classification.
    """
    
    # -------------------
    # Top map: median speed
    # -------------------
    speed_bins = [0, 5, 20, 30, 50, 70, 80, 110, float("inf")]
    speed_labels = ["0 to 5", ">5 to 20", ">20 to 30", ">30 to 50",
                    ">50 to 70", ">70 to 80", ">80 to 110", ">110"]
    
    gdf["speed_class"] = pd.cut(gdf[top_col], bins=speed_bins, labels=speed_labels, include_lowest=True)
    viridis = mpl.cm.get_cmap("viridis", len(speed_labels))
    speed_colors = {label: viridis(i) for i, label in enumerate(speed_labels)}
    
    # -------------------
    # Figure layout
    # -------------------
    fig = plt.figure(figsize=(18, 14))
    gs = GridSpec(2, 4, height_ratios=[2.2, 1.5], wspace=0.05, hspace=0.15)
    ax_top = fig.add_subplot(gs[0, :3])
    ax_bl1 = fig.add_subplot(gs[1, :2])
    ax_bl2 = fig.add_subplot(gs[1, 2:])
    
    # Top map
    gdf.plot(ax=ax_top, color="lightgrey", linewidth=0.3, alpha=1, zorder=1)
    for label, color in speed_colors.items():
        gdf[gdf["speed_class"] == label].plot(ax=ax_top, color=color, linewidth=1.4, zorder=2)
    
    base_patch = mpatches.Patch(color="lightgrey", label="no data")
    speed_patches = [mpatches.Patch(color=speed_colors[label], label=label) for label in speed_labels]
    ax_top.legend(handles=[base_patch]+speed_patches, title=f"{statspeed} speed (km/h)",
                  loc="center right", bbox_to_anchor=(1.15,0.5), fontsize=16, title_fontsize=18)
    ax_top.set_title(f"{statspeed} map-matched speed", fontsize=16)
    ax_top.set_axis_off()
    
    # -------------------
    # Helper: classify column
    # -------------------
    def classify_column(series, method="manual", manual=None, combined_series=None):
        valid_series = series.dropna()
        if method=="manual":
            cls_series = pd.cut(series, bins=manual['bins'], labels=manual['labels'], include_lowest=True)
            colors = manual['colors']
            labels = manual['labels']
        elif method=="quantiles":
            n_classes = 6
            if combined_series is not None:
                combined_series = combined_series.dropna()
            else:
                combined_series = valid_series
            quantiles = np.linspace(0,1,n_classes+1)
            bins = np.unique(combined_series.quantile(quantiles).values)
            n_actual = len(bins)-1
            cls_series = pd.cut(series, bins=bins, labels=[f"{round(bins[i],1)} to {round(bins[i+1],1)}" 
                                                          for i in range(n_actual)], include_lowest=True)
            # divergent color ramp (brown->grey->blue/green)
            cmap = mpl.cm.get_cmap("PiYG", n_actual)
            colors = [cmap(i/(n_actual-1)) for i in range(n_actual)]
            labels = [f"{round(bins[i],1)} to {round(bins[i+1],1)}" for i in range(n_actual)]
        elif method=="naturalbreaks":
            if mapclassify is None:
                raise ImportError("mapclassify is required for natural breaks")
            n_classes = 6
            if combined_series is not None:
                combined_series = combined_series.dropna()
            classifier = mapclassify.NaturalBreaks(combined_series, k=n_classes)
            bins = np.unique(np.concatenate(([combined_series.min()-1e-6], classifier.bins)))
            n_actual = len(bins)-1
            cls_series = pd.cut(series, bins=bins, labels=[f"{round(bins[i],1)} to {round(bins[i+1],1)}"
                                                          for i in range(n_actual)], include_lowest=True)
            # divergent color ramp
            cmap = mpl.cm.get_cmap("PiYG", n_actual)
            colors = [cmap(i/(n_actual-1)) for i in range(n_actual)]
            labels = [f"{round(bins[i],1)} to {round(bins[i+1],1)}" for i in range(n_actual)]
        return cls_series, colors, labels

    # -------------------
    # Combine bottom columns for quantiles/naturalbreaks
    # -------------------
    combined_bottom = None
    if classification_method in ["quantiles","naturalbreaks"]:
        combined_bottom = pd.concat([gdf[bl_col], gdf[br_col]]).dropna()
    
    bl_series, bl_colors, bl_labels = classify_column(gdf[bl_col], method=classification_method,
                                                     manual=bl_manual, combined_series=combined_bottom)
    br_series, br_colors, br_labels = classify_column(gdf[br_col], method=classification_method,
                                                     manual=br_manual, combined_series=combined_bottom)
    
    gdf[f"{bl_col}_class"] = bl_series
    gdf[f"{br_col}_class"] = br_series
    
    # -------------------
    # Bottom maps plotting
    # -------------------
    for ax, col_class, title, colors in zip(
        [ax_bl1, ax_bl2],
        [f"{bl_col}_class", f"{br_col}_class"],
        ["After cloaking", "After filling cloaking gaps"],
        [bl_colors, br_colors]
    ):
        gdf.plot(ax=ax, color="lightgrey", linewidth=0.3, alpha=1, zorder=1)
        cls_labels = gdf[col_class].cat.categories
        for i, label in enumerate(cls_labels):
            subset = gdf[gdf[col_class]==label]
            subset.plot(ax=ax, color=colors[i], linewidth=1.5, alpha=0.8, zorder=2)
        ax.set_axis_off()
        ax.set_title(title, fontsize=12)
    
    # Legend for bottom maps
    patches = [mpatches.Patch(color=c, label=l) for c,l in zip(bl_colors, bl_labels)]
    fig.legend(handles=patches, title=bottom_legend_title, loc="lower center",
               ncol=len(patches), fontsize=12, title_fontsize=14, bbox_to_anchor=(0.5,0.02),
               frameon=False)
    
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
    
    plt.show()






#%% now map changes in speeding incidents