"""CPU-first story, gameplay and face-tracking helpers. Scores are heuristic."""
import math
import re
import subprocess
from collections import Counter
from pathlib import Path

HOOK = re.compile(r"\b(what if|did you know|imagine|why|how|secret|wait|watch|never|nobody|guess|challenge|you won't believe|the question)\b", re.I)
SETUP = re.compile(r'\b(at first|one day|we started|i started|the plan|the goal|before|when|because|wanted to|had to|trying to|was going to)\b', re.I)
TURN = re.compile(r'\b(but|however|suddenly|until|except|problem|instead|unexpected|almost|failed|lost|then|turns out|could not|couldn.t)\b', re.I)
PAYOFF = re.compile(r'\b(finally|in the end|turned out|that.s why|as a result|we won|i won|we did it|i did it|solved|found out|the answer|success|the winner|therefore|managed to|so now|lesson)\b', re.I)
DEPENDENT = re.compile(r'^(and|but|so|then|because|as i said|anyway|this is why|he did|she did|they did|it was)\b', re.I)
UNRESOLVED = re.compile(r'\b(to be continued|wait until|you.ll see|next time|and then what)\b', re.I)
GAME = re.compile(r'\b(clutch|ace|victory|winner|won|win|knocked|eliminated|headshot|kill|killed|triple|quad|boss|goal|score|overtime|last one|one hp|no way|oh my god|let.s go|what a play|game over|defeated)\b', re.I)
STOP=set('the a an is are was were to of and or in on at for it this that we i you he she they me my your our their with as be been have had has so then but not can will would could from by what how why do did'.split())

def story_analysis(segments, start, end):
    rows=[s for s in segments if s['end']>start and s['start']<end and s['text'].strip()]
    if not rows:
        return {'score':None,'beats':[],'notes':['No transcript; story structure cannot be assessed.'],'components':{}}
    d=max(.1,end-start)
    opening=' '.join(s['text'] for s in rows if s['start']<start+min(10,d*.3)).strip() or rows[0]['text'].strip()
    closing=' '.join(s['text'] for s in rows if s['end']>end-min(15,d*.35)).strip() or rows[-1]['text'].strip()
    text=' '.join(s['text'].strip() for s in rows)
    beats=[]
    def find(label,pat,low,high):
        for s in rows:
            rel=(max(start,s['start'])-start)/d
            if low<=rel<=high and pat.search(s['text']):
                beats.append({'beat':label,'time':round(max(start,s['start']),2),'evidence':s['text'].strip()[:180]}); return True
        return False
    hook=find('Hook',HOOK,0,.35) or '?' in opening
    if hook and not any(b['beat']=='Hook' for b in beats): beats.append({'beat':'Hook','time':round(max(start,rows[0]['start']),2),'evidence':opening[:180]})
    setup=find('Setup',SETUP,0,.6)
    turn=find('Conflict / turning point',TURN,.1,.85)
    payoff=find('Payoff / resolution',PAYOFF,.4,1)
    closure=bool(re.search(r'[.!?][\"\']?$',closing)) and not UNRESOLVED.search(closing)
    # Lexical continuity across three phases, not semantic proof.
    vocab=[set() for _ in range(3)]
    for s in rows:
        k=min(2,max(0,int((max(start,s['start'])-start)/d*3)))
        vocab[k].update(w for w in re.findall(r'[a-z]{3,}',s['text'].lower()) if w not in STOP)
    similarity=[]
    for a,b in zip(vocab,vocab[1:]):
        if a and b: similarity.append(len(a&b)/max(1,min(len(a),len(b))))
    coherence=min(1,(sum(similarity)/len(similarity))*3) if similarity else 0
    speech=min(1,sum(max(0,min(end,s['end'])-max(start,s['start'])) for s in rows)/d)
    independent=not DEPENDENT.match(opening) and rows[0]['start']>=start-.5
    notes=[]
    if not hook: notes.append('No strong opening question or hook cue detected.')
    if not turn: notes.append('No clear turning-point cue detected.')
    if not payoff: notes.append('No explicit payoff cue detected; verify the ending.')
    if not independent: notes.append('Opening may depend on earlier context or cut into speech.')
    if not closure: notes.append('Ending may be unfinished.')
    if not re.search(r'[a-zA-Z]',text): notes.append('Narrative cue vocabulary is English-focused.')
    components={'Hook':25 if hook else 7,'Setup':12 if setup else 3,'Turning point':17 if turn else 3,'Payoff':23 if payoff else 3,'Continuity':round(10*coherence),'Standalone opening':7 if independent else 0,'Closure':6 if closure else 0}
    score=round(sum(components.values())*(.6+.4*speech))
    return {'score':min(100,score),'beats':sorted(beats,key=lambda b:b['time']),'notes':notes,'components':components}

