"""Offline smoke tests; run after installation: python selftest.py"""
import tempfile, subprocess
from pathlib import Path
from engine import ffmpeg, probe, rank_clips, render
from advanced import story_analysis, scan_gameplay, gameplay_clips, face_path

def main():
    segments=[{'start':0,'end':5,'text':'Did you know why we wanted to win?'},{'start':5,'end':10,'text':'At first we started the race.'},{'start':10,'end':15,'text':'But suddenly we lost the lead.'},{'start':15,'end':20,'text':'Finally we won the race.'}]
    story=story_analysis(segments,0,20)
    assert len(story['beats'])==4 and story['score']>=70,story
    assert rank_clips(segments,20,15,30,2,story_mode=True)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp); src=root/'source.mp4'
        subprocess.run([ffmpeg(),'-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=24:duration=4','-f','lavfi','-i','sine=frequency=440:duration=4','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',str(src)],check=True)
        d,a=probe(src); tl=scan_gameplay(src,d,a)
        assert len(tl)>=3 and gameplay_clips(tl,[],d,2,4,2)
        points,coverage=face_path(src,0,2); assert 0<=coverage<=1
        out=render(src,root/'clip.mp4',[],0,3,captions=True,headline='Smoke test',tracking=[(0,.2,.5),(1,.8,.5),(2,.2,.5)])
        assert out.stat().st_size>1000 and probe(out)[0]>=2.9
    print('PASS: narrative ranking, gameplay scan, face detector invocation, dynamic crop, ASS captions and MP4 export.')
if __name__=='__main__': main()
