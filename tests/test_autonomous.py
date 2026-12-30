import math
import unittest
from friday.pet import Pet,voice_action


def creature():
    pet=Pet(300,300,(300,300),(0,0,1920,1040))
    pet.motion.random.seed(4)
    return pet


class RigTests(unittest.TestCase):
    def test_turn_is_continuous_and_jump_has_preparation(self):
        pet=creature();motion=pet.motion
        motion.steer(-100,1/60)
        self.assertAlmostEqual(abs(motion.heading),.125)
        self.assertTrue(motion.turning)
        for _ in range(30):motion.steer(-100,1/60)
        self.assertAlmostEqual(math.cos(motion.heading),-1)
        start=(pet.x,pet.y)
        motion.request_jump((pet.x+120,pet.y),1)
        motion._hop_step(1.1)
        self.assertEqual((pet.x,pet.y),start)
        self.assertIn(motion.movement,('turning','takeoff'))
        motion._hop_step(1+motion.jumping.prepare+.2)
        self.assertGreater(pet.x,start[0]);self.assertLess(pet.y,start[1])
        motion._hop_step(3)
        self.assertIsNone(motion.jumping)
        self.assertEqual((pet.x,pet.y),(start[0]+120,start[1]))



class AutonomousLifeTests(unittest.TestCase):
    def test_needs_trigger_food_water_without_counting_as_affection(self):
        for need,kind,field in ((30,'drinking','hydration'),(40,'eating','fullness')):
            pet=creature();pet.last_affection=1
            setattr(pet,field,need)
            pet.life.initialize(10);pet.life.next_decision=10
            pet.tick(.02,11)
            self.assertEqual(pet.life.action,kind)
            pet.tick(.02,17)
            self.assertGreater(getattr(pet,field),need+15)
            self.assertEqual(pet.life.completed[kind],1)
            self.assertEqual(pet.last_affection,1)

    def test_grooming_pauses_with_menu_and_will_not_interrupt_jump(self):
        pet=creature();pet.life.initialize(1)
        pet.life.groom_due=1;pet.life.water_due=pet.life.food_due=1000
        pet.life.next_decision=1
        pet.tick(.02,2)
        self.assertEqual(pet.life.action,'grooming')
        began=pet.life.routine.began
        pet.tick(.1,2.1,paused=True)
        self.assertAlmostEqual(pet.life.routine.began,began+.1)
        pet.life.cancel(3,0);pet.motion.request_jump((400,300),3)
        pet.tick(.02,3.1)
        self.assertEqual(pet.life.action,'idle')

    def test_sleep_ends_automatically_and_roaming_restarts_while_still_afk(self):
        pet=creature();pet.motion.set_mode('roam',1)
        pet.tick(.02,2,idle_seconds=200)
        self.assertTrue(pet.sleeping)
        now=pet.life.sleep_until+.1
        pet.tick(.02,now,idle_seconds=400)
        self.assertFalse(pet.sleeping)
        self.assertEqual(pet.life.action,'stretching')
        for index in range(400):pet.tick(.02,now+(index+1)*.02,idle_seconds=400)
        self.assertFalse(pet.sleeping)
        self.assertGreater(math.hypot(pet.x-300,pet.y-300),10)

    def test_explicit_stay_survives_a_nap(self):
        pet=creature();pet.interact('stay',1);pet.interact('sleep',2)
        pet.tick(.02,pet.life.sleep_until+.1)
        self.assertFalse(pet.sleeping)
        self.assertEqual(pet.motion.mode,'stay')

    def test_faces_follow_environment_and_are_not_voice_selections(self):
        pet=creature()
        self.assertEqual(pet.life.expression(1,'typing'),'focused')
        self.assertEqual(pet.life.expression(1,'music'),'content')
        self.assertEqual(pet.life.expression(1,'watching'),'curious')
        pet.hydration=20
        self.assertEqual(pet.life.expression(1,'idle'),'waiting')
        for phrase in ('笑一个','卖个萌','惊讶一下'):
            self.assertIsNone(voice_action(phrase))


if __name__=='__main__':unittest.main()
