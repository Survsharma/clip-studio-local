"""Local clip ranking and FFmpeg rendering. No external AI API."""
import math, re, shutil, subprocess
from pathlib import Path


def ffmpeg():
    local = shutil.which('ffmpeg')
    if local:
        return local
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe(path):
    p = subprocess.run([ffmpeg(), '-hide_banner', '-i', str(path)], capture_output=True, text=True, errors='replace')
    s = p.stderr
    m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', s)
    if not m or not re.search(r'Stream .*Video:', s):
        raise ValueError('Could not read a finite-duration video. Try an MP4 file.')
    h, mnt, sec = map(float, m.groups())
    return h*3600+mnt*60+sec, bool(re.search(r'Stream .*Audio:', s))


HOOKS = re.compile(r'\b(what if|did you know|imagine|here.s why|the truth|the secret|nobody|never|wait|watch|look|guess|how|why|first time|most people|you won.t believe|biggest|actually|but then|until|mistake|reason|found out|suddenly|incredible|challenge|million|billion)\b', re.I)
EMPHASIS = re.compile(r'\b(amazing|crazy|impossible|surprise|shocking|insane|finally|won|lost|danger|fear|happy|wow|unbelievable|secret|best|worst|huge|love|hate|never|first|last)\b', re.I)
FILLER = re.compile(r'^(um|uh|so yeah|and then|like|okay|anyway|as i said|you know)\b', re.I)


def rank_clips(segments, duration, lo=30, hi=60, count=5, story_mode=False):
    segs = [s for s in segments if s['text'].strip() and s['end'] > s['start']]
    if not segs:
        # Explicitly low confidence: no transcript, evenly distributed manual candidates.
        length = min(duration, (lo+hi)/2)
        n = min(count, max(1, int(duration/max(length,1))))
        return [dict(start=round(i*max(0,duration-length)/max(1,n-1),2), end=round(i*max(0,duration-length)/max(1,n-1)+length,2), score=None, title='Untitled visual clip', text='', reason='No speech detected; evenly spaced candidate.') for i in range(n)]
    candidates=[]
    for i,s in enumerate(segs):
        start=max(0,s['start']-.15)
        if start >= duration-2: continue
        for j in range(i,len(segs)):
            end=min(duration,segs[j]['end']+.2)
            d=end-start
            if d>hi+0.01: break
            if d<min(lo,duration-start) and j!=len(segs)-1: continue
            if d<min(lo*.7,duration): continue
            window=segs[i:j+1]
            txt=' '.join(x['text'].strip() for x in window)
            opening=' '.join(txt.split()[:20]); words=txt.split()
            hook=len(HOOKS.findall(opening)); emotional=len(EMPHASIS.findall(txt)); questions=opening.count('?')
            speech=min(1,sum(x['end']-x['start'] for x in window)/max(d,.1))
            closure=bool(re.search(r'[.!?][\"\']?$',txt))
            score=32+min(28,hook*11+questions*8)+min(12,emotional*3)+min(8,len(re.findall(r'\b\d+[.,]?\d*\b',txt))*2)+speech*12+(7 if closure else 0)- (8 if FILLER.match(opening) else 0)- 8*abs(d-(lo+hi)/2)/max(hi-lo,1)
            title=' '.join(words[:9]).strip(' ,.;:!?') or 'Highlight'
            reason=f'{hook} opening hook cues; {emotional} emphasis cues; {speech:.0%} estimated speech coverage.'
            if story_mode:
                from advanced import story_analysis
                story=story_analysis(window,start,end)
                score=.35*score+.65*(story['score'] or 0)
                reason+=f" Narrative structure: {story['score']}/100."
            candidates.append(dict(start=round(start,2),end=round(end,2),score=max(0,min(100,round(score))),title=title,text=txt,reason=reason))
    if not candidates:
        start=max(0,min(segs[0]['start'],max(0,duration-lo)))
        return [dict(start=round(start,2),end=round(min(duration,start+hi),2),score=None,title='Speech highlight',text=' '.join(s['text'] for s in segs if s['start']<start+hi),reason='Fallback: transcript did not contain a full sentence-aligned candidate.')]
    chosen=[]
    for c in sorted(candidates,key=lambda x:x['score'],reverse=True):
        if all(max(0,min(c['end'],a['end'])-max(c['start'],a['start'])) < .30*min(c['end']-c['start'],a['end']-a['start']) for a in chosen):
            chosen.append(c)
            if len(chosen)>=count: break
    return chosen


def stamp(t):
    cs=max(0,round(t*100)); return f'{cs//360000}:{(cs//6000)%60:02d}:{(cs//100)%60:02d}.{cs%100:02d}'


