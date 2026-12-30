import unittest
from friday.hover_access import HoverAccess
from friday.pet import Pet
from friday.parachute import compose,CANOPY_PAD
from friday.pet_art import PetPainter
from friday.habitat import WindowHabitat,Surface


class HoverTests(unittest.TestCase):
    def test_quick_pass_stays_transparent_but_stationary_dwell_arms(self):
        hover=HoverAccess()
        self.assertFalse(hover.update(1,(100,100),(20,20),True))
        self.assertFalse(hover.update(1.2,(120,100),(20,20),True))
        self.assertFalse(hover.update(1.6,(120,100),(20,20),True))
        self.assertTrue(hover.update(1.95,(120,100),(20,20),True))
        self.assertTrue(hover.should_pause(2))

    def test_buttons_held_in_other_software_never_arm(self):
        hover=HoverAccess()
        for index in range(100):
            self.assertFalse(hover.update(index*.02,(100,100),(20,20),True,buttons=True))
        self.assertFalse(hover.pending)

    def test_typing_and_moving_pet_do_not_accidentally_arm(self):
        hover=HoverAccess()
        for index in range(100):
            self.assertFalse(hover.update(index*.02,(100,100),(index*2,20),True))
        self.assertFalse(hover.update(3,(100,100),(20,20),True,typing=True))
        self.assertFalse(hover.pending)

    def test_leaving_restores_passthrough_and_capture_keeps_drag_or_menu(self):
        hover=HoverAccess();hover.update(1,(100,100),(20,20),True)
        self.assertTrue(hover.update(1.8,(100,100),(20,20),True))
        self.assertTrue(hover.update(2,(800,100),(20,20),False,captured=True,buttons=True))
        hover.update(2.1,(800,100),(20,20),False)
        self.assertFalse(hover.update(2.4,(800,100),(20,20),False))

    def test_fall_and_explicit_mouse_passthrough_do_not_arm(self):
        for key in ('disabled','airborne'):
            hover=HoverAccess()
            for index in range(80):
                self.assertFalse(hover.update(index*.02,(100,100),(20,20),True,**{key:True}))

    def test_drag_release_needs_a_fresh_entry_before_hover_can_rearm(self):
        hover=HoverAccess();hover.update(1,(100,100),(20,20),True,captured=True)
        hover.release()
        self.assertFalse(hover.update(2,(100,100),(20,20),True))
        self.assertFalse(hover.pending)
        hover.update(2.1,(200,200),(20,20),False)
        hover.update(2.2,(100,100),(20,20),True)
        self.assertTrue(hover.update(3,(100,100),(20,20),True))


class ParachuteTests(unittest.TestCase):
    def creature(self):
        pet=Pet(300,100,(300,100),(0,0,1920,1040));pet.life.enabled=False
        pet.motion.floor=800
        return pet

    def test_long_fall_deploys_brakes_lands_then_closes(self):
        pet=self.creature();pet.motion.drop(1);maximum=0.;speed=0.
        for index in range(480):
            pet.tick(1/60,1+index/60)
            maximum=max(maximum,pet.motion.parachute_open)
            if pet.motion.parachute_open>.95:speed=max(speed,pet.vy)
        self.assertGreater(maximum,.98)
        self.assertLess(speed,230)
        self.assertFalse(pet.motion.airborne)
        self.assertEqual(pet.motion.parachute_open,0)
        self.assertAlmostEqual(pet.y,800,delta=1)

    def test_small_drop_does_not_open_a_parachute(self):
        pet=self.creature();pet.y=750;pet.motion.drop(1)
        for index in range(120):pet.tick(1/60,1+index/60)
        self.assertEqual(pet.motion.parachute_count,0)

    def test_release_without_a_window_falls_and_opens_the_parachute(self):
        pet=self.creature();pet.motion.begin_drag(1)
        habitat=WindowHabitat()
        self.assertFalse(habitat.release(pet.motion,2,[]))
        self.assertTrue(pet.motion.airborne);self.assertEqual(pet.motion.mode,'roam')
        for index in range(60):pet.tick(1/60,2+index/60)
        self.assertGreater(pet.motion.parachute_open,.9)

    def test_extra_canopy_space_keeps_cat_world_size_and_foot_position(self):
        pet=self.creature();painter=PetPainter()
        body=painter.pet_frame(pet,0,0,(0,0),0,'',1)
        closed=compose(body,0,1);opened=compose(body,1,1)
        self.assertEqual(closed.size,(288,288+CANOPY_PAD))
        self.assertEqual(closed.crop((0,CANOPY_PAD,288,CANOPY_PAD+288)).tobytes(),body.tobytes())
        self.assertIsNotNone(opened.crop((0,0,288,CANOPY_PAD)).getbbox())

    def test_release_with_a_visible_window_seeks_support_instead_of_staying_fixed(self):
        pet=self.creature();pet.motion.begin_drag(1)
        surface=Surface('app',55,(260,360,1000,900),(250,330,1010,920))
        habitat=WindowHabitat()
        self.assertTrue(habitat.release(pet.motion,2,[surface]))
        self.assertEqual(habitat.current,55);self.assertEqual(pet.motion.mode,'window')
        for index in range(240):
            now=2+index/60;habitat.observe(Surface('ignore'),pet.motion,now,windows=[surface]);pet.tick(1/60,now)
        self.assertIn(habitat.phase,('perched','settling'))

if __name__=='__main__':unittest.main()
