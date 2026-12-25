# Clip Studio Local
## Browser editor

**[Open Clip Studio in your browser](https://survsharma.github.io/clip-studio-local/)** · [Give feedback](https://github.com/Survsharma/clip-studio-local/issues/new?template=editor.md)

For offline use, [download the standalone editor](https://github.com/Survsharma/clip-studio-local/raw/refs/heads/main/docs/index.html) and open the HTML file in a recent Chrome or Edge browser. No Python, account or video upload is required. Use the silent demo or choose a local video, drag the green handles, choose a frame and export. Keep the tab visible until the download button appears.

The browser records in real time, so cut times are approximate. MP4 availability and codecs depend on the browser. WebM is the fallback. Start with a short video, as exports use memory. The desktop version below adds transcription and automated analysis.

## Desktop app

A CPU-first personal video clipper for Windows 10/11. No account, API key, Ollama or subscription required. Source code included.

[Download current source](https://github.com/Survsharma/clip-studio-local/archive/refs/heads/main.zip) · [Windows and Linux checks](https://github.com/Survsharma/clip-studio-local/actions/workflows/tests.yml) · [Report a problem](https://github.com/Survsharma/clip-studio-local/issues/new?template=bug.md)

## Try a highlight without your own footage

After setup, select **Built-in demo** and click **Analyze video**. The app generates one minute of video locally. A turquoise square appears with a brief tone at **00:40**. The first suggestion should include that moment. Select **Render clip** to check the exported video. No speech model is needed. Subsequent re-ranking uses your sidebar settings.

This example reproduces a bug in v0.3.0. When an event occupied less than 5% of a quiet recording, the scoring algorithm could give it zero weight. The current version checks the strongest signal when the usual percentile range collapses. Constant signals still score zero. See the [regression tests](test_highlights.py).

## Setup
1. Extract the ZIP to a normal writable folder such as Documents\ClipStudio. Do not run from inside the ZIP.
2. Install **64-bit Python 3.11** from https://www.python.org/downloads/ (include the Python launcher; Add Python to PATH is helpful). If already installed, skip.
3. Double-click INSTALL.bat. Internet access is required for dependencies.
4. Double-click START.bat; your default browser should open http://127.0.0.1:8501. Keep the command window open. Ctrl+C stops it.
5. First transcription downloads the selected Whisper model. Once cached, local video processing works offline. Keep several GB of disk space available.

## First run without a model
Select **Gaming highlights**, turn off **Transcribe speech**, then choose a short video you own. Click **Analyze video** and check the suggested time range. Render the first clip and check the preview before downloading. Keep transcription on for speech captions and story cues.

Run the automated checks with the instructions in [CONTRIBUTING.md](CONTRIBUTING.md).

## Workflow
Import an uploaded video, paste its full local path for large files (avoids browser upload), or try an authorized URL. Select Storytelling, Gaming highlights or General hooks in the sidebar. Analyze once. Review ranked clips and their transcript, adjust start/end and opening text, choose caption style and enable automatic face tracking for vertical crop or set manual crop position, then render selected clips one at a time. The video player and download button appear after rendering. You can rerank the existing transcript with different durations without retranscribing. Exports and transcript/suggestions JSON remain in projects/; models are in models/. New project resets the view, not disk files.

## Implemented / limitations
- CPU INT8 Whisper speech transcription, word timestamps, VAD.
- English-oriented rule-based hook ranking (opening keywords/questions, emphasis words, numeric cues, speech coverage, sentence ending). It does not understand visuals, identify emotion reliably, or predict virality. Non-English speech can be transcribed but ranking cues are English-oriented. No speech: unranked evenly spaced suggestions.
- User-editable time range and opening overlay, word-highlighted ASS subtitles in three styles, vertical crop or padded fit, landscape output, fixed zoom option, audio normalization, 720p/1080p H.264 MP4 exports.
- Automatic face tracking: sampled frontal-face detection, smoothed crop movement, manual fallback if no face is detected. Not active-speaker identification; profile faces, multiple people, overlays and rotated videos may reduce accuracy.
- Gaming mode: low-resolution motion, relative audio energy and English reaction cues identify candidate peaks even without speech. Not game-specific kill-feed OCR or a verified kill/victory detector.
- Storytelling mode: transcript-based hook/setup/conflict/payoff, lexical continuity, standalone opening and closure scoring with evidence and warnings. Not an LLM or semantic plot understanding.
- No silence removal, dynamic transitions, B-roll, music, speaker switching, timeline editor or AI-generated descriptions yet. Generic tags and transcript-derived titles are editable/copyable, not AI-generated marketing copy.
- Link importing is best effort with single-file formats; may fail due to platform restrictions, format availability or JavaScript requirements. Use only content you own or have rights and platform permission to download. No bypassing access restrictions. If link imports stop working, try UPDATE_LINK_IMPORTER.bat or use an authorized local file. 720p is preferred on import but fallback may differ; higher output resolution cannot restore missing source detail.
- Only local browser access is enabled. Not designed for public/multi-user hosting. Do not expose it to the internet.
- Fonts: Arial on Windows, fallback elsewhere. Bundled FFmpeg via imageio-ffmpeg when system FFmpeg is absent; FFmpeg must support libass and libx264. If an ASS filter error occurs, install an FFmpeg full build with libass and put it on PATH, then restart. For no-caption tests turn off subtitles AND clear opening hook.
- The Python source and core ranking/rendering pipeline were checked in a Linux environment with synthetic media, not fully installed/tested on Windows or with an actual Whisper model download. No performance promises.

Dependencies: https://github.com/SYSTRAN/faster-whisper ; https://ffmpeg.org/ ; https://streamlit.io/ ; https://github.com/yt-dlp/yt-dlp ; https://github.com/imageio/imageio-ffmpeg

## Feedback

Where would you have cut the video? Report the suggested and preferred timestamps with your analysis mode in Issues. Keep your footage private. See [testing instructions](CONTRIBUTING.md) and [changes in this version](CHANGELOG.md).

## License

The project code is available under the [MIT License](LICENSE). Dependencies, model files and input media retain their own terms.
