# Day 22 — Projection

**Baba, Wait… There’s Another Russia!** follows Aydin’s discovery that the
two pieces of Russia at the edges of his map are part of the same country.

```sh
python3 scripts/preview_map.py --directory day22-projection
```

The opening map uses spherical Mercator centered at Greenwich. Its map seam
lies at 180°, through Chukotka. The globe turns toward the Bering Strait, where
water separates Russia from Alaska. The second Mercator uses 160°E as its
central meridian, moving the seam to 20°W without changing the projection.
Both Mercator views use the same latitude range, approximately 60°S to 80°N.

D3-geo clips and draws the flat views and paints the globe texture. Three.js
bends a textured mesh from the Mercator view into a sphere and unfolds it
at the new seam. Devices without WebGL get a rotatable orthographic view.
Reduced motion skips the fold and camera turns.

## Sources

[Natural Earth v5.1.2](https://github.com/nvkelso/natural-earth-vector/tree/v5.1.2/geojson),
1:50m Land and Admin 0 Countries, release snapshot dated May 2022, retrieved
November 22, 2026. [Public domain](https://www.naturalearthdata.com/about/terms-of-use/).
The web assets retain 1,420 land features and the single Russia feature
(`ADM0_A3=RUS`). Coordinates are rounded to five decimal degrees. Russia
follows the source’s default de facto boundary representation. The coastlines
and small islands are generalized for world-scale viewing.
