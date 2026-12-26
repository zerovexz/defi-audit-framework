"""Read and independently regrade current local runtime receipts through one typed interface."""
from hashlib import sha256
import json
import sys

from foundation import Blocked, bounded_read, local_path

PROFILES = {
    'sbf-cpi': ('research/advanced-program/solana/cpi/latest.json', 'two-loaded-sbf-programs-litesvm'),
    'durable-settlement': ('research/advanced-program/bridge/durable/latest.json', 'sqlite-process-restart'),
}


def read(root, profile):
    if profile not in PROFILES:
        raise Blocked('assurance_unknown_profile')
    marker, environment = PROFILES[profile]
    row = json.loads(bounded_read(local_path(root, marker), 8192))
    def pinned(reference):
        raw = bounded_read(local_path(root, reference['path']), 4*1024*1024)
        if sha256(raw).hexdigest() != reference['sha256']:
            raise Blocked('assurance_artifact_changed')
        return json.loads(raw)
    recorded, observation = pinned(row['grade']), pinned(row['stdout'])
    sys.path.insert(0, str(root / 'tools'))
    if profile == 'sbf-cpi':
        import advanced_sbf_cpi
        approved, _ = advanced_sbf_cpi.approval()
        if observation['binding'] != approved or observation['status'] != 'observed' or observation['stderr'] or not all(v is True for v in observation['containment'].values()):
            raise Blocked('assurance_cpi_runtime_incomplete')
        graded = advanced_sbf_cpi.grade(observation['stdout'])
        metrics = {'cases': graded['cases'], 'same-vm-recoveries': graded['same_vm_recoveries']}
    else:
        import advanced_durable_assurance
        approved, _ = advanced_durable_assurance.approval()
        graded = advanced_durable_assurance.grade(observation, approved)
        metrics = {'transitions': graded['transitions'], 'crash-boundaries': graded['crash_boundaries'], 'comparisons': graded['comparisons']}
    if recorded['status'] != graded['status'] or recorded['differences'] != graded['differences']:
        raise Blocked('assurance_saved_grade_disagrees')
    return {'schema': 1, 'profile': profile, 'environment': environment, 'status': graded['status'],
        'evidence_kind': 'runtime_observation', 'original_observation': row['stdout'], 'grade': row['grade'],
        'measurements': {key: {'value': value, 'unit': 'count', 'origin': 'independently_regraded_runtime'} for key, value in metrics.items()},
        'differences': graded['differences'], 'limits': graded['limits'], 'ai_opinions': [],
        'independent_acceptance': 'Separate completed source/runtime review required; successful regrading alone does not supply it.',
        'original_catalog_promotion': False, 'network': False}