def safe_ass(s):
    return str(s).replace('\\','＼').replace('{','(').replace('}',')').replace('\r',' ').replace('\n',' ')


def subtitles(path, segments, start, end, w, h, style, headline):
    font=max(20,round(w*(.055 if h>w else .037)))
    accent={'Yellow highlight':'&H0000E9FF','Cyan highlight':'&H00FFFF36','Clean white':'&H00FFFFFF'}[style]
    header=f'''[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Captions,Arial,{font},&H00FFFFFF,{accent},&H00111111,&H80000000,-1,0,0,0,100,100,0,0,1,{max(2,font//12)},1,2,{w//12},{w//12},{int(h*.19)},1
Style: Headline,Arial,{round(font*.9)},{accent},&H00FFFFFF,&H00111111,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,8,{w//12},{w//12},{int(h*.12)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    lines=[]
    def event(a,b,style_name,txt):
        if b-a>.009: lines.append(f'Dialogue: 0,{stamp(a)},{stamp(b)},{style_name},,0,0,0,,{txt}')
    if headline.strip(): event(0,min(3.5,end-start),'Headline',safe_ass(headline[:120]))
    for s in segments:
        if s['end']<=start or s['start']>=end: continue
        words=[x for x in s.get('words',[]) if x['end']>start and x['start']<end and x['word'].strip()]
        if not words:
            event(max(0,s['start']-start),min(end,s['end'])-start,'Captions',safe_ass(s['text'].strip())); continue
        groups=[]; current=[]
        for word in words:
            if current and (len(current)>=5 or len(' '.join(x['word'].strip() for x in current+[word]))>31 or word['start']-current[-1]['end']>.6):
                groups.append(current); current=[]
            current.append(word)
        if current: groups.append(current)
        for group in groups:
            for idx,word in enumerate(group):
                a=max(start,word['start'])-start
                b=min(end, group[idx+1]['start'] if idx+1<len(group) else word['end']+.1)-start
                text=' '.join((r'{\c'+accent+'}'+safe_ass(x['word'].strip())+r'{\c&H00FFFFFF&}') if k==idx else safe_ass(x['word'].strip()) for k,x in enumerate(group))
                event(a,b,'Captions',text)
    path.write_text(header+'\n'.join(lines)+'\n', encoding='utf-8-sig')


def render(source, output, segments, start, end, layout='Vertical crop', quality='720p', style='Yellow highlight', headline='', captions=True, crop_position=.5, zoom=False, tracking=None):
    source=Path(source).resolve(); output=Path(output).resolve(); output.parent.mkdir(parents=True,exist_ok=True)
    if end<=start: raise ValueError('End must be after start.')
    short=720 if quality=='720p' else 1080; long=1280 if quality=='720p' else 1920
    w,h=(long,short) if layout=='Landscape' else (short,long)
    if layout=='Vertical crop':
        z=1.06 if zoom else 1
        sw=math.ceil(w*z/2)*2; sh=math.ceil(h*z/2)*2
        vf=f'scale={sw}:{sh}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={w}:{h}:(iw-ow)*{min(1,max(0,crop_position))}:(ih-oh)/2,setsar=1'
        if tracking:
            from advanced import crop_commands
            commands=output.with_suffix('.track.txt')
            crop_commands(commands,tracking,crop_position)
            vf=f'scale={sw}:{sh}:force_original_aspect_ratio=increase:force_divisible_by=2,sendcmd=f={commands.name},crop@follow={w}:{h}:(iw-ow)*{min(1,max(0,crop_position))}:(ih-oh)/2,setsar=1'
    else:
        vf=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1'
    ass=output.with_suffix('.ass')
    if captions or headline.strip():
        subtitles(ass,segments if captions else [],start,end,w,h,style,headline)
        # Relative filename avoids Windows drive-letter escaping in the filter.
        vf+=f',ass={ass.name}'
    cmd=[ffmpeg(),'-hide_banner','-loglevel','error','-y','-ss',str(start),'-i',str(source),'-t',str(end-start),'-map','0:v:0','-map','0:a:0?','-filter_threads','2','-vf',vf+',fps=30','-c:v','libx264','-preset','veryfast','-crf','22','-threads','4','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-af','loudnorm=I=-16:TP=-1.5:LRA=11','-movflags','+faststart',str(output)]
    p=subprocess.run(cmd,cwd=output.parent,capture_output=True,text=True,errors='replace')
    if p.returncode:
        output.unlink(missing_ok=True)
        raise RuntimeError(p.stderr[-3000:] or 'FFmpeg rendering failed.')
    return output