def _read_exact(pipe, n):
    data=bytearray()
    while len(data)<n:
        b=pipe.read(n-len(data))
        if not b: break
        data.extend(b)
    return data

def _samples(cmd, size):
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        while True:
            data=_read_exact(p.stdout,size)
            if len(data)!=size: break
            yield data
    finally:
        p.stdout.close()
        if p.poll() is None:
            p.terminate()
        p.wait()

def _relative(values):
    import numpy as np
    if not values: return []
    arr=np.array(values,dtype=float)
    lo,hi=np.percentile(arr,[20,95])
    # With sparse activity even the 95th percentile can be background.
    # Keep the usual robust scaling unless that range has collapsed.
    if hi - lo < 1e-4:
        hi = arr.max()
        if hi - lo < 1e-4:
            return [0.0] * len(arr)
    return np.clip((arr-lo)/(hi-lo),0,1).tolist()

def scan_gameplay(source, duration, has_audio, progress=None):
    """One low-res scan, plus mono RMS, no game-specific OCR or event classifier."""
    from engine import ffmpeg
    import numpy as np
    motion=[]; prev=None; bucket=[]
    cmd=[ffmpeg(),'-hide_banner','-loglevel','error','-threads','2','-i',str(source),'-map','0:v:0','-an','-filter_threads','1','-vf','fps=2,scale=160:90,format=gray','-f','rawvideo','-pix_fmt','gray','-threads','1','pipe:1']
    for i,data in enumerate(_samples(cmd,160*90)):
        frame=np.frombuffer(data,dtype=np.uint8).astype(np.int16)
        bucket.append(float(np.mean(np.abs(frame-prev))) if prev is not None else 0.)
        prev=frame
        if i%2==1: motion.append(max(bucket)); bucket=[]
        if progress and i%40==0: progress(min(.65,.65*i/max(1,duration*2)))
    if bucket: motion.append(max(bucket))
    if not motion: raise RuntimeError('Could not decode video for gameplay analysis.')
    rms=[]
    if has_audio:
        cmd=[ffmpeg(),'-hide_banner','-loglevel','error','-threads','2','-i',str(source),'-vn','-map','0:a:0','-ac','1','-ar','8000','-f','s16le','pipe:1']
        for i,data in enumerate(_samples(cmd,16000)):
            a=np.frombuffer(data,dtype='<i2').astype(np.float32)/32768
            rms.append(float(np.sqrt(np.mean(a*a))))
            if progress and i%40==0: progress(min(.99,.65+.35*i/max(1,duration)))
    mr=_relative(motion); ar=_relative(rms)
    timeline=[{'time':i,'motion':round(m,4),'audio':round(ar[i] if i<len(ar) else 0,4)} for i,m in enumerate(mr)]
    if progress: progress(1.)
    return timeline

def gameplay_clips(timeline, segments, duration, lo, hi, count):
    if not timeline: return []
    import numpy as np
    n=len(timeline); m=np.array([x['motion'] for x in timeline]); a=np.array([x['audio'] for x in timeline]); cue=np.zeros(n)
    for s in segments:
        if GAME.search(s['text']):
            i=max(0,min(n-1,int(s['start']))); cue[max(0,i-1):min(n,i+4)]=1
    signal=.45*m+.35*a+.20*cue
    length=min(duration,(lo+hi)/2); candidates=[]
    peaks=sorted(range(n),key=lambda i:float(signal[i]),reverse=True)
    for i in peaks:
        if signal[i]<.12: break
        start=max(0,min(duration-length,i-.65*length)); end=min(duration,start+length)
        if any(max(0,min(end,x['end'])-max(start,x['start']))>.30*length for x in candidates): continue
        txt=' '.join(s['text'].strip() for s in segments if s['end']>start and s['start']<end)
        evidence=f'Peak at {i}s · relative motion {m[i]:.0%} · relative audio {a[i]:.0%} · reaction cue {"yes" if cue[i] else "no"}.'
        nearby=signal[max(0,int(start)):min(n,math.ceil(end))]
        score=round(100*(.8*signal[i]+.2*float(np.mean(nearby))))
        candidates.append(dict(start=round(start,2),end=round(end,2),score=score,title=f'Gameplay highlight at {i//60}:{i%60:02d}',text=txt,reason=evidence,peak=i,story=story_analysis(segments,start,end)))
        if len(candidates)>=count: break
    return candidates

