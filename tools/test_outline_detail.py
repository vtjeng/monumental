"""Check shared outlines on a synthetic millidegree grid."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

from outline_detail import smooth, missed_inlet, surveyed_bends, refine, remove_seams, restore_bends, prevent_false_crossings


class OutlineDetail(unittest.TestCase):
    def test_keep_the_mouth_on_both_copies_of_a_rounded_bank(self):
        # These bends have the same angle. Only the first carries a
        # river, so rounding the second should still be possible.
        mouth = (0,10)
        bank = [(0,0),mouth,(10,10),(10,20)]
        border = bank[::-1]
        smooth([bank,border],1.4,fixed={mouth})
        self.assertIn(mouth,bank)
        self.assertNotIn((10,10),bank)
        self.assertEqual(bank,border[::-1])

    def test_recover_an_inlet_anywhere_on_the_sheet(self):
        # On the plate grid a survey tip may fall between bank vertices
        # or differ by a millidegree. Only a lost mouth warrants a detour.
        for x in (-75000,0,125000):
            path = [(x,0),(x+15,30),(x+25,30),(x+40,0)]
            self.assertTrue(missed_inlet(path,STRtree([Point(x+20,29)])))
            self.assertFalse(missed_inlet(path,STRtree([Point(x+20,25)])))
            self.assertFalse(missed_inlet(path,STRtree([Point(x,1)])))
            self.assertFalse(missed_inlet(path,STRtree([Point(x+20,0)])))

    def test_restore_a_headland_only_where_the_radar_agrees(self):
        # A generalised shore cuts through a headland and fills in
        # a smaller bay. The radar comparison must cover both lobes.
        a,b = (0,0),(180,0)
        coast = [a,b,(180,100),(0,100),a]
        detail = [(50,-40),(100,0),(140,20)]
        land = Polygon([(x/1000,y/1000) for x,y in [a,*detail,*coast[1:]]])
        area = box(-1,-1,1,1)
        def draw(radar, barriers=(), bounds=area, islands=()):
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('survey.tile_bounds',return_value=bounds), \
                 patch('survey.tile',return_value=radar):
                return dict(surveyed_bends(None,[coast,*islands],{(a,b):detail},barriers,True))
        self.assertEqual(draw(land),{(a,b):detail})
        self.assertFalse(draw(box(0,0,.18,.1)))
        self.assertFalse(draw(land,bounds=box(0,-1,.11,1)))
        self.assertFalse(draw(land,[LineString([(.14,.01),(.14,.04)])]))
        self.assertFalse(draw(land,islands=[list(box(48,-25,52,-20).exterior.coords)]))
        # Recovering the larger headland alone looks good in aggregate,
        # but the survey contradicts the proposed bay.
        self.assertFalse(draw(land.union(box(0,0,.18,.1))))

    def test_a_straight_source_needs_an_independent_water_check(self):
        # The plate and the source share this 11 km chord. Radar
        # resolves a shallow bay only 350 metres deep in the middle.
        a,b = (0,0),(100,0)
        coast = [a,b,(100,100),(0,100),a]
        bounds = box(-1,-1,1,1)
        land = Polygon([(-1,0),(0,0),(.05,.0032),(.1,0),(1,0),(1,1),(-1,1)])
        def draw(sea,coverage=bounds,barriers=()):
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('survey.tile_bounds',return_value=bounds), \
                 patch('survey.tile',return_value=land), \
                 patch('worldcover.coverage',return_value=(coverage,sea)):
                return dict(surveyed_bends(None,[coast],{},barriers,True,straight=[(a,b)]))
        sea = bounds.difference(land)
        detail = draw(sea)
        self.assertIn((a,b),detail)
        refine([coast],lambda x,y:detail.get((x,y),[]),fine=detail)
        self.assertIn((50,3.2),coast)
        self.assertFalse(draw(box(-1,-1,1,0)))
        self.assertFalse(draw(sea,box(0,0,.05,.1)))
        self.assertFalse(draw(sea,barriers=[LineString([(.05,.001),(.05,.01)])]))

    def test_retain_a_tight_bend_on_both_sides_of_a_border(self):
        # Rounding the bend to (5, 2) puts it on the opposite bank of
        # the narrow district. Only one of the two neighbours sees a loop.
        a,b = (0,0),(10,0)
        north = [a,b,(10,2),(0,2),a]
        south = [b,a,(0,-4),(10,-4),b]
        def detail(start,end):
            return [(3.1,1),(5,1.7)] if (start,end)==(a,b) else []
        refine([south,north],detail)
        self.assertEqual(south[:4],north[:4][::-1])
        self.assertIn((5,1.7),north)
        self.assertTrue(Polygon(north).is_valid)

    def test_reject_a_crossing_but_keep_unrelated_detail(self):
        # Even without rounding, the survey runs outside the island.
        a,b,c,d = (0,0),(10,0),(10,2),(0,2)
        coast = [a,b,c,d,a]
        arcs = {(a,b):[(5,3)],(b,c):[(11,1)]}
        refine([coast],lambda x,y:arcs.get((x,y),[]))
        self.assertEqual(coast,[a,b,(11,1),c,d,a])

    def test_skip_an_arc_that_revisits_an_island_corner(self):
        a,b,c = (1,2),(4,3),(5,6)
        coast = [a,b,c,a]
        refine([coast],lambda x,y:[b] if (x,y)==(a,c) else [])
        self.assertEqual(coast,[a,b,c,a])

    def test_require_land_and_border_evidence_before_filling_a_hole(self):
        mainland = list(box(0,0,100,100).exterior.coords)
        seam = list(box(10,10,12,12).exterior.coords)
        lake = list(box(30,30,50,50).exterior.coords)
        island = list(box(35,35,40,40).exterior.coords)
        enclave = list(box(70,70,80,80).exterior.coords)
        collapsed = [(55,50),(55,51),(55,50)]
        coasts = [mainland,seam,lake,island,enclave,collapsed]
        countries = [seam[::-1],lake,enclave,collapsed]
        land = box(0,0,100,100).difference(Polygon(lake)).union(Polygon(island))
        remove_seams(coasts,countries,[land],[box(0,0,60,60)])
        self.assertEqual(coasts,[mainland,lake,island,enclave])
        self.assertEqual(countries,[lake,enclave])

    def test_remove_a_crossed_spur_only_with_a_matching_neighbour(self):
        # The two sides of the detour and the neighbour's edge form a
        # triangular gap. Its tip lies across the far side of the district.
        a,b,tip = (10,10),(12,10),(11,20)
        edge = [a,b,(12,15),(10,15),a]
        neighbour = [b,a,(10,5),(12,5),b]
        spur = [a,tip,b,*edge[2:]]
        mainland = list(box(0,0,30,30).exterior.coords)
        gap = [b,tip,a,b]
        for adjacent in ([],[neighbour]):
            coast = [mainland,gap]
            countries = [spur.copy(),*adjacent]
            remove_seams(coast,countries,[Polygon(mainland)],[])
            self.assertEqual(coast,[mainland] if adjacent else [mainland,gap])
            self.assertEqual(countries[0],edge if adjacent else spur)

    def test_reveal_a_bend_before_a_shortcut_cuts_across_an_inlet(self):
        # A straight south shore intersects the narrow finger of water
        # descending from the north. The west bank can stay simplified.
        ring = [(0,0),(5,-3),(10,0),(10,5),(6,5),(5,-1),(4,5),(0,5),(-1,2),(0,0)]
        flags = [1,4,0,0,0,0,0,0,4,0]
        restore_bends(ring,flags,2)
        self.assertEqual(flags,[1,0,0,0,0,0,0,0,4,0])

    def test_two_strokes_keep_their_single_junction_throughout_zoom(self):
        # The tributary begins at the trunk and then passes above a
        # bend. The chord from (2,1) to (8,1) would cross it twice.
        main = [(0,0),(5,2),(10,0)]
        branch = [(0,0),(2,1),(5,3),(8,1),(9,6),(9,8)]
        flags = [1,0,4,0,4,0]
        prevent_false_crossings([(main,[1,0,0]),(branch,flags)],2)
        self.assertEqual(flags,[1,0,0,0,4,0])

    def test_keep_island_and_opposite_bank_clear_at_every_scale(self):
        # The bottom shortcut cuts through an island. Restoring its bend
        # would cross the top shortcut, so the top must move too.
        ring = [(0,0),(5,4),(10,0),(10,3),(5,7),(0,3),(0,0)]
        for y in (0,-1):
            # The second island only touches the shortcut at its tip.
            island = [(4,y-1),(6,y-1),(5,y+1),(4,y-1)]
            flags = [1,2,0,0,4,0,0]
            prevent_false_crossings([(ring,flags),(island,[1,0,0,0])],3)
            for tier in range(3):
                body = Polygon([p for p,f in zip(ring,flags) if f>>1<=tier])
                self.assertTrue(body.is_valid)
                self.assertTrue(body.disjoint(Polygon(island)))

    def test_keep_a_real_crossing(self):
        # A surveyed crossing does not need any more detail.
        a = [(0,0),(5,1),(10,0)]
        flags = [1,4,0]
        prevent_false_crossings([(a,flags),([(5,-1),(5,3)],[1,0])],2)
        self.assertEqual(flags,[1,4,0])
