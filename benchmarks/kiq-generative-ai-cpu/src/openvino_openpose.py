"""Execute verified ONNX SD1.5 and ControlNet graphs using OpenVINO CPU."""
import json
from pathlib import Path
import time

import numpy as np
import openvino as ov
from PIL import Image
import torch
from diffusers import DDIMScheduler
from transformers import CLIPTokenizer

from sdcpp_trials import BASE, LAB, SEED, NEGATIVE, stats_run

W,H=320,384
FP=np.float32
MODEL=LAB/'models/ov-openpose'
POSES=('left-plant','right-plant','airborne')
PROMPT=('a cartoon cyan pear shaped alien mascot with big and small eyes, yellow dot cheeks, yellow ball antenna, blue striped headband, '
        'blue track jacket and blue sneakers, full body running with alternating legs on a treadmill, clean ink outlines, sunny gym')
SCALE=.85
STEPS=14
INITIAL_STRENGTH=.6
CF=6.2
CFG={'INFERENCE_NUM_THREADS':4,'NUM_STREAMS':1,'PERFORMANCE_HINT':'LATENCY','INFERENCE_PRECISION_HINT':'bf16'}
SAMPLE=[2,4,H//8,W//8]
CONTEXT=[2,77,768]


def names(model):
    return [p.get_any_name() for p in model.inputs]


def describe(model):
    for direction,ports in (('inputs',model.inputs),('outputs',model.outputs)):
        print(direction,[(p.get_any_name(),str(p.get_partial_shape()),p.get_element_type().get_type_name()) for p in ports],flush=True)


def compile_model(core,name,shapes):
    p=MODEL/name/'model.onnx'
    start=time.monotonic()
    model=core.read_model(p)
    print(name,flush=True)
    describe(model)
    model.reshape({p:shape for p,shape in zip(model.inputs,shapes,strict=True)})
    packed=core.compile_model(model,'CPU',CFG)
    print(f'{name} EXECUTION_DEVICES={packed.get_property("EXECUTION_DEVICES")} compile_s={time.monotonic()-start:.3f}',flush=True)
    return packed


def load_rgb(path):
    with Image.open(path) as im:
        pixels=np.asarray(im.convert('RGB')).copy()
    assert pixels.shape==(H,W,3)
    return pixels.astype(FP).transpose(2,0,1)[None]/255.


def control_shapes():
    z,y=H//8,W//8
    return [[2,c,z//d,y//d] for c,d in
            [(320,1),(320,1),(320,1),(320,2),(640,2),(640,2),(640,4),
             (1280,4),(1280,4),(1280,8),(1280,8),(1280,8),(1280,8)]]


def unet_shapes(core):
    model=core.read_model(MODEL/'unet/model.onnx')
    controls=control_shapes()
    shapes=[]
    residual_names=[]
    for port in model.inputs:
        n=port.get_any_name()
        if n=='sample': shapes.append(SAMPLE)
        elif n=='timestep': shapes.append([1])
        elif n=='encoder_hidden_states': shapes.append(CONTEXT)
        elif 'mid' in n:
            shapes.append(controls[-1])
            residual_names.append((n,12))
        else:
            import re
            k=re.search(r'(\d+)$',n)
            if k is None:
                raise RuntimeError(f'Unrecognized UNet input: {n}')
            i=int(k[1])
            shapes.append(controls[i])
            residual_names.append((n,i))
    assert sorted(i for _,i in residual_names)==list(range(13)),residual_names
    print('ControlNet residual mapping:',residual_names,flush=True)
    return shapes,residual_names


def inference():
    core=ov.Core()
    print('OpenVINO',ov.__version__,'available_devices=',core.available_devices,flush=True)
    print('scheduler torch',torch.__version__,'CUDA available',torch.cuda.is_available(),flush=True)
    torch.set_num_threads(2)
    assert 'CPU' in core.available_devices
    shape_begin=time.monotonic()
    shapes,mapping=unet_shapes(core)
    txt=compile_model(core,'text_encoder',[[2,77]])
    vae_in=compile_model(core,'vae_encoder',[[1,3,H,W]])
    ctl=compile_model(core,'controlnet',[SAMPLE,[1],CONTEXT,[2,3,H,W],[]])
    u=compile_model(core,'unet',shapes)
    vae_out=compile_model(core,'vae_decoder',[[1,4,H//8,W//8]])
    prepare_s=time.monotonic()-shape_begin
    tokenizer=CLIPTokenizer.from_pretrained(MODEL/'tokenizer',local_files_only=True)
    prompts=tokenizer([NEGATIVE,PROMPT],padding='max_length',max_length=77,truncation=True,return_tensors='np')
    context=txt({'input_ids':prompts.input_ids.astype(np.int32)})[0]
    raw=load_rgb(BASE/'inputs/reference-01.png')*2.-1.
    seed_latents=torch.from_numpy(vae_in({'sample':raw.astype(FP)})[0].copy())*.18215
    noise=torch.randn(seed_latents.shape,generator=torch.Generator(device='cpu').manual_seed(SEED))
    config=json.loads((MODEL/'scheduler/scheduler_config.json').read_text())
    results=[]
    for pose in POSES:
        sched=DDIMScheduler.from_config(config)
        sched.set_timesteps(STEPS,device='cpu')
        t_steps=sched.timesteps[STEPS-int(STEPS*INITIAL_STRENGTH):]
        data=sched.add_noise(seed_latents,noise,t_steps[:1])
        cond=np.repeat(load_rgb(BASE/f'inputs/pose-{pose}.png'),2,axis=0)
        start=time.monotonic()
        for idx,t in enumerate(t_steps):
            step=np.array([t.item()],dtype=FP)
            inp={'sample':np.repeat(data.numpy(),2,axis=0),'timestep':step,'encoder_hidden_states':context}
            d=ctl({**inp,'controlnet_cond':cond,'conditioning_scale':np.array(SCALE,dtype=np.float64)})
            for input_name,index in mapping:
                inp[input_name]=d[index]
            pred=u(inp)[0]
            cfg=pred[0:1]+CF*(pred[1:2]-pred[0:1])
            data=sched.step(torch.from_numpy(cfg),t,data,eta=0.).prev_sample
            print(f'{pose} step {idx+1}/{len(t_steps)} sigma_t={t.item()} elapsed_s={time.monotonic()-start:.2f}',flush=True)
        pix=vae_out({'latent_sample':(data/.18215).numpy()})[0]
        pix=(pix[0].transpose(1,2,0)/2+.5).clip(0,1)
        if not np.isfinite(pix).all():
            raise RuntimeError(f'non-finite image: {pose}')
        filename=BASE/f'generated/b/{pose}.png'
        Image.fromarray(np.rint(pix*255).astype(np.uint8)).save(filename)
        seconds=time.monotonic()-start
        results.append(dict(pose=pose,file=filename.name,wall_s=seconds,diffusion_steps=len(t_steps)))
        print('SAVED',filename,seconds,flush=True)
    return dict(openvino=ov.__version__,device='CPU',openvino_config=CFG,cpu_compilation_s=prepare_s,
                added_pose_strength=SCALE,source_denoise_strength=INITIAL_STRENGTH,seed=SEED,
                prompt=PROMPT,negative=NEGATIVE,requested_steps=STEPS,cfg=CF,results=results)


if __name__=='__main__':
    import sys
    if '--inference' in sys.argv:
        results=inference()
        (BASE/'evidence/b-runtime.json').write_text(json.dumps(results,indent=2)+'\n')
    else:
        run=stats_run([sys.executable,__file__,'--inference'],BASE/'evidence/b-openvino.log',300)
        (BASE/'evidence/b-openvino.json').write_text(json.dumps(run,indent=2)+'\n')
        print(run,flush=True)
        if run['exit_code']:
            raise SystemExit('OpenVINO blocked; see measured log.')
