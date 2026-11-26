"""Render the north-up Lake Hood poster as a static PNG and SVG."""
import geopandas as gpd
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgba
from matplotlib.patches import FancyArrowPatch, PathPatch, Polygon as ArtPolygon
from matplotlib.path import Path as DrawPath
from shapely.geometry import Point
from shapely.geometry.polygon import orient

from prepare import CRS, ROOT

BACKGROUND = "#D7DFCB"
WATER = "#164B63"
SHORE = "#103B45"
INK = "#183444"
WHITE = "#EEF7FA"
ORANGE = "#EFA15D"
FONT_DIR = ROOT.parent / "day25-is-this-a-map" / "assets" / "fonts"
SERIF = FontProperties(fname=FONT_DIR/"eb-garamond.ttf")
SANS = FontProperties(fname=FONT_DIR/"noto.ttf")


def add_water(ax, geometry):
    rings = [orient(geometry, sign=1).exterior, *orient(geometry, sign=1).interiors]
    paths = [DrawPath(ring.coords, [DrawPath.MOVETO] +
                      [DrawPath.LINETO]*(len(ring.coords)-2) + [DrawPath.CLOSEPOLY])
             for ring in rings]
    ax.add_patch(PathPatch(DrawPath.make_compound_path(*paths), fc=WATER, ec=SHORE,
                           lw=.72, joinstyle="round", zorder=2))


def context_alpha(x,y,water):
    edge = min(x+1260,1260-x,y+805,875-y)
    return float(np.clip(edge/210,0,1)*np.clip((171-water.distance(Point(x,y)))/132,0,1))


def add_context(ax,data,water):
    gray = "#718276"
    segments, colors = [], []
    for geom in data.loc[data.kind=="road","geometry"]:
        coords = np.asarray(geom.segmentize(12).coords)
        for a,b in zip(coords,coords[1:]):
            alpha = .72*context_alpha(*((a+b)/2),water)
            segments.append([a,b])
            colors.append(to_rgba(gray,alpha))
    ax.add_collection(LineCollection(segments,colors=colors,linewidths=1.05,zorder=1))
    for geom in data.loc[data.kind=="hangar","geometry"]:
        alpha = .68*context_alpha(geom.centroid.x,geom.centroid.y,water)
        ax.fill(*geom.exterior.xy,fc=gray,ec="none",alpha=alpha,zorder=1)


def floatplane(ax, x, y, width):
    """Draw an original side profile with a high wing, struts and two staggered floats."""
    def polygon(points, color, z=11):
        pts=np.asarray(points)*width+[x,y]
        ax.add_patch(ArtPolygon(pts,closed=True,fc=color,ec="none",zorder=z))

    def stroke(points, color=INK, weight=1.5):
        pts=np.asarray(points)*width+[x,y]
        ax.plot(*pts.T,color=color,lw=weight,solid_capstyle="round",zorder=12)

    # The far float is slightly higher and aft, as in a shallow three-quarter side view.
    polygon([(-.39,-.24),(.25,-.24),(.37,-.19),(.33,-.26),(.24,-.29),
             (-.39,-.29),(-.44,-.26)], "#8C9C9F")
    stroke([(-.23,.02),(-.16,-.24)])
    stroke([(.19,.03),(.27,-.22)])
    polygon([(-.31,-.305),(.34,-.305),(.45,-.25),(.41,-.323),
             (.32,-.352),(-.30,-.352),(-.36,-.327)], ORANGE,13)
    polygon([(-.50,.075),(-.43,.083),(-.47,.26),(-.41,.26),(-.29,.105),
             (-.15,.122),(-.070,.213),(.20,.213),(.30,.145),(.43,.128),
             (.49,.081),(.425,.028),(.24,.018),(-.18,.041),(-.48,.041)], INK)
    polygon([(-.07,.185),(.18,.185),(.245,.145),(-.11,.145)], BACKGROUND,12)
    polygon([(-.21,.231),(.23,.231),(.34,.211),(-.10,.211)], INK,13)
    stroke([(.112,.207),(.018,.047)])
    stroke([(.513,.142),(.513,.013)], INK,1.25)
    stroke([(.474,.081),(.513,.081)], INK,1.4)


