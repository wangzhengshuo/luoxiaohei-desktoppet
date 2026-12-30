import unittest
from friday.activity import ActivityObserver, choose_activity


class ActivityTests(unittest.TestCase):
    def test_typing_wins_then_resumes_music(self):
        self.assertEqual(choose_activity(10, 9.9, playing=True), "typing")
        self.assertEqual(choose_activity(12, 9.9, playing=True), "music")

    def test_playing_video_on_a_video_page_uses_television(self):
        self.assertEqual(choose_activity(10, -100, foreground="video_web", playing=True), "watching")
        self.assertEqual(choose_activity(10, -100, foreground="browser", playing=True, video=True), "watching")

    def test_paused_web_video_does_not_assume_playing(self):
        self.assertEqual(choose_activity(10, -100, foreground="video_web"), "idle")

    def test_native_video_and_audio_fallback_are_supported(self):
        self.assertEqual(choose_activity(10, -100, foreground="video_app"), "watching")
        self.assertEqual(choose_activity(10, -100, audible=True), "music")
        self.assertEqual(choose_activity(10, -100, foreground="video_web", audible=True), "watching")

    def test_no_activity_and_no_future_keystroke_are_idle(self):
        self.assertEqual(choose_activity(10, -100), "idle")
        self.assertEqual(choose_activity(10, 12), "idle")

    def test_observer_exposes_only_mode_without_key_or_window_data(self):
        observer = ActivityObserver()
        observer.keyboard.ready, observer.keyboard.last_at = True, 9.9
        observer.media_mode = "music"
        self.assertEqual(observer.current(10), "typing")
        self.assertEqual(observer.current(12), "music")
        self.assertNotIn("keys", vars(observer.keyboard))
        self.assertNotIn("title", vars(observer))


if __name__ == "__main__":
    unittest.main()
