"""Render and measure the native Synfig scene, then encode a mobile MP4."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import threading
import time

import psutil
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work'
OUT=ROOT/'output'
REPORTS=ROOT/'reports'
SYNFIG=Path(os.environ.get('KIQ_SYNFIG_ROOT','/workspace/kiq-motion-study/tools/synfig/usr'))


def cumulative_cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime


def tree_sample(pid):
    try:
        root=psutil.Process(pid)
        subtree=[root]+root.children(recursive=True)
    except psutil.NoSuchProcess:
        return 0,0
    cpu,rss=0.,0
    for proc in subtree:
        try:
            with proc.oneshot():
                times=proc.cpu_times()
                cpu+=times.user+times.system
                rss+=proc.memory_info().rss
        except psutil.NoSuchProcess:
            pass
    return cpu,rss


def run(cmd,label,env=None):
    start=time.monotonic()
    previous_cpu=cumulative_cpu()
    samples=[]
    stop=threading.Event()
    with (REPORTS/f'{label}.log').open('wb') as log:
        task=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)

        def sample():
            while not stop.is_set():
                cpu,rss=tree_sample(task.pid)
                samples.append((time.monotonic(),cpu,rss))
                stop.wait(.25)

        meter=threading.Thread(target=sample,daemon=True)
        meter.start()
        try:
            _,status,usage=os.wait4(task.pid,0)
            task.returncode=os.waitstatus_to_exitcode(status)
            if task.returncode:
                raise subprocess.CalledProcessError(task.returncode,cmd)
        finally:
            stop.set()
            meter.join()
    wall=time.monotonic()-start
    cpu=cumulative_cpu()-previous_cpu
    sample_cores=[(b[1]-a[1])/(b[0]-a[0]) for a,b in zip(samples,samples[1:]) if b[1]>=a[1]]
    return dict(wall_seconds=wall,cpu_seconds=cpu,average_cpu_cores=cpu/wall,
                peak_sampled_cpu_cores=max(sample_cores,default=None),
                peak_rss_bytes=max([usage.ru_maxrss*1024]+[s[2] for s in samples]),
                sample_period_seconds=.25,samples=len(samples))


def main():
    frames=WORK/'frames1080'
    frames.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,LD_LIBRARY_PATH=str(SYNFIG/'lib'),SYNFIG_ROOT=str(SYNFIG))
    begin=time.monotonic()
    raster=run([str(SYNFIG/'bin/synfig'),'--renderer','software','--sequence-separator=-','-T','4',
                '-o',str(frames/'frame.png'),'project/kiq-gym-run.sif'],'synfig-render',env)
    entries=sorted(frames.glob('frame-*.png'))
    assert [p.stem for p in entries]==[f'frame-{i:04}' for i in range(90)]
    dst=OUT/'kiq-gym-run-3s.mp4'
    encode=run(['ffmpeg','-v','error','-nostdin','-y','-framerate','30','-start_number','0',
                '-i',str(frames/'frame-%04d.png'),'-map','0:v','-an','-c:v','libx264','-preset','slow','-crf','16',
                '-profile:v','high','-level:v','4.1','-threads','4','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],
               'mp4-encode')
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
                                           '-show_streams','-of','json',str(dst)]))['streams'][0]
    assert (meta['width'],meta['height'],meta['avg_frame_rate'],meta['nb_read_frames'],float(meta['duration']),meta['pix_fmt'])==(1080,1920,'30/1','90',3.,'yuv420p')
    raw=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(dst),'-vf','scale=90:160,format=gray','-threads','1','-f','rawvideo','pipe:1'])
    px=np.frombuffer(raw,dtype=np.uint8).reshape((-1,160,90)).astype(np.float32)
    change=np.abs(np.diff(px,axis=0)).mean(axis=(1,2))
    assert len(px)==90 and np.all(change>0)
    info=dict(raster=raster,encode=encode,wall_render_through_validation_seconds=time.monotonic()-begin,
              average_synfig_frame_ms=raster['wall_seconds']*1000/90,
              frames_directory_bytes=sum(p.stat().st_size for p in entries),
              mp4_size_bytes=dst.stat().st_size,mp4_sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
              frames=len(px),decode_errors=0,identical_consecutive_frames_at_review_scale=int(np.sum(change==0)),
              luma_change_mean=float(change.mean()),luma_change_max=float(change.max()),ffprobe=meta)
    (REPORTS/'performance.json').write_text(json.dumps(info,indent=2)+'\n')
    print(json.dumps({k:v for k,v in info.items() if k!='ffprobe'},indent=2))


if __name__=='__main__':
    main()