def primary_lane(ax,line):
    """Center one real painted dash on the annotation anchor."""
    anchor = line.length/2
    dash, period = 63.0, 99.0
    for shift in range(-int(anchor/period)-1,int(anchor/period)+2):
        center = anchor + shift*period
        start, end = max(0,center-dash/2), min(line.length,center+dash/2)
        if end>start:
            segment=[line.interpolate(start),line.interpolate(end)]
            ax.plot([p.x for p in segment],[p.y for p in segment],color=WHITE,lw=3.3,
                    solid_capstyle="butt",zorder=5)
    return line.interpolate(anchor)


def main():
    data = gpd.read_file(ROOT/"data"/"lake-hood.geojson").to_crs(CRS)
    plt.rcParams["svg.fonttype"] = "path"
    fig = plt.figure(figsize=(12,8), dpi=300, facecolor=BACKGROUND)
    ax = fig.add_axes((0,0,1,1), facecolor=BACKGROUND)
    ax.set(xlim=(-1260,1260), ylim=(-805,875), aspect="equal")
    ax.set_axis_off()

    def label(x, y, content, size, *, color=INK, align="left", font=SANS, **kwargs):
        return ax.text(x,y,content,fontsize=size,fontproperties=font,color=color,
                       ha=align,va="center",zorder=10,**kwargs)

    label(-1118,771,"The Airport That Floats",35,font=SERIF)
    label(-1114,695,"Lake Hood Seaplane Base · Anchorage, Alaska",11.8)

    water=data.loc[data.kind=="water","geometry"].iloc[0]
    add_context(ax,data,water)
    add_water(ax,water)
    for record in data[data.kind=="lane"].itertuples():
        if record.name == "E–W":
            midpoint=primary_lane(ax,record.geometry)
        else:
            ax.plot(*record.geometry.xy,color=WHITE,lw=1.4,linestyle=(0,(4.4,3.3)),
                    alpha=.94,dash_capstyle="butt",zorder=4)
    label(-764,292,"Lake Hood",15.5,color=WHITE,align="center")
    label(516,-502,"Lake Spenard",15.5,color=WHITE,align="center")

    for record in data[data.kind=="flight"].itertuples():
        dashed = record.phase == "Airborne"
        ax.plot(*record.geometry.xy,color=ORANGE,lw=2.35,
                alpha=.9,linestyle=(0,(4.6,3)) if dashed else "solid",
                solid_capstyle="round",dash_capstyle="round",zorder=7)
        if (record.name,record.phase) not in {("Landing","On water"),("Takeoff","Airborne")}:
            continue
        first,last=list(record.geometry.coords)
        stem = (last[0]+(first[0]-last[0])*.29,last[1]+(first[1]-last[1])*.29)
        ax.add_patch(FancyArrowPatch(stem,last,arrowstyle="-|>",mutation_scale=15,
                                    color=ORANGE,lw=1.5,shrinkA=0,shrinkB=0,zorder=8))
    label(-1138,-89,"Landing",11)
    label(1065,-577,"Takeoff",11,align="right")

    # The continuous leader meets the geometric center of the white middle dash.
    # Keep the white center dash above the leader so it remains the visible endpoint.
    ax.plot([midpoint.x,453],[midpoint.y,205],color=BACKGROUND,lw=2.15,zorder=4.4)
    ax.plot([midpoint.x,453],[midpoint.y,205],color=INK,lw=.95,zorder=4.5)
    floatplane(ax,752,431,338)
    label(752,273,"4,541 ft water runway",16.5,align="center",font=SANS)

    label(-1114,-729,"© OpenStreetMap contributors · Alaska DOT&PF",9.8)

    base=ROOT/"output"/"the-airport-that-floats"
    for suffix in ("png","svg"):
        output=base.with_suffix("."+suffix)
        fig.savefig(output,facecolor=BACKGROUND)
        if suffix == "svg":
            output.write_text("\n".join(line.rstrip() for line in output.read_text().splitlines())+"\n")
    plt.close(fig)


if __name__ == "__main__":
    main()
