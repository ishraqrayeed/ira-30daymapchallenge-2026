"""Check join, eligibility, contextual priority and timeline consistency."""
import unittest

import geopandas as gpd
import pandas as pd
from shapely import Point

from simulate import CRS_LOCAL, PEOPLE, apply_hazards, classify, hazard_frames, place_frames, positions_for_day


class ClockTests(unittest.TestCase):
    def setUp(self):
        self.centers, self.domains = place_frames()

    def rows(self, rows):
        points = gpd.GeoDataFrame(rows, columns=["person","moving","context","geometry"], crs=CRS_LOCAL)
        return classify(points, self.domains)

    def center(self, place):
        return self.centers.set_index("place_id").geometry[place]

    def test_membership_and_override(self):
        result = self.rows([
            ("Percy", False, "", self.center("ministry")),
            ("Ron", False, "", self.center("ministry")),
            ("Arthur", False, "Lost", self.center("ministry")),
            ("Arthur", False, "Mortal Peril", self.center("burrow")),
        ])
        self.assertEqual(list(result.category), ["Work","Unresolved","Lost","Mortal Peril"])

    def test_stationary_unmatched_and_edge(self):
        boundary = self.domains.set_index("place_id").geometry["burrow"].exterior
        edge = Point(boundary.coords[0])
        view = self.rows([("Arthur", False, "", edge), ("Arthur", True, "", None),
                          ("Ron", False, "", Point(0,0))])
        self.assertEqual(list(view.category), ["Home","Travelling","Unresolved"])

    def test_overlap_priorities(self):
        extra = self.domains[self.domains.place_id == "burrow"].copy()
        extra.loc[:,"place_id"] = "hypothetical-hospital"
        extra.loc[:,"members"] = ""
        extra.loc[:,"category"] = "Hospital"
        self.domains = gpd.GeoDataFrame(
            pd.concat([self.domains,extra],ignore_index=True),crs=CRS_LOCAL)
        result = self.rows([("Arthur", False, "", self.center("burrow"))])
        self.assertEqual(result.category.iloc[0],"Hospital")

    def test_full_day_and_discontinuous_arthur(self):
        points, routes = positions_for_day(self.centers)
        result = classify(points,self.domains)
        self.assertEqual(len(result),1440*len(PEOPLE))
        self.assertEqual(set(result.person),set(PEOPLE))
        self.assertTrue(self.domains.is_valid.all())
        self.assertTrue(routes.is_valid.all())
        self.assertEqual(set(routes["mode"]),{"Walking","Broomstick"})
        arthur = result[result.person=="Arthur"].set_index("minute")
        self.assertEqual(list(arthur.loc[1034:1036,"category"]),["Work","Travelling","Home"])
        self.assertIsNone(arthur.loc[1035].geometry)
        self.assertEqual(arthur.loc[1036].place_id,"burrow")
        bill = result[(result.person == "Bill") & (result.minute == 0)].iloc[0]
        self.assertTrue(bill.local_timestamp.endswith("+02:00"))
        self.assertFalse(result.category.isin(["Unresolved","Lost","Mortal Peril"]).any())

    def test_hazard_needs_place_time_and_direct_threat(self):
        hazards = hazard_frames(self.centers)
        self.assertTrue(hazards.is_valid.all())
        self.assertGreater(hazards.area.max(), hazards.area.min())
        reserve = self.center("reserve")
        rows = gpd.GeoDataFrame([
            ("Charlie", 809, False, "", reserve),
            ("Charlie", 810, False, "", reserve),
            ("Charlie", 855, False, "", reserve),
            ("Charlie", 856, False, "", reserve),
            ("Arthur", 831, False, "", reserve),
            ("Charlie", 831, False, "", self.center("charlie-home")),
        ], columns=["person","minute","moving","context","geometry"], crs=CRS_LOCAL)
        result = apply_hazards(classify(rows, self.domains), hazards)
        self.assertEqual(list(result.category),
                         ["Work", "Mortal Peril", "Mortal Peril", "Work", "Unresolved", "Home"])
        self.assertEqual(list(result.loc[result.hazard_id.notna()].place_id), ["reserve", "reserve"])


if __name__ == "__main__":
    unittest.main()