def face_path(source,start,end,fallback=.5,progress=None):
    """Track most consistent prominent frontal face; return normalized source x/y centers."""
    from engine import ffmpeg
    import cv2, numpy as np
    detector=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    if detector.empty(): raise RuntimeError('OpenCV face detector unavailable.')
    # Fit without distortion, keep content boundaries via nonblack padding color.
    cap=cv2.VideoCapture(str(source)); sw=cap.get(cv2.CAP_PROP_FRAME_WIDTH); sh=cap.get(cv2.CAP_PROP_FRAME_HEIGHT); cap.release()
    if sw<=0 or sh<=0: return [],0
    # Decode in display orientation using FFmpeg metadata; for typical nonrotated video.
    ratio=min(480/sw,270/sh); cw=sw*ratio; ch=sh*ratio; ox=(480-cw)/2; oy=(270-ch)/2
    cmd=[ffmpeg(),'-hide_banner','-loglevel','error','-threads','2','-ss',str(start),'-i',str(source),'-t',str(end-start),'-an','-filter_threads','1','-vf','fps=4,scale=480:270:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=480:270:(ow-iw)/2:(oh-ih)/2,format=gray','-pix_fmt','gray','-threads','1','-f','rawvideo','pipe:1']
    coords=[]; current=None; hits=0; first_hit=None
    for i,data in enumerate(_samples(cmd,480*270)):
        img=np.frombuffer(data,dtype=np.uint8).reshape((270,480)); eq=cv2.equalizeHist(img)
        faces=detector.detectMultiScale(eq,scaleFactor=1.12,minNeighbors=5,minSize=(24,24))
        if len(faces):
            options=[(float((x+w/2-ox)/cw),float((y+h/2-oy)/ch),float(w*h)) for x,y,w,h in faces]
            def merit(f):
                dist=math.hypot(f[0]-current[0],f[1]-current[1]) if current else 0
                return math.sqrt(f[2])/(1+5*dist)
            x,y,_=max(options,key=merit); x=min(1,max(0,x)); y=min(1,max(0,y)); hits+=1
            if current is None: current=(x,y); first_hit=i
            else: current=(current[0]+.4*(x-current[0]),current[1]+.4*(y-current[1]))
        coords.append((i/4,*(current if current is not None else (fallback,.5))))
        if progress and i%12==0: progress(min(1,i/max(1,(end-start)*4)))
    if progress: progress(1.)
    if not hits: return [],0
    # Backfill leading detection misses with first detected point (if present).
    if first_hit is not None:
        for i in range(first_hit): coords[i]=(coords[i][0],*coords[first_hit][1:])
    return coords, hits/max(1,len(coords))

def crop_commands(path, points, fallback=.5):
    """Send crop position updates. FFmpeg evaluates interpolated x/y per frame."""
    lines=[]
    for i,(t,x,y) in enumerate(points):
        if i+1<len(points):
            nt,nx,ny=points[i+1]; dt=max(.01,nt-t)
        else: nx,ny=x,y; dt=.25
        ex=f'clip(iw*({x:.5f}+({nx-x:.5f})*clip((t-{t:.3f})/{dt:.3f},0,1))-ow/2,0,iw-ow)'
        ey=f'clip(ih*({y:.5f}+({ny-y:.5f})*clip((t-{t:.3f})/{dt:.3f},0,1))-oh/2,0,ih-oh)'
        lines.append(f"{t:.3f} crop@follow x '{ex}', crop@follow y '{ey}';")
    Path(path).write_text('\n'.join(lines)+'\n',encoding='ascii')


def suggest(segments, duration, lo, hi, count, analysis_mode, timeline=None):
    """Rank once using an already computed timeline, including a quiet one."""
    from engine import rank_clips
    gaming = analysis_mode == 'Gaming highlights'
    clips = gameplay_clips(timeline, segments, duration, lo, hi, count) if gaming else []
    if not clips:
        clips = rank_clips(segments, duration, lo, hi, count,
                           story_mode=analysis_mode == 'Storytelling')
        if gaming:
            for clip in clips:
                clip['reason'] = 'No strong gameplay event found. ' + clip['reason']
    for clip in clips:
        if 'story' not in clip:
            clip['story'] = story_analysis(segments, clip['start'], clip['end'])
    return clips
