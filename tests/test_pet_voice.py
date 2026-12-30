import unittest
import numpy as np
from friday.audio_frontend import AudioFrontEnd, SpeechWindow
from friday.pet import voice_action


class LocalVoiceTests(unittest.TestCase):
    def test_weak_voice_gets_gain_but_stays_bounded(self):
        frontend = AudioFrontEnd()
        raw = np.sin(np.arange(320) * .15).astype(np.float32) * .002
        for _ in range(8):
            processed, voiced, rms = frontend.process(raw)
        self.assertTrue(voiced)
        self.assertGreater(np.max(np.abs(processed)), np.max(np.abs(raw)))
        self.assertLessEqual(float(np.max(np.abs(processed))), .98)

    def test_short_pet_command_waits_for_a_real_pause(self):
        window = SpeechWindow(16000)
        frame = np.zeros(320, dtype=np.float32)
        for _ in range(15):
            window.feed(frame, True, "吃饭")
        self.assertFalse(window.should_finish())
        for _ in range(23):
            window.feed(frame, False, "吃饭")
        self.assertTrue(window.should_finish())

    def test_character_name_and_manual_companion_commands(self):
        self.assertEqual(voice_action("小黑，吃饭"), "feed")
        self.assertEqual(voice_action("罗小黑，陪我听歌"), "music")
        self.assertEqual(voice_action("陪我看视频"), "watching")
        self.assertEqual(voice_action("自动陪伴"), "auto")


if __name__ == "__main__":
    unittest.main()
