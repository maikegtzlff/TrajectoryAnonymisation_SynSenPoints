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

