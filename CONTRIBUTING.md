# Testing a change

Use Python 3.11 in a virtual environment. Install requirements.txt and run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python selftest.py
```

The tests create temporary videos and need FFmpeg with libx264 and libass. They skip speech model downloads. For manual checks, use your own short recording. Compare the suggested cut with the timestamp you would have chosen, then inspect the exported MP4. Repeat with transcription disabled to isolate motion and audio scoring.

## Feedback and pull requests

Open an issue with a reproducible example and expected result. For a tracking issue, describe the camera angle, number of faces and when the subject moved. For a ranking issue, include the analysis mode and a pair of expected and observed timestamps. Omit identifying details and private footage.

Keep changes focused. Include a regression test for bug fixes and describe how you tested the change. Preserve CPU support and local processing. Run both checks above before opening a pull request.
