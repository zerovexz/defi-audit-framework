# DeFi Audit Framework

A local toolkit for assessing authorized DeFi code against written financial and security requirements. It coordinates source intake, approved execution, and evidence reporting from one PowerShell CLI. The included educational examples cover areas such as vault accounting, lending, settlement, and storage compatibility.

## What it does

- Inventories local source packages and checks which analysis routes fit their language, dependencies, and specification.
- Binds the reviewed source, recorder, and specification to an approval digest before running tools.
- Combines compatible compiler, runtime, static, property-based, and mathematical checks for the selected profile.
- Exports JSON and Markdown with original observations, tool errors, and requirements that remain unassessed.

The framework evaluates stated properties for the inputs and scenarios exercised. Evidence from a model, a compiler, and an implementation run carries different weight. See [Evidence interfaces](docs/EVIDENCE_INTERFACES.md) for how those outcomes are recorded.

## Quick start

Use Windows PowerShell or PowerShell 7 from the extracted repository root with Python 3.14 on PATH. The following commands need only Python's standard library. They require no credentials, tool downloads, or WSL setup.

~~~powershell
.\defi-audit.ps1 audit guide
.\defi-audit.ps1 audit engines
python -I -S -B src/foundation.py smoke
~~~

`audit engines` lists the configured adapters and whether their files are present. The smoke check verifies a synthetic ledger and writes a local record under `runs/`.

## Preview an educational custody assessment

The included example uses a project-owned Solidity custody fixture and a reviewed observation recipe. Previewing it registers the local scope and creates a plan without running a compiler or recorder.

~~~powershell
function Get-Sha256($path) {
    (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
}

$session = 'prototype-custody'
$scope = "specifications/audits/$session.json"
$recipe = "specifications/preparations/$session.json"

.\defi-audit.ps1 audit start --file $scope --sha256 (Get-Sha256 $scope)
.\defi-audit.ps1 audit inventory $session
$plan = .\defi-audit.ps1 audit plan $session --file $recipe --sha256 (Get-Sha256 $recipe) | ConvertFrom-Json
$plan | ConvertTo-Json -Depth 30
~~~

To execute this plan, first set up the [Ubuntu 24.04 WSL runner](docs/PHASE2_CONTAINMENT.md) and the [pinned Solidity tools](docs/VAULT_PIPELINE.md#dependencies-and-provenance). Then review the printed plan and follow the [runbook](USER_RUNBOOK.md) to submit the exact approval digest, inspect the result, and export the report. The source archive ships without engine binaries. Some extended tests and older reproduction notes expect separately restored runtimes or earlier local evidence.

For a new package, follow the [auditor workflow](AUDITOR_WORKFLOW.md) and [package preparation guide](docs/PRODUCT_PACKAGE_PREPARATION.md). Keep execution local and use sources you have permission to assess. AI provider examples ship disabled.

## Repository layout

| Path | Contents |
| --- | --- |
| `src/`, `defi-audit.ps1` | CLI, scope approval, queue, evidence, and reporting |
| `tools/` | Runner source, engine adapters, dependency locks, and notices |
| `fixtures/`, `assessments/` | Educational source packages and observation harnesses |
| `specifications/`, `references/` | Written requirements and independent reference calculations |
| `tests/`, `evaluation/` | Regression tests and synthetic expectations |
| `docs/` | Setup, workflow, and dependency references |

## Local tests

~~~powershell
python -I -S -B -m unittest discover -s tests -p test_foundation.py -v
python -I -S -B -m unittest discover -s tests -p test_package_observer.py -v
~~~

These two suites passed from a clean extraction, along with scope registration, source inventory, and plan creation for the custody example.

## Credits

Built with ChatGPT, directed by zerovexz, over many sessions. Packaged for
GitHub by ChatGPT. Before this publish, Claude checked the package for
secrets, ran the commands this README names, and removed one line that only
worked on the original author's own machine.

## Licensing

The project has no repository-wide license. Included third-party source retains its file-level terms and [license notices](docs/THIRD_PARTY_NOTICES.md).
