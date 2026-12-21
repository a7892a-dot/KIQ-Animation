"""Sample CPU and resident memory for the renderer/encoder and their children."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time

import psutil


def measure(command, log):
    cpu_by_process = {}
    peak_cpu = peak_rss = 0
    samples = 0
    start = previous_time = time.monotonic()
    previous_cpu = 0.0
    with log.open('w') as out:
        process = subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT)
        root = psutil.Process(process.pid)
        while process.poll() is None:
            now = time.monotonic()
            total_rss = 0
            try:
                family = [root, *root.children(recursive=True)]
            except psutil.NoSuchProcess:
                family = []
            for task in family:
                try:
                    with task.oneshot():
                        key = (task.pid, task.create_time())
                        cpu = task.cpu_times()
                        total_rss += task.memory_info().rss
                    cpu_by_process[key] = cpu.user + cpu.system
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            cpu_total = sum(cpu_by_process.values())
            if samples:
                peak_cpu = max(peak_cpu, (cpu_total - previous_cpu) / (now - previous_time))
            previous_cpu, previous_time = cpu_total, now
            peak_rss = max(peak_rss, total_rss)
            samples += 1
            time.sleep(.2)
    duration = time.monotonic() - start
    return dict(wall_s=duration, process_tree_cpu_s=previous_cpu,
                mean_used_cores=previous_cpu/duration, peak_sampled_cores=peak_cpu,
                peak_process_tree_rss_bytes=peak_rss, sample_period_s=.2, samples=samples,
                shared_pages_in_rss_sum=True, exit_code=process.returncode)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('metrics', type=Path)
    parser.add_argument('log', type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    result = measure(args.command, args.log)
    result['cpu_max'] = Path('/sys/fs/cgroup/cpu.max').read_text().strip()
    result['memory_max'] = Path('/sys/fs/cgroup/memory.max').read_text().strip()
    result['command'] = args.command
    args.metrics.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    if result['exit_code'] != 0:
        raise SystemExit(f'Command failed. See {os.fspath(args.log)}.')


if __name__ == '__main__':
    main()
