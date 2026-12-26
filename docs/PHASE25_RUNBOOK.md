# Reproduce Phase 25

Use PowerShell from the approved local project, with the existing isolated WSL runner and pinned tool archives. These commands do not call the external AI providers.

```powershell
# Run from the repository root.
$py = (Get-Command python).Source
& $py -I -S -B tools/phase25_assurance.py
& $py -I -S -B tools/defensive_coverage.py --markdown
& $py -I -S -B tools/platform_inventory.py
& $py -I -S -B -m unittest discover -s tests -q
& $py -I -S -B tests/test_vault.py --wsl
```

The assurance command regrades the archived multi-source portfolio and finite sensitivity run. The two independent keys pin exact evidence digests. A replay generates a different evidence digest when the saved envelope contains a new job identity. A fresh runtime job can be attached to the same approved assertion plan without changing the archived grading rubric.

## Recheck the approved assertion plan and observed inputs

```powershell
$plan = 'specifications/assurance/phase25-multisource.json'
$pin = 'c173b11eef258288e4a5fd01d968bd46ec9bf1d93bf2361d8fd2b29e74a5fa34'
$bindings = @(
    '--job','credit=c6866dd761804aca9b2abb88d88a8be9',
    '--job','formal=b9ab2f350a394b329e83fad925c5b7b9',
    '--job','go=94d5979773ba4692916e62fd70ebf81a',
    '--job','proof=230bae28920a4231a19133df37921eb5',
    '--job','reference=94d5979773ba4692916e62fd70ebf81a',
    '--job','role=9dbbea3abc974b26b2c1137c31ae767e',
    '--job','rust=94d5979773ba4692916e62fd70ebf81a',
    '--job','state=12f1b9a6864a4a93a55fcef27e46a982',
    '--job','vyper=cd0ad986166645a49018376019bf2af0'
)
& $py -I -S -B src/assessment.py verify-assertions --plan $plan --sha256 $pin --validate-only
& $py -I -S -B src/assessment.py verify-assertions --plan $plan --sha256 $pin @bindings
```

## Replay the four approved local packages

The four names are registered in the current project. Run the corresponding enrollment commands from a new local project state.

```powershell
& $py -I -S -B src/assessment.py enroll p25-credit-solvency --source assessments/p25-credit-solvency --manifest-sha256 e3e0e2c1f6582e67db2240a9b9d8077e86f636a6d0ee28084e18d58fd6c012dd --authorize-local-analysis
& $py -I -S -B src/assessment.py enroll p25-role-lifecycle --source assessments/p25-role-lifecycle --manifest-sha256 050f7e1f81ab9599f2e417a65734d59e103b7fc941829f84c1ef6762b3f68662 --authorize-local-analysis
& $py -I -S -B src/assessment.py models p25-vyper-settlement --module E --engine vyper-admitted --vyper-source assessments/p25-vyper-settlement --vyper-sha256 7b077466761790675d37cbb95cc979af13e464cf74e90971693ec64f5f148874 --authorize-local-analysis
& $py -I -S -B src/assessment.py models p25-liquidity-sensitivity --module I --engine salib
```

```powershell
foreach ($project in 'p25-credit-solvency','p25-role-lifecycle','p25-vyper-settlement','p25-liquidity-sensitivity') {
    $job = & $py -I -S -B src/assessment.py start $project | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or -not $job.id) { throw "Unable to start $project" }
    & $py -I -S -B src/assessment.py report $job.id
    & $py -I -S -B src/assessment.py export $job.id
}
```

The Vyper profile requires the existing 0.4.3 bundle and exactly two compiled components and a local interface. The approved recorder contains pinned creation bytes for both components. The runner compares them and the reviewed ABI signatures before it executes the recorder. SALib uses the checked-in estimator subset and NumPy 2.2.6. Restore the NumPy bundle from the existing wheel lock if needed. [Local compiler setup](PHASE16_RUNBOOK.md) · [NumPy restore](PHASE17_RUNBOOK.md#restore-the-pinned-scipy-and-numpy-distributions) · [SALib source pins](FRAMEWORK_REUSE.md#phase-25-component-adoption)

## Independently derive the sensitivity labels

The following exact calculation uses binary basis contrasts. The runtime compares against conditional-variance arithmetic.

```powershell
@"
from fractions import Fraction
from itertools import product

states = list(product((0, 1), repeat=3))
outcomes = [max((40, 110)[w] - (50, 75)[r] - (0, 30)[b], 0) for w, r, b in states]
components = {}
for mask in states[1:]:
    signed_sum = sum(outcome * (-1) ** sum(a * b for a, b in zip(state, mask))
                     for state, outcome in zip(states, outcomes))
    components[mask] = Fraction(signed_sum, len(states)) ** 2

total_variance = sum(components.values())
for axis, factor in enumerate(("withdrawal", "reserve", "backstop")):
    main_axis = tuple(int(i == axis) for i in range(3))
    total_axis = sum(power for mask, power in components.items() if mask[axis])
    print(factor, components[main_axis] / total_variance, total_axis / total_variance)
print(outcomes)
"@ | & $py -I -S -B -
```

## Inspect the offline provider review plans

```powershell
& $py -I -S -B src/verification_review_phase25.py plan --role worker
& $py -I -S -B src/verification_review_phase25.py plan --role primary
Get-Content -Raw -LiteralPath 'research/phase25_provider_receipt.json'
```

The primary plan reads the redacted saved worker receipt. Both Phase 25 one-shot requests already ran. Proposed specification changes use the separate operator disposition format documented in the Phase 24 runbook. The operator judgment is stored independently of the original evidence. [Adjudication](PHASE24_RUNBOOK.md#operator-adjudication)
