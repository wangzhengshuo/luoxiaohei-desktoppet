import hashlib
import json
from pathlib import Path
import unittest
import numpy as np
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.sprite_motion import PaintedMotion,motion_frames


def creature():return Pet(300,300,(300,300),(0,0,1920,1040))


class AnimationTests(unittest.TestCase):
    def test_approved_original_files_and_key_poses_are_unchanged(self):
        folder=Path(__file__).resolve().parents[1]/'assets'/'xiaohei'
        lock=json.loads((folder/'appearance-lock.json').read_text(encoding='utf-8'))
        for name,digest in lock['original_sha256'].items():
            self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(),digest)
        painter=PetPainter();frames=motion_frames()
        for name,sources in (('walk',lock['walk_sources']),('run',lock['run_sources'])):
            self.assertEqual(len(frames[name]),48)
            for index,source in enumerate(sources):
                self.assertTrue(np.array_equal(np.asarray(frames[name][index*12])[:206],np.asarray(painter.sprites[source])[:206]))

    def test_front_supporting_paw_tracks_ground_instead_of_the_moving_body(self):
        positions=[]
        y,x=np.mgrid[:288,:288]
        for index in range(0,25,3):
            frame=np.asarray(motion_frames()['walk'][index])
            valid=(frame[:,:,3]>180)&(y>230)&(x>150)
            positions.append(float(x[valid].mean())+index/48*64)
        self.assertLess(max(positions)-min(positions),5)

    def test_tail_moves_without_warping_the_original_face_or_body_center(self):
        painter=PetPainter();pet=creature()
        for pose,index in (('walking',14),('curious',45)):
            animation=PaintedMotion();source=painter.sprites[index]
            frames=[]
            for step in range(50):
                pet.motion.gait_phase=step/30
                frame=animation.animate_tail(source,pose,pet,step/60)
                self.assertEqual(frame.crop((122,45,215,180)).tobytes(),source.crop((122,45,215,180)).tobytes())
                self.assertEqual(frame.crop((125,190,190,220)).tobytes(),source.crop((125,190,190,220)).tobytes())
                frames.append(frame.tobytes())
            self.assertGreater(len(set(frames)),10)
            self.assertLessEqual(abs(animation.last_tail_offset),5)

    def test_reversing_brakes_before_the_direction_changes(self):
        pet=creature();pet.life.enabled=False
        pet.vx=170;pet.destination=(100,300)
        previous_x=pet.x;flipped=False;turn_positions=[]
        for index in range(90):
            pet.tick(1/60,index/60)
            if pet.motion.turning:turn_positions.append(pet.x)
            if pet.motion.facing<0 and not flipped:
                self.assertLess(abs(pet.vx),25);flipped=True
        self.assertTrue(flipped)
        self.assertLess(max(turn_positions)-min(turn_positions),15)
        self.assertLess(pet.x,previous_x)

    def test_gait_stops_with_position_and_tracks_real_travel(self):
        pet=creature();pet.life.enabled=False
        pet.tick(.02,1)
        self.assertEqual(pet.motion.gait_phase,0)
        pet.destination=(900,300)
        for index in range(60):pet.tick(.02,2+index*.02)
        self.assertGreater(pet.motion.gait_phase,1)
        self.assertGreater(pet.motion.distance_walked,64)

    def test_reverse_jump_finishes_turning_before_leaving_the_ground(self):
        pet=creature();pet.life.enabled=False
        pet.motion.request_jump((150,300),1)
        flight_sides=set()
        for index in range(100):
            pet.tick(1/60,1+index/60)
            if pet.motion.movement=='pounce':flight_sides.add(pet.motion.facing)
        self.assertEqual(flight_sides,{-1})

    def test_idle_scenes_alternate_and_food_is_followed_by_grooming(self):
        pet=creature();life=pet.life
        life.initialize(1);life.water_due=life.food_due=life.groom_due=life.stretch_due=1000
        life.scene_due=1;life.next_decision=1
        pet.tick(.02,2);first=life.action
        self.assertIn(first,('looking','pawing'))
        life.finish(8);life.next_decision=life.scene_due=9
        pet.tick(.02,10)
        self.assertNotEqual(life.action,first)
        life.start('eating',11);life.finish(17)
        pet.tick(.02,18)
        self.assertEqual(life.action,'grooming')

    def test_returning_user_gets_one_quiet_greeting(self):
        pet=creature()
        pet.life.last_idle=60
        pet.tick(.02,100,idle_seconds=0)
        self.assertEqual(pet.life.completed['greeting'],1)
        self.assertEqual(pet.emotion,'happy')
        for index in range(30):pet.tick(.02,100+(index+1)*.02,idle_seconds=0)
        self.assertEqual(pet.life.completed['greeting'],1)


if __name__=='__main__':unittest.main()
