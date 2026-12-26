# Local DeFi audit workflow

## Launch on Windows

Open PowerShell and run:

~~~powershell
# Run from the repository root.
.\defi-audit.ps1
~~~

The launcher uses the Windows Python on PATH in isolated mode. The verified runtime for this workspace is Python 3.14 and the existing Ubuntu-24.04 WSL environment. Inventory, review, report rendering and evidence replay use the Windows process. Approved tool execution uses the existing isolated Linux runners. No API credentials are required for these steps.

~~~powershell
.\defi-audit.ps1 audit --help
.\defi-audit.ps1 audit engines
.\defi-audit.ps1 audit engines forge
.\defi-audit.ps1 audit engines --missing
~~~

The engine inventory lists each configured adapter's input route, supported language, dependencies, version when pinned in the adapter record, and output limits. File presence describes availability. Each approved run establishes readiness and tool status for its own inputs.

## Run the approved custody example

The example uses a project-owned educational lending and repayment fixture. Its scope and recipe already have reviewed source, documentation and observation bindings. The commands resume the existing audited result if it has already been produced.

~~~powershell
function Get-Sha256($path) { (Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant() }

$session = 'prototype-custody'
$scope = "specifications/audits/$session.json"
$recipe = "specifications/preparations/$session.json"

.\defi-audit.ps1 audit start --file $scope --sha256 (Get-Sha256 $scope)
.\defi-audit.ps1 audit inventory $session

$p = .\defi-audit.ps1 audit plan $session --file $recipe --sha256 (Get-Sha256 $recipe) | ConvertFrom-Json
$p | ConvertTo-Json -Depth 30
~~~

Review the plan's source and recorder digests, compiler compatibility, assumptions, and unassessed scope. The next command uses the exact printed approval. Queue-only schedules approved work and exits before compilation. You can close PowerShell after queueing.

~~~powershell
$approval = $p.approval_sha256
.\defi-audit.ps1 audit run $session --approval-sha256 $approval --queue-only
.\defi-audit.ps1 audit status $session --debug
~~~

In the next PowerShell window, return to the project root and retrieve the approval from the saved plan. This example has one plan. When a session has several plans, select the exact reviewed digest.

~~~powershell
# Run from the repository root.
$session = 'prototype-custody'
$progress = .\defi-audit.ps1 audit status $session --debug | ConvertFrom-Json
$approval = $progress.plans[0].approval_sha256

.\defi-audit.ps1 audit run $session --approval-sha256 $approval
.\defi-audit.ps1 audit packet $session --approval-sha256 $approval
.\defi-audit.ps1 audit history $session --approval-sha256 $approval --record
.\defi-audit.ps1 audit report $session --approval-sha256 $approval --format markdown
.\defi-audit.ps1 audit report $session --approval-sha256 $approval --format markdown --export
.\defi-audit.ps1 audit report $session --approval-sha256 $approval --format json --export
~~~

The export commands print the relative report path and its SHA-256. Reports live under the session's reports directory in runs/private-audits. Original observations and engine diagnostics are under runs/exports. The debug status and packet identify the job and evidence files.

Use the same audit run command to resume. A pending or running job never becomes a sealed successful report. The existing queue lease and attempt policy remains in effect. Use audit status with the debug flag before reissuing commands after an interrupted process. A recorded terminal failure needs a new reviewed plan if correcting the source or tool setup changes approved inputs. The original failed artifact remains available.

An approved queue-only command or pending resume can return exit 0. Read the status field. Exit 2 means the input, scope, or review was blocked. Audit run returns exit 3 for terminal tool failure and still records available error evidence. An exported report may document incomplete scope.

## Prepare a different authorized package

1. Place the supplied source within the project's assessments directory or use an existing approved fixture. Write a new scope record in specifications/audits. The custody example is a template for selecting source, documenting authorization, defining limitations, and binding approved documentation and optional references.
2. Run audit inventory to inspect declarations and dependencies. For Solidity use observer-draft to produce an observation-only recorder from explicit calls, outcome labels and component queries, or use package-draft with a reviewed existing recorder. Use assertion-template to prepare typed accounting relations. Review numeric expectations separately from the recorder.
3. Publish only the exact reviewed draft, check it with prepare-package or audit plan, then explicitly submit the printed approval. The approved recipe determines which tools can run in that package. Specialized tools remain separate bounded profiles.
4. Use audit packet and the original source files to review the implementation and evidence. Record a cited interpretation with audit review. The review file has the format explained in the auditor workflow.

~~~powershell
.\defi-audit.ps1 observer-draft --help
.\defi-audit.ps1 package-draft --help
.\defi-audit.ps1 assertion-template --help
.\defi-audit.ps1 prepare-package --help
.\defi-audit.ps1 native-source-draft --help
.\defi-audit.ps1 assessment-portfolio --help
~~~

The durable audit wrapper currently uses the integrated package workflow. Exact Go source admission has a separate pinned source runner available through the same launcher. The prepared Go example is in research/fresh-source/fresh-native-preparation.json. The isolated-source run stores its own approval, archive digests and raw case receipts.

~~~powershell
$n = Get-Content 'research/fresh-source/fresh-native-preparation.json' -Raw | ConvertFrom-Json
.\defi-audit.ps1 native-source-draft --file $n.spec_path --sha256 $n.spec_pin --execute-approval-sha256 $n.draft.preview_sha256
~~~

Use assessment-portfolio to regrade reviewed role mappings across previously sealed integrated packages. Its inputs and demonstrated limitations are documented in the practical assessment results. For an existing isolated model profile, inspect the engine's invocation record and use models with its preview flag before reviewing and registering the selected profile.

## Engine qualification

Use audit engines with the missing flag to identify absent dependencies. A supported language does not imply a compatible harness, ABI or source closure. Match the needed property to a measured capability. Reuse an existing adapter when its input and evidence scope fit.

For any proposed new engine, record its official upstream release or commit, verified artifact digest, dependencies and applicable licenses. Review transitive build inputs and scripts before enabling execution. Add the smallest local authorized positive and negative controls that demonstrate its distinct contribution. After a successful contained run, document resource limits, error handling and the normalized evidence type. Do installations separately under the applicable approval. The prototype does not install engines automatically.

## Operating modes

- Deterministic local operation uses the launcher and the approved runners.
- Direct coding-session review is the preferred AI-assisted route. Let the session read the approved source and invoke the same local CLI. Store interpretations as cited advisory records.
- Existing optional API-assisted flows retain their own provider configuration and authorization. API-assisted assessment has no dependency in the local launcher or audit session commands. Keep credentials outside review packets, logs and reports.

[Audit procedure](AUDITOR_WORKFLOW.md) · [Prototype validation](docs/PRIVATE_PROTOTYPE_RESULTS.md) · [Source preparation](docs/FRESH_SOURCE_TRANSFER_RESULTS.md) · [Portfolio evidence](docs/PRACTICAL_ASSESSMENT_RESULTS.md) · [Existing tool decisions](docs/TOOL_INVENTORY.md)
