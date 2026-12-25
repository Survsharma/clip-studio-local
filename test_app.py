"""Run the local UI with synthetic video and no model downloads."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
from engine import ffmpeg, probe


class AppFlow(unittest.TestCase):
    def test_local_video(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / 'sample.mp4'
            subprocess.run([ffmpeg(), '-loglevel', 'error', '-f', 'lavfi', '-i',
                            'color=blue:size=320x180:rate=24:duration=4',
                            '-c:v', 'libx264', str(src)], check=True)
            script = Path('app.py').read_text(encoding='utf-8').replace(
                'Path(__file__).resolve().parent', f'Path({str(root)!r})')
            ui = AppTest.from_string(script, default_timeout=60).run()
            ui.radio[0].set_value('Local file path (large videos)').run()
            ui.text_input[0].set_value(str(src))
            def choose(mode):
                next(x for x in ui.selectbox if x.label == 'Clip analysis mode').select(mode)
            def click(label):
                next(x for x in ui.button if x.label == label).click().run()
                self.assertFalse(ui.exception)
                self.assertFalse(ui.error, [x.value for x in ui.error])
            choose('Storytelling')
            ui.run()
            click('Analyze video')
            self.assertIsNone(ui.session_state['timeline'])
            choose('Gaming highlights')
            click('Re-rank using current duration and count')
            self.assertTrue(ui.session_state['timeline'])
            click('Analyze video')
            self.assertIn('No strong gameplay', ui.session_state['clips'][0]['reason'])
            click('Render clip')
            result = next(iter(ui.session_state['exports'].values()))
            self.assertGreater(probe(result)[0], 3.8)

    def test_demo_without_upload_or_model(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path('app.py').read_text(encoding='utf-8').replace(
                'Path(__file__).resolve().parent', f'Path({folder!r})')
            ui = AppTest.from_string(script, default_timeout=60).run()
            ui.radio[0].set_value('Built-in demo').run()
            next(x for x in ui.button if x.label == 'Analyze video').click().run()
            self.assertFalse(ui.exception)
            self.assertFalse(ui.error, [x.value for x in ui.error])
            self.assertEqual(ui.session_state['clips'][0]['peak'], 40)
            self.assertEqual(ui.session_state['segments'], [])
