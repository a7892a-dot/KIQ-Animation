"""Collect completed runtime records and verify the pinned model files."""

import argparse
import hashlib
import json
import time

from sdcpp_trials import BASE, EVID, LAB, MODELS


def read(name):
    return json.loads((EVID / name).read_text())


def timing(records):
    wall = sum(row['wall_s'] for row in records)
    cpu = sum(row['cpu_s'] for row in records)
    return {
        'process_wall_s': wall,
        'process_cpu_s': cpu,
        'mean_cores': cpu / wall,
        'peak_sampled_cores': max(row['peak_sampled_cores'] for row in records),
        'peak_rss_bytes': max(row['peak_rss_bytes'] for row in records),
        'return_codes': [row['exit_code'] for row in records],
        'timed_out': [row['timed_out'] for row in records],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--started-epoch', type=int, required=True)
    args = parser.parse_args()
    models = read('model-lock.json')['models']
    verification = {}
    for name, model in models.items():
        path = MODELS / name
        with path.open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        size = path.stat().st_size
        if (size, digest) != (model['size'], model['sha256']):
            raise RuntimeError(f'Weight differs from model lock: {name}')
        verification[name] = {'bytes': size, 'sha256': digest}

    files_a = sorted(EVID.glob('a-*.json'))
    stats_a = [read(path.name) for path in files_a]
    method_a = timing(stats_a)
    method_a['runs'] = [{**timing([record]), 'name': path.stem}
                        for path, record in zip(files_a, stats_a, strict=True)]
    method_a['png_files'] = sorted(p.name for p in (BASE/'generated/a').glob('*.png'))
    method_b = timing([read('b-openvino.json')])
    method_b['pose_timings'] = read('b-runtime.json')['results']
    method_c = timing([read('c-animatediff.json')])
    method_c['frames'] = len(read('image-review.json')['c'].get('frames', []))
    groups = {
        'a': ('sd15.safetensors', 'clip_vision_h.safetensors', 'ip-adapter-plus_sd15.safetensors'),
        'b': tuple(p for p in models if p.startswith('ov-openpose/')),
        'c': ('sd15.safetensors', 'mm_sd15_v3.safetensors'),
    }
    methods = dict(a=method_a, b=method_b, c=method_c)
    for method, names in groups.items():
        methods[method]['model_files_bytes'] = sum(models[name]['size'] for name in names)
    evidence = {
        'host_cpu_quota_cores': 4,
        'host_memory_quota_bytes': 32 * 1024**3,
        'process_sample_interval_s': 0.25,
        'unique_model_files_bytes': sum(m['bytes'] for m in verification.values()),
        'started_epoch_utc': args.started_epoch,
        'elapsed_until_local_evidence_verification_s': time.time() - args.started_epoch,
        'methods': methods,
        'local_weight_verification': verification,
    }
    (EVID / 'summary.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps({k: methods[k] for k in methods}, indent=2))


if __name__ == '__main__':
    main()
