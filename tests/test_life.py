import unittest
import numpy as np
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.leisure import FocusTimer
from friday.windows_state import nearest_area, world_bounds


def creature():
    return Pet(500,400,(500,400),(0,0,1920,1040))


class LifeTests(unittest.TestCase):
    def test_touch_is_a_grounded_expression_not_a_jump(self):
        pet=creature()
        pet.interact("pat",10)
        self.assertEqual(pet.emotion,"petting")
        self.assertEqual((pet.x,pet.y),(500,400))

    def test_restored_art_uses_original_frames_for_companion_modes(self):
        pet,painter=creature(),PetPainter()
        painter.pet_frame(pet,10,0,(0,0),0,"",10,"idle")
        previous=painter.last_body
        painter.pet_frame(pet,10.016,0,(0,0),0,"",10.016,"typing")
        self.assertIs(painter.last_body,previous)
        for index in range(60):painter.pet_frame(pet,0,0,(0,0),0,"",10.032+index/60,"typing")
        self.assertEqual(painter.last_pose,'typing')
        self.assertTrue(any(painter.last_body is painter.sprites[i] for i in painter.poses['typing']))

    def test_drag_release_lands_inside_work_area(self):
        pet=creature()
        pet.motion.floor=800
        pet.motion.begin_drag(10)
        pet.motion.drag_to(700,500,10.1)
        pet.motion.drop(10.2)
        self.assertTrue(pet.motion.airborne)
        for index in range(180):
            pet.tick(.016,10.3+index*.016,hovered=False)
        self.assertFalse(pet.motion.airborne)
        self.assertAlmostEqual(pet.y,800,delta=1)

    def test_roam_and_afk_nap(self):
        pet=creature()
        pet.motion.set_mode("roam",0)
        pet.motion.random.seed(1)
        pet.tick(.016,2,idle_seconds=200)
        self.assertTrue(pet.sleeping)
        pet.tick(.016,3,idle_seconds=0)
        self.assertTrue(pet.sleeping)
        pet.tick(.016,18,idle_seconds=1)
        self.assertFalse(pet.sleeping)
        self.assertEqual(pet.motion.mode,"roam")

    def test_drink_replenishes_water(self):
        pet=creature()
        pet.hydration=30
        pet.interact("drink",10)
        self.assertGreater(pet.hydration,30)
        self.assertEqual(pet.emotion,"drinking")

    def test_focus_timer_pause_and_break_cycle(self):
        timer=FocusTimer()
        timer.start(10,minutes=1)
        timer.pause(30)
        self.assertEqual(timer.label(200),"暂停 00:40")
        timer.pause(200)
        self.assertTrue(timer.tick(241))
        self.assertEqual(timer.phase,"break")
        self.assertTrue(timer.tick(542))
        self.assertEqual(timer.phase,"focus")

    def test_negative_monitor_coordinates_are_supported(self):
        areas=[(-1920,0,0,1040),(0,0,1920,1040)]
        self.assertEqual(nearest_area((-500,500),areas),areas[0])
        self.assertEqual(world_bounds(areas),(-1920,0,1920,1040))


if __name__=="__main__":
    unittest.main()
