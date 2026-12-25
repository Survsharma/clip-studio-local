"""Exercise brief events with generated video, without a speech model."""
from demo import make_demo
import tempfile
import unittest
from pathlib import Path

from advanced import _relative, scan_gameplay, suggest
from engine import probe


class SparseHighlights(unittest.TestCase):
    def test_constant_and_near_silent_signals(self):
        self.assertEqual(_relative([1] * 60), [0] * 60)
        self.assertEqual(_relative([0] * 59 + [0.00001]), [0] * 60)

    def test_one_audio_peak_above_background(self):
        levels = [0.02] * 120
        levels[75] = 0.8
        values = _relative(levels)
        self.assertEqual(values[75], 1)
        self.assertEqual(sum(values), 1)

    def test_short_event_in_quiet_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "single event.mp4"
            make_demo(src)
            duration, audio = probe(src)
            timeline = scan_gameplay(src, duration, audio)
            self.assertGreater(timeline[40]['motion'], 0.9)
            self.assertGreater(timeline[40]['audio'], 0.9)
            clips = suggest([], duration, 15, 30, 3, 'Gaming highlights', timeline)
            self.assertEqual(clips[0]['peak'], 40)
            self.assertLess(clips[0]['start'], 40)
            self.assertGreater(clips[0]['end'], 41)
