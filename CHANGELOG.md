# Unreleased

- Fix missed short peaks in quiet gameplay recordings while preserving silent-video fallback.
- Add a local demo with one audio and visual event at 40 seconds.
- Run the UI, ranking and export tests on Windows and Linux.

# 0.3.0

- Run without a speech model by switching off transcription. This keeps motion and audio scanning available.
- Apply the selected ranking mode on first analysis and initialize the timeline for every mode.
- Fall back to transcript or evenly spaced suggestions when the gameplay scan yields no peaks.
- Cover a silent video from initial analysis through re-ranking and MP4 export with a Streamlit test.
