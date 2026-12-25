import unittest
from advanced import suggest
from engine import stamp, safe_ass


class Suggestions(unittest.TestCase):
    def test_quiet_game(self):
        for timeline in (None, [], [{'audio': 0, 'motion': 0}] * 10):
            clips = suggest([], 10, 15, 30, 3, 'Gaming highlights', timeline)
            self.assertTrue(clips)
            self.assertIn('No strong gameplay', clips[0]['reason'])
            self.assertLessEqual(clips[0]['end'], 10)

    def test_peak(self):
        frames = [{'audio': 0, 'motion': 0}] * 80
        frames[40] = {'audio': 1, 'motion': 1}
        clip, = suggest([], 80, 15, 30, 2, 'Gaming highlights', frames)
        self.assertEqual(clip['peak'], 40)
        self.assertLess(clip['start'], 40)
        self.assertGreater(clip['end'], 40)

    def test_story_and_general(self):
        speech = [dict(start=0, end=16, text='Did you know why we won?')]
        for mode in ('Storytelling', 'General hooks'):
            clips = suggest(speech, 16, 15, 30, 1, mode)
            self.assertIn('beats', clips[0]['story'])

    def test_captions(self):
        self.assertEqual(stamp(59.999), '0:01:00.00')
        self.assertNotIn('{', safe_ass(r'{\b1}example'))
