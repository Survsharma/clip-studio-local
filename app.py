from pathlib import Path
import json, os, shutil, subprocess, sys, uuid
from urllib.parse import urlparse
import streamlit as st
from engine import probe, render
from advanced import suggest, scan_gameplay, face_path

ROOT=Path(__file__).resolve().parent
PROJECTS=ROOT/'projects'; PROJECTS.mkdir(exist_ok=True)
st.set_page_config(page_title='Clip Studio Local',page_icon='✂️',layout='wide')
st.title('✂️ Clip Studio Local v0.3.0')
st.caption('CPU-first video clipping • No API keys • No watermarks • Runs on your PC')

@st.cache_resource(max_entries=1)
def get_model(size):
    from faster_whisper import WhisperModel
    return WhisperModel(size,device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,download_root=str(ROOT/'models'))

with st.sidebar:
    st.header('Processing settings')
    model=st.selectbox('Speech model',['tiny','base','small'],index=1,help='Base is recommended; tiny is fastest, small is slower and may be more accurate.')
    lang=st.selectbox('Speech language',['English','Auto detect','Hindi'])
    length=st.selectbox('Target clip duration',['15–30 seconds','30–60 seconds','60–90 seconds','90–120 seconds'],index=1)
    lo,hi=map(int,length.split()[0].split('–'))
    count=st.slider('Maximum suggestions',1,10,5)
    analysis_mode=st.selectbox('Clip analysis mode',['Storytelling','Gaming highlights','General hooks'],help='Storytelling ranks narrative structure; gaming uses motion, audio and reaction cues.')
    transcribe=st.checkbox('Transcribe speech', value=True, help='Turn off for a model-free run using motion, audio peaks or evenly spaced clips.')
    st.caption('First transcription downloads the free model. Subsequent local files can be processed offline.')
    st.caption('Project files stay on your disk: '+str(PROJECTS))
    if st.button('New project / reset view'):
        for key in list(st.session_state): del st.session_state[key]
        st.rerun()

st.subheader('1 · Import your video')
mode=st.radio('Source',['Upload a file','Local file path (large videos)','Authorized video link','Built-in demo'],horizontal=True)
file=None; pathstr=''; url=''; permitted=False
if mode=='Upload a file': file=st.file_uploader('MP4, MOV, MKV or WebM',type=['mp4','mov','mkv','webm','avi','m4v'])
elif mode=='Local file path (large videos)': pathstr=st.text_input('Full video file path',placeholder=r'C:\Users\YourName\Videos\video.mp4')
elif mode=='Built-in demo':
    st.info('Demo settings override the sidebar for this run. Gaming highlights, 15–30 seconds, no transcription. Look for a turquoise square and a tone at 40 seconds.')
else:
    url=st.text_input('Video URL',placeholder='https://...')
    permitted=st.checkbox('I own this content or have permission to download and reuse it, and the platform permits the download.')
    st.caption('Best-effort link importer, up to 720p where available. Some sites block downloads or require additional setup. Use a local authorized file if a link fails.')

