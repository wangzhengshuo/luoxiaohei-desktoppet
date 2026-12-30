import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

from friday.pet import Pet, voice_action
from friday.pet_art import PetPainter


def pet():
    return Pet(500, 400, (500, 400), (0, 0, 1920, 1040))


class PetTests(unittest.TestCase):
    def test_feed_increases_fullness_and_spam_gets_a_reaction(self):
        creature = pet()
        creature.fullness = 40
        creature.interact("feed", 10)
        self.assertEqual(creature.fullness, 64)
        self.assertEqual(creature.effect, "food")
        creature.interact("feed", 10.2)
        self.assertEqual(creature.fullness, 64)
        self.assertEqual(creature.emotion, "pout")

    def test_repeated_petting_pouts_and_moves_away_then_hug_calms(self):
        creature = pet()
        for index in range(5):
            creature.interact("pat", 10 + index * .4)
        self.assertEqual(creature.emotion, "pout")
        self.assertIsNotNone(creature.destination)
        before = creature.x
        creature.tick(.016, 12, (610, 490), hovered=True)
        self.assertNotEqual(creature.x, before)
        creature.interact("hug", 12)
        self.assertEqual(creature.emotion, "shy")
        self.assertIsNone(creature.destination)

    def test_follow_moves_smoothly_and_stays_in_work_area(self):
        creature = pet()
        creature.interact("follow", 1)
        original = (creature.x, creature.y)
        for index in range(200):
            before = (creature.x, creature.y)
            creature.tick(.016, 2 + index * .016, (3000, -500))
            self.assertLessEqual(np.hypot(creature.x - before[0], creature.y - before[1]), 320*.016+.001)
            self.assertEqual((creature.x, creature.y), creature.clamp(creature.x, creature.y))
        self.assertNotEqual((creature.x, creature.y), original)

    def test_sleep_stops_follow_and_recovers_energy(self):
        creature = pet()
        creature.energy = 20
        creature.interact("follow", 1)
        creature.interact("sleep", 2)
        original = (creature.x, creature.y)
        for index in range(100):
            creature.tick(.05, 3 + index * .05, (100, 100))
        self.assertEqual((creature.x, creature.y), original)
        self.assertGreater(creature.energy, 20)
        self.assertFalse(creature.following)
        self.assertEqual(creature.emotion, "sleeping")
        creature.interact("wake", 10)
        self.assertFalse(creature.sleeping)

    def test_hover_and_drag_do_not_let_pet_escape_the_hand(self):
        for field in ("held", "hovered"):
            creature = pet()
            creature.interact("follow", 1)
            for index in range(50):
                creature.tick(.016, 2 + index * .016, (100, 100), **{field: True})
            self.assertEqual((creature.x, creature.y), (500, 400))

    def test_voice_only_accepts_exact_pet_actions(self):
        for text, action in (("Nova，吃饭", "feed"), ("跟着我", "follow"), ("别跟着我", "stay"),
                             ("Nova", "greet"), ("睡觉", "sleep"), ("抱抱", "hug")):
            self.assertEqual(voice_action(text), action)
        for text in ("", " ", "不要吃饭", "打开微信", "截图", "删除文件", "如果我说吃饭", "给我讲故事"):
            self.assertIsNone(voice_action(text))

    def test_idle_decay_is_gentle_and_values_stay_bounded(self):
        creature = pet()
        for index in range(1000):
            creature.tick(.016, index * .016)
        self.assertGreater(creature.fullness, 71)
        saved = creature.snapshot()
        self.assertEqual(set(saved), {"fullness", "happiness", "energy", "bond", "color", "sleeping", "position"})

    def test_emotions_have_different_expressions_and_transparent_corners(self):
        creature = pet()
        images = []
        for action in ("pat", "tease", "sleep", "feed"):
            painter=PetPainter()
            creature.fullness = 30
            creature.interact(action, 10)
            pixels = np.asarray(painter.pet_frame(creature, 1., .2, (0, 0), 0, "", 10.4))
            self.assertEqual(int(pixels[0, 0, 3]), 0)
            images.append(pixels)
        for first, second in zip(images, images[1:]):
            self.assertGreater(np.count_nonzero(first != second), 1500)

    def test_companion_modes_have_distinct_props_and_typing_frames(self):
        creature = pet()
        images = [np.asarray(PetPainter().pet_frame(creature, 1, .1, (0, 0), 0, "", 10, mode))
                  for mode in ("idle", "typing", "music", "watching")]
        for first, second in zip(images, images[1:]):
            self.assertGreater(np.count_nonzero(first != second), 4000)
        painter=PetPainter()
        first=np.asarray(painter.pet_frame(creature,1,.1,(0,0),0,"",10,"typing"))
        other=np.asarray(painter.pet_frame(creature,1.35,.1,(0,0),0,"",10.35,"typing"))
        self.assertGreater(np.count_nonzero(first != other),1000)

    def test_pet_app_imports_no_cloud_or_computer_control_pipeline(self):
        source = "import sys; import friday.pet_app; print(any(n in sys.modules for n in ('friday.model','friday.agent','friday.ui','friday.desktop','friday.speech_stream')))"
        result = subprocess.run([sys.executable, "-c", source], cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, text=True, timeout=15, check=True)
        self.assertEqual(result.stdout.strip(), "False")


if __name__ == "__main__":
    unittest.main()
