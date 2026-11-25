"""Draw a 3×3 sheet of original miniature engraved portraits."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, PathPatch
from matplotlib.path import Path as Bezier
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "assets/textures/weasley-cameos.png"
PAPER, INK, HAIR = "#e1c391", "#563725", "#8a4c2c"
# Head width, face length, side hair length, part, spectacles, coat tone.
SITTERS = [
    (.84, 1.02, .13, -.40, True, "#5f6650"),
    (1.06, .91, .74, -.28, False, "#794e39"),
    (.87, 1.10, .60,  .22, False, "#694f36"),
    (1.05, .99, .13, -.18, False, "#625439"),
    (.85, 1.11, .12,  .26, True, "#56604c"),
    (.98, .98, .17, -.44, False, "#774a36"),
    (.95, .98, .18,  .43, False, "#6a5142"),
    (.93, 1.04, .22, -.27, False, "#5e6651"),
    (.92, .96, .87,  .14, False, "#795445"),
]


def patch(ax, start, curves, fill="none", edge=INK, width=.78, closed=False, z=2):
    vertices, codes = [start], [Bezier.MOVETO]
    for curve in curves:
        vertices.extend(curve)
        codes.extend([Bezier.CURVE4]*3)
    if closed:
        vertices.append(start)
        codes.append(Bezier.CLOSEPOLY)
    item = PathPatch(Bezier(vertices,codes),facecolor=fill,edgecolor=edge,linewidth=width,zorder=z)
    ax.add_patch(item)
    return item


def ellipse(ax,x,y,w,h,fill,edge="none",lw=.7,z=3):
    item = Ellipse((x,y),w,h,facecolor=fill,edgecolor=edge,linewidth=lw,zorder=z)
    ax.add_patch(item)
    return item


def draw(ax, sitter, number):
    w, length, long, part, glasses, coat = sitter
    rng = np.random.default_rng(480+number)
    ax.set_xlim(-1,1); ax.set_ylim(-1,1); ax.set_aspect("equal"); ax.axis("off")
    # Jacket and collar below the oval portrait.
    torso = patch(ax,(-.78,-.79),[[(-.77,-.53),(-.48,-.44),(-.24,-.40)],
        [(-.05,-.51),(.11,-.51),(.24,-.40)],[(.53,-.44),(.74,-.57),(.80,-.79)],
        [(.28,-.94),(-.35,-.94),(-.78,-.79)]],coat,closed=True)
    for angle in np.linspace(-.54,.57,17):
        h, = ax.plot([angle-.15,angle+.16],[-.91,-.45],color=PAPER,alpha=.23,lw=.42,zorder=3)
        h.set_clip_path(torso)
    patch(ax,(-.30,-.46),[[(-.21,-.47),(-.14,-.58),(-.03,-.64)],
        [(.05,-.58),(.08,-.50),(.25,-.46)],[(.11,-.43),(-.05,-.40),(-.30,-.46)]],
        "#ede0ba",width=.55,closed=True,z=4)
    # Long styles sit behind the cheek and around the neck.
    if long > .25:
        patch(ax,(-.44,.56),[[(-.65,.40),(-.59,-.22),(-.55,-long+.06)],
            [(-.38,-long),(-.12,-.49),(.19,-.52)],[(.37,-long),(.59,-long),(.60,-long+.03)],
            [(.54,-.28),(.55,.50),(.39,.65)],[(.15,.79),(-.27,.80),(-.44,.56)]],
            HAIR,width=.64,closed=True,z=5)
        for x in [-.49,-.43,.39,.45,.51]:
            patch(ax,(x,.44),[[(x-.07,.12),(x+.07,-.12),(x-.012,-long+.09)]],
                  edge="#d69961",width=.44,z=6)
    ellipse(ax,0,-.35,.33,.36,"#c9976e",INK,z=6)
    ellipse(ax,-.43*w,.03,.15,.27,"#c8946d",INK,z=7)
    ellipse(ax,.43*w,.03,.15,.27,"#c8946d",INK,z=7)
    face = patch(ax,(-.43*w,.35),[[(-.44*w,.64),(-.15*w,.67*length),(.03,.66*length)],
        [(.29*w,.63),(.44*w,.51),(.43*w,.24)],[(.47*w,-.02),(.34*w,-.24),(.18*w,-.35*length)],
        [(-.04,-.47*length),(-.28*w,-.29),(-.38*w,-.05)],[(-.43*w,.05),(-.45*w,.19),(-.43*w,.35)]],
        "#ebc79b",width=1,closed=True,z=8)
    # Hatched print shading, clipped to the same hand-drawn face boundary.
    for y in np.linspace(-.41,.56,23):
        mark, = ax.plot([.24*w,.53*w],[y,y+.125],lw=.45,color="#9b5d43",alpha=.4,zorder=9)
        mark.set_clip_path(face)
    ellipse(ax,-.175*w,-.066,.17,.086,"#d69978",z=9)
    for x in [-.184*w,.184*w]:
        patch(ax,(x-.103,.202),[[(x-.04,.25),(x+.027,.248),(x+.088,.21)]],edge=HAIR,width=1.14,z=10)
        patch(ax,(x-.081,.139),[[(x-.029,.182),(x+.037,.172),(x+.072,.134)]],width=.91,z=10)
        ellipse(ax,x+.008,.141,.045,.060,INK,z=11)
        ellipse(ax,x+.017,.153,.011,.018,PAPER,z=12)
        patch(ax,(x-.060,.10),[[(x-.019,.091),(x+.025,.092),(x+.057,.107)]],edge="#9c664a",width=.47,z=10)
    patch(ax,(-.011,.165),[[(.009,.089),(-.009,.050),(-.053,-.025)],
        [(-.054,-.055),(.012,-.052),(.053,-.038)]],width=.71,z=10)
    patch(ax,(-.125,-.135),[[(-.048,-.120),(.027,-.160),(.120,-.118 if number in [5,6] else -.140)]],
          width=.95,z=10)
    patch(ax,(-.069,-.191),[[(-.024,-.203),(.042,-.200),(.068,-.182)]],edge="#ab6849",width=.63,z=10)
    if number in [3,5,6,7,8]:
        ax.scatter(rng.uniform(-.25,.24,15),rng.uniform(-.044,.042,15),s=.68,color="#973e28",alpha=.7,zorder=11)
    if glasses:
        for x in [-.192*w,.192*w]:
            ellipse(ax,x,.132,.24,.177,"none","#664935",.97,z=12)
        patch(ax,(-.061,.14),[[(-.037,.181),(.026,.182),(.065,.14)]],width=.74,z=12)
    upper = .62 if number == 0 else .74
    cap = patch(ax,(-.42*w,.28),[[(-.55*w,.53),(-.42*w,upper),(-.21,upper+.015)],
        [(part,upper+.16),(.31,upper+.11),(.43*w,.55)],[(.48*w,.48),(.47*w,.37),(.42*w,.21)],
        [(.35*w,.41),(.14,.47),(part*.53,.45)],[(part*.85,.40),(-.32,.31),(-.42*w,.28)]],
        "#a56845" if number == 0 else HAIR,width=.82,closed=True,z=12)
    for x in np.linspace(-.52,.52,13):
        line=patch(ax,(x,.32),[[(x+.08,.45),(x-.11,.62),(x+part*.32,.88)]],
                   edge="#dda576",width=.64,z=13)
        line.set_clip_path(cap)


def main():
    fig, axes = plt.subplots(3,3,figsize=(10,10),facecolor=PAPER)
    fig.subplots_adjust(left=0,right=1,bottom=0,top=1,wspace=0,hspace=0)
    for i, (ax,sitter) in enumerate(zip(axes.flat,SITTERS)):
        draw(ax,sitter,i)
    fig.savefig(OUT,dpi=150,facecolor=PAPER)
    plt.close(fig)


if __name__ == "__main__":
    main()
