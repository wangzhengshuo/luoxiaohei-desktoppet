import unittest
import numpy as np
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.habitat import Surface,WindowHabitat


def creature():
    return Pet(480,400,(480,400),(0,0,1920,1040))


class HabitatTests(unittest.TestCase):
    def test_roaming_uses_width_and_height_and_varies_actions(self):
        pet=creature()
        pet.motion.set_mode("roam")
        pet.motion.random.seed(7)
        xs,ys,states=[],[],set()
        for index in range(10000):
            now=index*.02
            pet.tick(.02,now,hovered=False)
            xs.append(pet.x);ys.append(pet.y);states.add(pet.motion.movement)
        self.assertGreater(max(xs)-min(xs),600)
        self.assertGreater(max(ys)-min(ys),300)
        self.assertTrue({"walking","running","pounce"}<=states,states)

    def test_follow_varies_walk_run_and_short_pounce(self):
        pet=creature()
        pet.interact("follow",0)
        states=set()
        for index in range(650):
            now=index*.02
            pointer=(1200,500) if now<4 else (850,600) if now<8 else (180,300)
            pet.tick(.02,now,pointer)
            states.add(pet.motion.movement)
        self.assertTrue({"walking","running","pounce","landing"}<=states,states)
        self.assertNotIn("flight",states)

    def test_neglect_progresses_then_affection_reassures(self):
        pet=creature()
        pet.last_affection=0
        for now,stage in ((181,"waiting"),(421,"lonely"),(721,"sulking")):
            pet.tick(.016,now)
            self.assertEqual(pet.neglect_stage,stage)
            self.assertEqual(pet.emotion,stage)
        pet.interact("hug",730)
        self.assertEqual(pet.neglect_stage,"content")
        self.assertEqual(pet.emotion,"reassured")
        pet.tick(.016,900)
        self.assertEqual(pet.neglect_stage,"content")

    def test_new_session_does_not_punish_time_offline(self):
        pet=creature()
        pet.tick(.016,100000)
        self.assertEqual(pet.neglect_stage,"content")

    def test_window_visit_requires_stable_foreground_then_rests_on_an_edge(self):
        pet=creature()
        pet.motion.set_mode("roam")
        habitat=WindowHabitat()
        surface=Surface("app",23,(600,200,1400,900))
        habitat.observe(surface,pet.motion,0)
        self.assertEqual(habitat.current,0)
        habitat.observe(surface,pet.motion,.5)
        self.assertEqual(habitat.current,23)
        self.assertEqual(pet.motion.mode,'window')
        self.assertIsNotNone(habitat.spot)
        for index in range(300):
            now=.5+index*.02
            habitat.observe(surface,pet.motion,now)
            pet.tick(.02,now)
        self.assertLess(np.linalg.norm(np.subtract((pet.x,pet.y),habitat.spot.point)),12)
        self.assertIn(habitat.phase,('settling','perched'))
        self.assertGreater(pet.motion.hops,0)
        habitat.observe(Surface("ignore"),pet.motion,7,current_alive=False)
        self.assertEqual(habitat.current,0)
        self.assertIsNone(pet.motion.stage)

    def test_window_minimized_and_user_opt_out_detach(self):
        pet=creature();pet.motion.set_mode("roam")
        habitat=WindowHabitat();surface=Surface("app",23,(600,200,1400,900))
        habitat.observe(surface,pet.motion,0);habitat.observe(surface,pet.motion,.5)
        habitat.observe(surface,pet.motion,1,enabled=False)
        self.assertEqual(habitat.current,0)
        self.assertIsNone(pet.motion.stage)

    def test_window_move_discards_old_roaming_destination(self):
        pet=creature();pet.motion.set_mode("roam")
        pet.motion.set_stage((300,100,1000,800))
        pet.destination=(350,350)
        pet.motion.set_stage((700,200,1500,900))
        self.assertIsNone(pet.destination)
        target=pet.motion.restrict((pet.x,pet.y))
        pet.motion.request_jump(target,1,"window")
        for index in range(180):
            pet.tick(.02,1+index*.02)
        self.assertTrue(pet.motion.contains((pet.x,pet.y)))

    def test_idle_render_has_no_pulsating_zoom_or_ghost_blend(self):
        pet,painter=creature(),PetPainter()
        pet.life.next_mood=100;pet.life.mood='calm'
        painter.pet_frame(pet,1,0,(0,0),0,"",1)
        first=painter.last_body
        for index in range(30):painter.pet_frame(pet,0,0,(.8,0),0,"",1+(index+1)/60)
        self.assertIs(first,painter.last_body)
        self.assertTrue(any(first is sprite for sprite in painter.sprites))

    def test_automatic_expressions_change_face_with_stable_body(self):
        painter=PetPainter()
        names=("curious","happy","surprised","shy","waiting","lonely","sulking","sleepy","reassured")
        self.assertEqual(len(set(painter.poses[name][0] for name in names)),len(names))
        self.assertEqual(len(painter.sprites),56)

    def test_automatic_roaming_settles_for_companion_activity(self):
        pet=creature();pet.motion.set_mode("roam",1)
        pet.destination=(900,700)
        pet.motion.companion_until=4
        before=(pet.x,pet.y)
        for index in range(50):
            pet.tick(.02,2+index*.02)
        self.assertEqual((pet.x,pet.y),before)
        pet.tick(.02,4.1)
        self.assertNotEqual((pet.x,pet.y),before)


if __name__=="__main__":
    unittest.main()
