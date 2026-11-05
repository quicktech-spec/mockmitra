import sys, os
sys.path.insert(0, os.path.abspath('.'))
import json
import numpy as np
from scripts.audit.latency_table import validate_and_compute

with open('docs/latency-data.json') as f:
    data = json.load(f)

res = validate_and_compute(data)
rows = res['rows']

cross_a = [r['first_audio_a'] for r in rows if r['kind'] == 'cross']
planned_a = [r['first_audio_a'] for r in rows if r['kind'] == 'planned']
cross_b = [r['first_audio_b'] for r in rows if r['kind'] == 'cross']
planned_b = [r['first_audio_b'] for r in rows if r['kind'] == 'planned']

def q(vals):
    s = sorted(vals)
    return {
        'count': len(s),
        'p50': float(np.percentile(s, 50)),
        'p95': float(np.percentile(s, 95)),
        'min': min(s),
        'max': max(s)
    }

stat_cross_a = q(cross_a)
stat_planned_a = q(planned_a)
stat_cross_b = q(cross_b)
stat_planned_b = q(planned_b)

print('--- METRIC (a) FROM END-OF-SPEECH (EOS) EVENT ---')
print(f"CROSS (n={stat_cross_a['count']}):   p50 = {stat_cross_a['p50']:.3f} s, p95 = {stat_cross_a['p95']:.3f} s (min={stat_cross_a['min']:.3f}, max={stat_cross_a['max']:.3f})")
print(f"PLANNED (n={stat_planned_a['count']}): p50 = {stat_planned_a['p50']:.3f} s, p95 = {stat_planned_a['p95']:.3f} s (min={stat_planned_a['min']:.3f}, max={stat_planned_a['max']:.3f})")

print('\n--- METRIC (b) FROM LAST MEASURED VOICED FRAME ---')
print(f"CROSS (n={stat_cross_b['count']}):   p50 = {stat_cross_b['p50']:.3f} s, p95 = {stat_cross_b['p95']:.3f} s (min={stat_cross_b['min']:.3f}, max={stat_cross_b['max']:.3f})")
print(f"PLANNED (n={stat_planned_b['count']}): p50 = {stat_planned_b['p50']:.3f} s, p95 = {stat_planned_b['p95']:.3f} s (min={stat_planned_b['min']:.3f}, max={stat_planned_b['max']:.3f})")

print('\n--- TARGET COMPARISON ---')
target_cross_p50 = 2.5
target_cross_p95 = 4.0
target_planned_p95 = 5.0

print('Metric (a) from EOS event:')
cross_p50_pass = stat_cross_a['p50'] <= target_cross_p50
cross_p95_pass = stat_cross_a['p95'] <= target_cross_p95
planned_p95_pass = stat_planned_a['p95'] <= target_planned_p95

print(f"Cross p50: {stat_cross_a['p50']:.3f} s <= {target_cross_p50} s -> {'PASS' if cross_p50_pass else 'FAIL'}")
print(f"Cross p95: {stat_cross_a['p95']:.3f} s <= {target_cross_p95} s -> {'PASS' if cross_p95_pass else 'FAIL'}")
print(f"Planned p95: {stat_planned_a['p95']:.3f} s <= {target_planned_p95} s -> {'PASS' if planned_p95_pass else 'FAIL'}")

print('\nMetric (b) from last voiced frame (includes VAD wait on VAD turns):')
b_cross_p50_pass = stat_cross_b['p50'] <= target_cross_p50
b_cross_p95_pass = stat_cross_b['p95'] <= target_cross_p95
b_planned_p95_pass = stat_planned_b['p95'] <= target_planned_p95

cross_b_p50 = stat_cross_b['p50']
cross_b_p95 = stat_cross_b['p95']
planned_b_p95 = stat_planned_b['p95']

print(f"Cross p50: {cross_b_p50:.3f} s <= {target_cross_p50} s -> {'PASS' if b_cross_p50_pass else f'FAIL ({cross_b_p50:.3f}s > {target_cross_p50}s)'}")
print(f"Cross p95: {cross_b_p95:.3f} s <= {target_cross_p95} s -> {'PASS' if b_cross_p95_pass else f'FAIL ({cross_b_p95:.3f}s > {target_cross_p95}s)'}")
print(f"Planned p95: {planned_b_p95:.3f} s <= {target_planned_p95} s -> {'PASS' if b_planned_p95_pass else f'FAIL ({planned_b_p95:.3f}s > {target_planned_p95}s)'}")
