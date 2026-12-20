"""Audit the designed stance anchors without claiming a pixel-level gait judgment."""
import json
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parents[1]


def main():
    motion=json.loads((ROOT/'motion/kiq-gym-run.json').read_text())
    controls=motion['controls']
    result={}
    for key in ('near','far'):
        points=[f['contact'][key] for f in controls]
        contact=[p for p in points if p['stance']]
        drift_y=[abs(p['sole'][1]-p['belt_y']) for p in contact]
        # Compare consecutive stance samples. A phase reset represents a new step.
        pairs=[(a,b) for a,b in zip(points,points[1:]) if a['stance'] and b['stance'] and a['phase']<b['phase']]
        x_error=[abs((b['sole'][0]-a['sole'][0])-(a['speed']+b['speed'])/(2*motion['fps']))*2 for a,b in pairs]
        result[key]=dict(stance_frames=len(contact),stance_neighbor_pairs=len(pairs),
                         max_anchor_height_error_render_px=max(drift_y)*2,
                         mean_sole_belt_horizontal_step_error_render_px=statistics.mean(x_error),
                         max_sole_belt_horizontal_step_error_render_px=max(x_error),
                         intervals=[f for f,(a,b) in enumerate(zip(points,points[1:]),1)
                                    if a['stance']!=b['stance']])
    (ROOT/'reports/stance-control.json').write_text(json.dumps(dict(
        scope='Registered sole controls and calculated treadmill motion, not rendered-foot tracking.',
        results=result),indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
