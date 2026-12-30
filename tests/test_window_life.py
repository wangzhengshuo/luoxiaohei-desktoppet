import math
import unittest
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.habitat import Surface,WindowHabitat,ledge_options,occupied

A=Surface('app',11,(250,380,870,800),(240,350,880,820))
B=Surface('app',12,(840,430,1460,850),(830,400,1470,870))
POINTER=(1750,960)

def scene():
    pet=Pet(570,150,(570,150),(0,0,1920,1040))
    pet.motion.set_mode('roam',0);pet.motion.random.seed(2)
    h=WindowHabitat()
    return pet,h

def advance(pet,h,start,seconds,typing=False,windows=(A,B)):
    for index in range(round(seconds*60)):
        now=start+(index+1)/60
        h.observe(A,pet.motion,now,windows=windows,pointer=POINTER,typing=typing)
        pet.tick(1/60,now,context='typing' if typing else 'idle')

def rested():
    pet,h=scene()
    h.observe(A,pet.motion,0,windows=(A,B),pointer=POINTER)
    h.observe(A,pet.motion,.5,windows=(A,B),pointer=POINTER)
    advance(pet,h,.5,3)
    return pet,h

class WindowLifeTests(unittest.TestCase):
    def test_visible_window_is_found_even_when_foreground_is_ignored(self):
        pet,h=scene();ignored=Surface('ignore')
        h.observe(ignored,pet.motion,0,windows=(A,B),pointer=POINTER)
        h.observe(ignored,pet.motion,.5,windows=(A,B),pointer=POINTER)
        self.assertEqual(h.current,A.hwnd)
        advance(pet,h,.5,3)
        self.assertEqual(h.phase,'perched')

    def test_maximized_window_still_has_quiet_corner_spots_while_typing(self):
        pet,h=scene();window=Surface('app',77,(0,30,1920,1040),(0,0,1920,1040))
        spots=ledge_options(window,pet,(window,),POINTER,typing=True)
        self.assertTrue(spots)
        self.assertTrue(all(spot.edge=='bottom' for spot in spots))
        h.observe(Surface('ignore'),pet.motion,0,windows=(window,),pointer=POINTER,typing=True)
        h.observe(Surface('ignore'),pet.motion,.5,windows=(window,),pointer=POINTER,typing=True)
        self.assertEqual(h.current,77)

    def test_tired_pet_does_not_sleep_in_midair_before_reaching_an_available_window(self):
        pet,h=scene();pet.energy=10
        h.observe(Surface('ignore'),pet.motion,0,windows=(A,),pointer=POINTER)
        pet.tick(.02,.02)
        self.assertFalse(pet.sleeping)
        h.observe(Surface('ignore'),pet.motion,.5,windows=(A,),pointer=POINTER)
        self.assertEqual(h.current,A.hwnd)

    def test_no_windows_makes_an_unsupported_pet_descend(self):
        pet,h=scene()
        h.observe(Surface('ignore'),pet.motion,1,windows=(),pointer=POINTER)
        self.assertTrue(pet.motion.airborne);self.assertTrue(pet.motion.ground_only)
        for index in range(60):pet.tick(1/60,1+index/60)
        self.assertGreater(pet.motion.parachute_open,.9)

    def test_arrives_then_lounges_using_existing_character_art(self):
        pet,h=rested()
        self.assertEqual(h.phase,'perched')
        self.assertLess(math.dist((pet.x,pet.y),h.spot.point),5)
        self.assertAlmostEqual(pet.y+pet.foot,A.frame[1]+2,delta=2)
        self.assertEqual(PetPainter()._choose_pose(pet,4,'typing'),'lounging')

    def test_can_climb_from_a_distant_desktop_position(self):
        pet,h=scene();pet.x,pet.y=35,750;h.sleep_allowed=False
        h.observe(A,pet.motion,0,windows=(A,B),pointer=POINTER)
        h.observe(A,pet.motion,.5,windows=(A,B),pointer=POINTER)
        self.assertEqual(h.phase,'approach')
        states=set()
        for index in range(1200):
            now=.5+(index+1)/60
            h.observe(A,pet.motion,now,windows=(A,B),pointer=POINTER)
            pet.tick(1/60,now);states.add(pet.motion.movement)
        self.assertGreater(h.climbs,0)
        self.assertIn('climb',states)
        self.assertEqual(h.phase,'perched')

    def test_window_sleep_wakes_on_the_same_support(self):
        pet,h=rested();h.sleep_at=4
        advance(pet,h,3.5,1)
        self.assertTrue(pet.sleeping);self.assertEqual(h.phase,'sleeping')
        pet.life.sleep_until=4.6
        advance(pet,h,4.5,4)
        self.assertFalse(pet.sleeping)
        self.assertEqual(pet.motion.mode,'window')
        self.assertEqual(h.current,A.hwnd)
        self.assertEqual(h.phase,'perched')

    def test_two_visible_windows_can_be_visited_without_teleporting(self):
        pet,h=rested();h.visit_until=4;h.sleep_at=1000
        before=(pet.x,pet.y)
        h.observe(A,pet.motion,4.1,windows=(A,B),pointer=POINTER)
        self.assertEqual(h.current,B.hwnd);self.assertEqual(h.transfers,1)
        self.assertEqual((pet.x,pet.y),before)
        advance(pet,h,4.1,3)
        self.assertLess(math.dist((pet.x,pet.y),h.spot.point),5)
        self.assertEqual(h.phase,'perched')

    def test_typing_defers_window_hopping(self):
        pet,h=rested();h.visit_until=3;h.sleep_at=1000
        advance(pet,h,3.5,5,typing=True)
        self.assertEqual(h.current,A.hwnd);self.assertEqual(h.transfers,0)

    def test_deliberate_hover_keeps_window_pet_available_for_interaction(self):
        pet,h=rested();point=h.spot.point;h.visit_until=3;h.sleep_at=3
        for index in range(90):
            now=4+index/60
            h.observe(A,pet.motion,now,windows=(A,B),pointer=(point[0]+150,point[1]+150),interacting=True)
            pet.tick(1/60,now,hovered=True)
        self.assertEqual(h.current,A.hwnd)
        self.assertEqual(h.spot.point,point)
        self.assertEqual(h.avoidance_moves,0);self.assertEqual(h.transfers,0)

    def test_pointer_or_caret_can_make_it_choose_the_other_end(self):
        for use_caret in (False,True):
            pet,h=rested();old=h.spot.point
            point=(old[0]+144,old[1]+150)
            kwargs={'caret':(point[0],point[1],point[0]+3,point[1]+22)} if use_caret else {'pointer':point}
            h.observe(A,pet.motion,4,windows=(A,B),**kwargs)
            self.assertEqual(h.avoidance_moves,1)
            self.assertFalse(occupied(pet,h.spot.point,**kwargs))
            self.assertGreater(math.dist(h.spot.point,old),60)

    def test_covered_window_edges_are_not_used(self):
        pet,h=rested()
        cover=Surface('app',99,(0,0,1700,1000),(0,0,1700,1000))
        self.assertEqual(ledge_options(A,pet,(cover,A,B)),[])
        h.observe(cover,pet.motion,4,windows=(cover,A,B),pointer=POINTER)
        self.assertEqual(h.current,0)

    def test_moving_sleeping_window_moves_its_support_together(self):
        pet,h=rested();pet.interact('sleep',4)
        h.observe(A,pet.motion,4.1,windows=(A,B),pointer=POINTER)
        before=(pet.x,pet.y)
        moved=Surface('app',A.hwnd,tuple(v+(50 if i%2==0 else 35) for i,v in enumerate(A.rect)),
                      tuple(v+(50 if i%2==0 else 35) for i,v in enumerate(A.frame)))
        h.track(moved,pet.motion,5)
        self.assertTrue(pet.sleeping)
        self.assertEqual((pet.x,pet.y),(before[0]+50,before[1]+35))

    def test_closed_or_minimized_window_releases_a_sleeping_pet(self):
        pet,h=rested();pet.interact('sleep',4)
        h.track(Surface('ignore'),pet.motion,5)
        self.assertEqual(h.current,0);self.assertFalse(pet.sleeping)
        self.assertTrue(pet.motion.airborne)
        for index in range(420):pet.tick(1/60,5+index/60)
        self.assertFalse(pet.motion.airborne)

    def test_resizing_the_pet_keeps_its_feet_on_the_same_window_edge(self):
        pet,h=rested();pet.scale=1.2
        h.track(A,pet.motion,4)
        self.assertAlmostEqual(pet.y+pet.foot,A.frame[1]+2*pet.scale,places=4)

    def test_explicit_follow_overrides_autonomous_perching(self):
        pet,h=rested();pet.interact('follow',4)
        h.observe(A,pet.motion,4.1,windows=(A,B))
        self.assertEqual(h.current,0);self.assertEqual(pet.motion.mode,'follow')

if __name__=='__main__':unittest.main()