if st.button('Analyze video',type='primary',disabled=not (mode=='Built-in demo' or file is not None or pathstr.strip() or (url.strip() and permitted))):
    try:
        for key in ('project','source','segments','duration','clips','exports','timeline','has_audio'):
            st.session_state.pop(key,None)
        job=PROJECTS/uuid.uuid4().hex[:10]; job.mkdir()
        with st.status('Processing video…',expanded=True) as status:
            if mode=='Built-in demo':
                from demo import make_demo
                source=job/'demo.mp4'
                make_demo(source)
                analysis_mode='Gaming highlights'
                lo,hi=15,30
                transcribe=False
            elif mode=='Upload a file':
                source=job/('source'+Path(file.name).suffix.lower()); source.write_bytes(file.getbuffer())
            elif mode=='Local file path (large videos)':
                source=Path(pathstr.strip().strip('"')).expanduser().resolve()
                if not source.is_file(): raise ValueError('File not found. Check the full path.')
            else:
                parsed=urlparse(url.strip())
                if parsed.scheme not in ('http','https') or not parsed.netloc: raise ValueError('Enter a valid HTTP or HTTPS link.')
                st.write('Importing authorized video…')
                # Single-file video+audio format avoids needing FFprobe/merge tools.
                cmd=[sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--no-progress','--no-warnings','--restrict-filenames','-f','b[height<=720][ext=mp4]/b[height<=720]/b','-o',str(job/'source.%(ext)s'),'--',url.strip()]
                p=subprocess.run(cmd,capture_output=True,text=True,errors='replace')
                if p.returncode: raise RuntimeError(p.stderr[-2000:]+'\nTry an authorized local video file instead.')
                source=next((p for p in job.glob('source.*') if p.suffix not in ('.part','.ytdl')),None)
                if not source: raise ValueError('No video file was downloaded.')
            duration,has_audio=probe(source)
            st.write(f'Video duration: {duration/60:.1f} minutes')
            segments=[]
            if has_audio and transcribe:
                st.write('Loading speech model (first run downloads model files)…')
                wm=get_model(model)
                st.write('Transcribing speech and word timings…')
                bar=st.progress(0)
                iterator,info=wm.transcribe(str(source),language={'English':'en','Hindi':'hi','Auto detect':None}[lang],beam_size=1,word_timestamps=True,vad_filter=True,condition_on_previous_text=False)
                for s in iterator:
                    segments.append(dict(start=s.start,end=s.end,text=s.text,words=[dict(start=w.start,end=w.end,word=w.word) for w in (s.words or []) if w.start is not None and w.end is not None]))
                    bar.progress(min(1,s.end/max(duration,1)))
                bar.progress(1)
            else: st.write('No transcript. Gaming mode can still use motion and available audio.')
            timeline=None
            if analysis_mode=='Gaming highlights':
                st.write('Scanning gameplay motion and audio…')
                timeline=scan_gameplay(source,duration,has_audio,st.progress(0).progress)
                (job/'gameplay_timeline.json').write_text(json.dumps(timeline),encoding='utf-8')
            clips=suggest(segments,duration,lo,hi,count,analysis_mode,timeline)
            (job/'transcript.json').write_text(json.dumps(segments,ensure_ascii=False,indent=2),encoding='utf-8')
            (job/'suggestions.json').write_text(json.dumps(clips,ensure_ascii=False,indent=2),encoding='utf-8')
            st.session_state.update(project=str(job),source=str(source),segments=segments,duration=duration,clips=clips,exports={},timeline=timeline,has_audio=has_audio)
            status.update(label='Analysis complete',state='complete',expanded=False)
    except Exception as exc: st.error(str(exc))

if 'clips' in st.session_state:
    job=Path(st.session_state.project); source=st.session_state.source; segments=st.session_state.segments; duration=st.session_state.duration
    st.subheader('2 · Suggested clips')
    st.caption('Scores are heuristic indicators, not predictions of views. Story/reaction vocabulary is English-focused; gameplay motion and audio are language-independent.')
    if st.button('Re-rank using current duration and count'):
        try:
            if analysis_mode=='Gaming highlights' and st.session_state.timeline is None:
                with st.spinner('Scanning gameplay motion and audio…'):
                    gamebar=st.progress(0)
                    st.session_state.timeline=scan_gameplay(source,duration,st.session_state.has_audio,gamebar.progress)
                    (job/'gameplay_timeline.json').write_text(json.dumps(st.session_state.timeline),encoding='utf-8')
            st.session_state.clips=suggest(segments,duration,lo,hi,count,analysis_mode,st.session_state.timeline)
            (job/'suggestions.json').write_text(json.dumps(st.session_state.clips,ensure_ascii=False,indent=2),encoding='utf-8')
            st.session_state.exports={}
            st.session_state['revision']=st.session_state.get('revision',0)+1
        except Exception as exc: st.error(str(exc))
    rev=st.session_state.get('revision',0)
    st.download_button('Download transcript JSON',(job/'transcript.json').read_bytes(),'transcript.json','application/json')
    layout=st.radio('Video layout',['Vertical crop','Vertical fit (black bars)','Landscape'],horizontal=True)
    cols=st.columns(3)
    quality=cols[0].selectbox('Export quality',['720p','1080p'])
    style=cols[1].selectbox('Caption style',['Yellow highlight','Cyan highlight','Clean white'])
    captions=cols[2].checkbox('Burn in subtitles',value=True)
    crop=st.slider('Horizontal crop position (left → right)',0.0,1.0,.5,.05,disabled=layout!='Vertical crop')
    zoom=st.checkbox('Subtle fixed zoom (vertical crop)',value=False,disabled=layout!='Vertical crop')
    track=st.checkbox('Automatically follow prominent face (vertical crop)',value=True,disabled=layout!='Vertical crop',help='Samples faces at 4 FPS with a lightweight CPU detector; falls back to the manual crop if no face is detected.')
    st.caption('Face tracking is applied at export. For gameplay without a face, use fit mode or disable tracking. Multiple people and profile faces may be missed.')
    for i,c in enumerate(st.session_state.clips):
        key=f'{job.name}_{rev}_{i}'
        score=f"{c['score']}/100" if c['score'] is not None else 'Unranked'
        with st.expander(f"Clip {i+1} · {score} · {c['start']:.1f}–{c['end']:.1f}s · {c['title']}",expanded=i==0):
            st.write(c['reason']); st.write(c['text'] or 'No transcript for this candidate.')
            story=c.get('story',{})
            if story.get('score') is not None:
                st.markdown(f"**Narrative structure: {story['score']}/100**")
                if story['beats']: st.table(story['beats'])
                if story['notes']: st.caption(' • '.join(story['notes']))
            if 'peak' in c: st.caption(f"Gameplay event candidate: {c['peak']:.0f} seconds into source.")
            a,b=st.columns(2)
            start=a.number_input('Start (seconds)',min_value=0.0,max_value=float(duration),value=float(min(duration,c['start'])),step=.1,key=key+'start')
            end=b.number_input('End (seconds)',min_value=0.0,max_value=float(duration),value=float(min(duration,c['end'])),step=.1,key=key+'end')
            headline=st.text_input('Opening on-screen hook (editable; blank disables)',value=c['title'] if c['text'] else '',max_chars=120,key=key+'headline')
            st.text_input('Suggested post title (copy or edit)',value=c['title'],key=key+'title')
            st.code('#shorts #reels #highlights',language=None)
            if st.button('Render clip',key=key+'render',type='primary'):
                if end<=start: st.error('End must be after start.')
                elif end-start>300: st.error('Please choose a clip under 5 minutes.')
                else:
                    try:
                        tracking=None
                        if track and layout=='Vertical crop':
                            with st.spinner('Detecting and following faces…'):
                                facebar=st.progress(0)
                                tracking,coverage=face_path(source,start,end,crop,facebar.progress)
                                if not tracking: st.warning('No frontal face detected; using manual crop.')
                                else: st.caption(f'Face detections in {coverage:.0%} of sampled frames.')
                        with st.spinner('Rendering with FFmpeg…'):
                            out=job/f'clip_{rev}_{i+1}_{uuid.uuid4().hex[:6]}.mp4'
                            render(source,out,segments,start,end,layout,quality,style,headline,captions,crop,zoom,tracking)
                            st.session_state.exports[key]=str(out)
                    except Exception as exc: st.error(str(exc))
            if key in st.session_state.exports:
                out=Path(st.session_state.exports[key]); st.video(str(out)); st.download_button('Download MP4',out.read_bytes(),out.name,'video/mp4',key=key+'dl')
    st.info('Exports are stored in '+str(job)+'. Delete old project folders manually to reclaim disk space.')
