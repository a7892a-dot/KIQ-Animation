"""Run one CPU landing-pose sample using the earlier IP-Adapter trial setup."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PRIOR = HERE.parent / 'kiq-generative-ai-cpu'
sys.path.insert(0, str(PRIOR / 'src'))
from sdcpp_trials import BIN, MODELS, SD, generate_script, stats_run  # noqa: E402

BASELINE = 'b1f6841f3f86ba68fbfdaf4bba64cbeb7ce0523d'
TEMPLATE = 'ip_adapter/ip-adapter-plus-sd1-5.dgl'
BINARY_SHA256 = 'ff31febdd894467201f95291efca38204ef1d6172ad3e7e11567c7abc8dd9036'
RESOLUTION = (512, 512)
STEPS = 30
TIME_LIMIT_S = 1200


def sha256(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def main():
    output = HERE / 'kiq-left-landing-512.png'
    log = HERE / 'cpu-generation.log'
    if output.exists() or log.exists():
        raise SystemExit('An attempt is already recorded in this worktree.')

    lock = json.loads((PRIOR / 'evidence/model-lock.json').read_text())
    binary_commit = subprocess.check_output(['git', '-C', SD, 'rev-parse', 'HEAD'], text=True).strip()
    if binary_commit != lock['sd_cpp_release']['commit'] or sha256(BIN) != BINARY_SHA256:
        raise SystemExit('The existing SD.cpp source or CPU binary differs from the original trial.')

    reference = PRIOR / 'inputs/reference-ip-square.png'
    master = REPO / 'originals/01_KIQ_master_treadmill.png'
    previous = PRIOR / 'generated/a/02-left-plant.png'
    pin = PRIOR / 'evidence/a-02-left-plant.json'
    inputs = [reference, master, previous, pin]
    for path in inputs:
        relative = path.relative_to(REPO).as_posix()
        expected = subprocess.check_output(['git', '-C', REPO, 'show', f'{BASELINE}:{relative}'])
        if path.read_bytes() != expected:
            raise SystemExit(f'Asset differs from its Git revision: {relative}')

    model_settings = {
        'weights': 'sd15.safetensors',
        'vision_encoder_path': 'clip_vision_h.safetensors',
        'ip_adapter_path': 'ip-adapter-plus_sd15.safetensors',
    }
    verified_models = {}
    for name in model_settings.values():
        path = MODELS / name
        observed = {'size': path.stat().st_size, 'sha256': sha256(path)}
        if any(observed[k] != lock['models'][name][k] for k in observed):
            raise SystemExit(f'Model differs from the previous trial: {name}')
        verified_models[name] = observed

    params = json.loads(pin.read_text())['settings']
    params.update({key: str(MODELS / name) for key, name in model_settings.items()})
    params.update(input_path=str(reference), output_path=str(output), width=RESOLUTION[0],
                  height=RESOLUTION[1], steps=STEPS)
    script = generate_script(TEMPLATE, HERE / 'cpu-generation.dgl', params)
    cpu_limit = Path('/sys/fs/cgroup/cpu.max').read_text().strip()
    memory_limit = Path('/sys/fs/cgroup/memory.max').read_text().strip()
    arguments = [BIN, '-M', 'dgl', '--script', script, '--backend', 'cpu', '--params-backend', 'cpu', '-t', '4', '--verbose']
    print(f'Inputs verified. Launching one {RESOLUTION[0]}×{RESOLUTION[1]} sample at {STEPS} steps.', flush=True)
    runtime = stats_run(arguments, log, TIME_LIMIT_S)
    plain = re.sub(r'\x1b\[[0-9;?]*[ -/]*[@-~]', '', log.read_text())
    log.write_text('\n'.join(line.rstrip() for line in plain.splitlines()) + '\n')

    artifact = None
    if runtime['exit_code'] == 0 and output.exists():
        with Image.open(output) as still:
            still.load()
            if still.format == 'PNG' and still.size == RESOLUTION:
                artifact = {'filename': output.name, 'size': output.stat().st_size, 'sha256': sha256(output)}
    result = {
        'baseline_commit': BASELINE,
        'sd_cpp_commit': binary_commit,
        'sd_cpp_binary_sha256': BINARY_SHA256,
        'cpu_max': cpu_limit,
        'memory_max_bytes': int(memory_limit),
        'device_inventory': subprocess.check_output([BIN, '--list-devices'], stderr=subprocess.STDOUT, text=True),
        'inputs': {os.fspath(p.relative_to(REPO)): sha256(p) for p in inputs},
        'models': verified_models,
        'settings': params,
        'runtime': runtime,
        'output': artifact,
    }
    (HERE / 'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(runtime), flush=True)
    if artifact is None:
        raise SystemExit('The run did not create a valid 512×512 PNG. See the saved log.')


if __name__ == '__main__':
    main()
