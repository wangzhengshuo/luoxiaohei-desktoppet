import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from friday.pet import Pet
from friday.pet_art import PetPainter
from friday.habitat import WindowHabitat,Surface,ledge_options
from friday.pet_stories import PetStories
from friday.pet_habits import PetHabits
from friday.story_art import render

A=Surface('app',91,(300,380,1200,900),(290,350,1210,920),'test-window')

def scene():
    p=Pet(400,802,(400,802),(0,0,1920,1040));p.motion.set_mode('roam',0)
    p.motion.random.seed(3);h=WindowHabitat();s=PetStories(p,h)
    s.now=0;s.pointer=(1500,450);s.quiet=True
    return p,h,s

class StoryTests(unittest.TestCase):
    def test_box_hides_peeks_and_reacts_without_changing_the_original_body(self):
        p,h,s=scene();painter=PetPainter();s.start('box',0)
        s.now=2;hidden=s.box_offset
        s.now=4.8;self.assertLess(s.box_offset,hidden)
        original=painter.sprites[45].tobytes()
        painter.pet_frame(p,0,0,(0,0),0,'',4.8)
        self.assertEqual(painter.sprites[45].tobytes(),original)
        self.assertGreater(painter.hit_mask.getpixel((120,220)),200)
        s.update(.02,2,pointer=(p.x+150,p.y+190),idle_seconds=.1)
        self.assertEqual(s.scene.phase,'peek')
        s.update(.02,2.6,pointer=(p.x+150,p.y+190),idle_seconds=.1)
        self.assertLess(s.box_offset,60)
        s.on_action('pat',2.7);self.assertEqual(s.scene.phase,'poke')

    def test_typing_finishes_a_box_exit_then_stops_play_and_motion(self):
        p,h,s=scene();s.start('box',0);s.now=2
        s.update(.02,2,activity='typing')
        self.assertEqual(s.scene.phase,'exit')
        before=s.box_offset
        s.update(.1,2.2,activity='typing');self.assertLess(s.box_offset,before)
        s.update(.1,2.6,activity='typing')
        self.assertFalse(s.active);self.assertFalse(p.motion.story_hold)

    def test_active_work_never_starts_an_automatic_scene(self):
        p,h,s=scene();s.next_story=0
        for index in range(100):s.update(.1,index*.1,activity='typing',busy=True)
        self.assertFalse(s.active);self.assertIsNone(s.insect)

    def test_scene_bag_is_automatic_and_does_not_repeat_before_rotation(self):
        p,h,s=scene();s.next_story=0;seen=set()
        for index in range(5):
            now=20+index*20;s.last_work=-100;s.next_story=0
            s.update(.02,now,idle_seconds=60)
            self.assertTrue(s.active);seen.add(s.kind)
            s.stop(now,complete=True)
        self.assertEqual(seen,{'box','shadow','insect','gift','tail'})

    def test_food_and_landing_queue_their_following_small_scenes(self):
        p,h,s=scene();p.life.completed['eating']=1
        s.update(.02,1,busy=True)
        self.assertTrue(any(row[0]=='bone' for row in s.pending))
        s._falling=True;p.motion.parachute_count=1
        s.update(.02,2,busy=True)
        self.assertTrue(any(row[0]=='pack' for row in s.pending))

    def test_ground_gift_has_outward_trip_return_and_passive_delivery(self):
        p,h,s=scene();s.start('gift',0)
        for index in range(1600):
            now=(index+1)/60
            s.update(1/60,now,pointer=(1000,450),idle_seconds=60)
            p.tick(1/60,now)
            if s.completed['gift']:break
        self.assertEqual(s.completed['gift'],1)
        self.assertEqual(s.memory.gifts,1)
        self.assertIsNotNone(s.gift)
        x,y=s.gift['point'];self.assertGreater(abs(x-1000),90)
        s.update(.02,now+.02,busy=True);self.assertIsNone(s.gift)

    def test_window_gift_uses_real_motion_out_and_back_to_the_familiar_corner(self):
        p,h,s=scene();s.windows=[A];spot=ledge_options(A,p,(A,))[0]
        h.attach(spot,p.motion,0);p.x,p.y=spot.point;h.phase='perched'
        s.memory.learn(spot,user_choice=True);s.start('gift',1)
        moving=set()
        for index in range(1800):
            now=1+(index+1)/60
            h.observe(Surface('ignore'),p.motion,now,windows=[A],interacting=s.blocks_planner)
            s.update(1/60,now,windows=[A],pointer=(1600,500))
            p.tick(1/60,now);moving.add(p.motion.movement)
            if s.completed['gift']:break
        self.assertEqual(s.completed['gift'],1)
        self.assertIn('pounce',moving)
        self.assertEqual(h.current,A.hwnd)

    def test_firefly_or_butterfly_is_alone_and_hides_for_work(self):
        p,h,s=scene();s.start('insect',0)
        s.update(.02,1,pointer=(1500,400))
        self.assertIsNotNone(s.insect)
        self.assertIn('firefly',s.insect)
        s.update(.02,1.1,busy=True)
        self.assertIsNone(s.insect);self.assertFalse(s.active)

    def test_slow_strokes_only_work_after_hover_unlock_and_lead_to_nuzzling(self):
        p,h,s=scene()
        for i in range(12):s.stroke(i*.1,(110+i*4,100),False)
        self.assertFalse(s.active)
        for i in range(12):s.stroke(3+i*.1,(110+i*4,100),True)
        self.assertEqual(s.kind,'nuzzle')
        self.assertGreater(p.bond,0)

    def test_repeated_gentle_strokes_end_in_contented_rest(self):
        p,h,s=scene()
        for start in (3,7,11):
            for i in range(13):s.stroke(start+i*.1,(110+i*4,100),True)
            s._stroke_point=None
        self.assertEqual(s.kind,'contented')

    def test_familiar_corner_becomes_a_home_and_survives_reload(self):
        p,h,s=scene();spot=ledge_options(A,p,(A,))[0]
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'data') as directory:
            path=Path(directory)/'habits.json';memory=PetHabits(path)
            for _ in range(230):memory.learn(spot,.1)
            memory.learn(spot,arrival=True);memory.save()
            restored=PetHabits(path)
            self.assertEqual(restored.home_key,A.key)
            self.assertGreater(restored.bias(spot),0)
            self.assertEqual(restored.windows[A.key]['side'],spot.side)
            self.assertNotIn('text',path.read_text(encoding='utf-8'))

    def test_home_stays_in_the_bottom_right_when_windows_and_the_cat_move(self):
        p,h,s=scene();s.windows=[A];spot=ledge_options(A,p,(A,))[0]
        s.memory.learn(spot,user_choice=True)
        h.attach(spot,p.motion,0);p.x,p.y=spot.point;h.phase='perched'
        original=s.home_point
        s.update(.1,1,windows=[A],pointer=(100,100))
        self.assertTrue(s.home_visible);self.assertEqual(s.home_point,original)
        p.x,p.y=100,400
        s.update(.1,2,windows=[],pointer=(100,100))
        self.assertTrue(s.home_visible);self.assertEqual(s.home_point,original)
        self.assertGreater(original[0],1500);self.assertGreater(original[1],700)
        self.assertLess(s.home_render_point[0]+208,1920)
        self.assertLess(s.home_render_point[1]+44,1040)

    def test_home_return_finishes_with_a_nap_in_the_only_corner_home(self):
        p,h,s=scene();p.life.enabled=False;s.windows=[A]
        spot=ledge_options(A,p,(A,))[0]
        h.attach(spot,p.motion,0);p.x,p.y=spot.point;h.phase='perched'
        self.assertTrue(s.start('home',1));self.assertTrue(s.blocks_planner)
        for i in range(3000):
            now=1+(i+1)/60
            h.observe(A,p.motion,now,windows=[A],interacting=s.blocks_planner)
            s.update(1/60,now,windows=[A],pointer=(100,100))
            p.tick(1/60,now)
            if s.completed['home']:break
        self.assertEqual(s.completed['home'],1)
        self.assertTrue(p.sleeping);self.assertTrue(s.at_home());self.assertEqual(h.current,0)
        for i in range(60):s.update(1/60,now+(i+1)/60,pointer=(100,100))
        self.assertGreater(s.blanket,.9)

    def test_home_does_not_follow_the_cat_to_a_second_monitor(self):
        p,h,s=scene();p.bounds=(0,0,3840,1040)
        p.motion.areas=[(0,0,1920,1040),(1920,0,3840,1040)]
        s.update(.1,1,pointer=(100,100));original=s.home_point
        p.x,p.y=3100,802;s.update(.1,2,pointer=(2100,100))
        self.assertEqual(s.home_point,original)
        p.scale=.01;s.update(.1,3,pointer=(100,100))
        self.assertLess(s.home_point[0],1920)
        self.assertLessEqual(s.home_render_point[1]+44*p.scale,1040)

    def test_a_visible_fish_has_an_active_route_and_is_picked_up_and_eaten(self):
        p,h,s=scene();p.fullness=45
        s.start('fish',0);self.assertIsNotNone(s.fish)
        initial_x=p.x;chasing=False
        for i in range(1500):
            now=(i+1)/60
            s.update(1/60,now,pointer=(1000,400));p.tick(1/60,now)
            if s.fish:
                self.assertEqual(s.kind,'fish')
                self.assertTrue(p.motion.story_hold)
                self.assertTrue(p.motion.story_target is not None or s.scene.phase=='sniff')
                chasing=chasing or abs(p.x-initial_x)>25
            if p.life.completed['eating']:break
        self.assertTrue(chasing);self.assertIsNone(s.fish)
        self.assertEqual(s.completed['fish'],1)
        self.assertEqual(p.life.completed['eating'],1);self.assertGreater(p.fullness,60)

    def test_work_or_manual_commands_remove_fish_and_its_pursuit_together(self):
        p,h,s=scene();s.start('fish',0)
        s.update(.02,.2,busy=True)
        self.assertIsNone(s.fish);self.assertFalse(s.active)
        self.assertIsNone(p.motion.story_target);self.assertFalse(p.motion.story_hold)
        s.start('fish',1);s.on_action('follow',1.1)
        self.assertIsNone(s.fish);self.assertIsNone(p.motion.story_target)

    def test_the_fish_gift_slot_now_starts_a_real_collectible_fish(self):
        p,h,s=scene();s.next_gift_kind=2
        self.assertTrue(s.start('gift',0))
        self.assertEqual(s.kind,'fish');self.assertIsNone(s.gift)
        self.assertIsNotNone(s.fish);self.assertTrue(s.blocks_planner)

    def test_fish_on_a_window_waits_for_safe_descent_instead_of_floating(self):
        p,h,s=scene();spot=ledge_options(A,p,(A,))[0]
        h.attach(spot,p.motion,0);p.x,p.y=spot.point;h.phase='perched'
        s.start('fish',1)
        self.assertIsNone(s.fish);self.assertTrue(p.motion.airborne)
        self.assertEqual(h.current,0)
        for i in range(1200):
            now=1+(i+1)/60
            h.observe(A,p.motion,now,windows=[A],interacting=s.blocks_planner)
            s.update(1/60,now,pointer=(1000,400),windows=[A]);p.tick(1/60,now)
            if s.fish:
                self.assertFalse(p.motion.airborne)
                self.assertEqual(s.fish['point'][1],1040-46*p.scale)
                break
        else:self.fail('No chaseable fish after landing')

    def test_tail_play_is_small_and_keeps_input_cancellation_responsive(self):
        p,h,s=scene();origin=(p.x,p.y);s.start('tail',0)
        for index in range(180):
            now=(index+1)/60;s.update(1/60,now,pointer=(1500,500));p.tick(1/60,now)
            self.assertLess(abs(p.x-origin[0]),40)
            self.assertLess(abs(p.y-origin[1]),7)
        s.update(.02,3.1,busy=True)
        self.assertIsNone(p.motion.story_target)
        self.assertFalse(p.motion.story_hold)

if __name__=='__main__':unittest.main()
