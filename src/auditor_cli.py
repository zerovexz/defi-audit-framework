"""Command parsing and readable export for the local audit workspace."""
from hashlib import sha256

import auditor_catalog
import auditor_session as audit
from foundation import Blocked


def configure(parser):
    commands=parser.add_subparsers(dest="audit_action",required=True)
    commands.add_parser("guide",help="Show the local workflow entry points.")
    inventory=commands.add_parser("engines",help="List qualified adapters or inspect one.")
    inventory.add_argument("engine",nargs="?")
    inventory.add_argument("--missing",action="store_true")
    source_args(commands.add_parser("start",help="Bind an explicitly authorized local scope."))
    for name in ("inventory","status","plan","run","packet","review","history","report"):
        command=commands.add_parser(name)
        command.add_argument("session")
        if name in ("plan","review"):
            source_args(command)
        if name in ("run","packet","review","report"):
            command.add_argument("--approval-sha256",required=True)
        if name=="plan":
            command.add_argument("--state-reference")
            command.add_argument("--state-sha256")
        if name=="run":
            command.add_argument("--queue-only",action="store_true",help="Create resumable jobs and exit before execution.")
        if name=="status":
            command.add_argument("--debug",action="store_true")
        if name=="history":
            command.add_argument("--requirement",action="append",default=[])
            command.add_argument("--approval-sha256")
            command.add_argument("--limit",type=int,default=5)
            command.add_argument("--record",action="store_true",help="Bind reviewed context to a saved approval.")
        if name=="report":
            command.add_argument("--format",choices=("json","markdown"),default="json")
            command.add_argument("--export",action="store_true")


def source_args(parser):
    parser.add_argument("--file",required=True)
    parser.add_argument("--sha256",required=True)


def line(value):
    safe=str.maketrans({"<":"&lt;",">":"&gt;","[":"&#91;","]":"&#93;",chr(96):"&#96;"})
    return " ".join(str(value).split()).translate(safe)


def render(report):
    result=report["result"]
    conclusion=report["recorded_engine_conclusion"]
    lines=[f"# Local assessment {line(report['session']['id'])}","",
           f"**Report status** {report['status']}",f"**Evidence integrity** {report['validated_evidence']['status']}",
           f"**Recorded checked scope** {line(conclusion['checked_scope_status'])}",
           f"**Recorded overall assessment** {line(conclusion['status'])}",
           f"**Approval** {report['approval_sha256']}",f"**Sealed result** {result['path']} ({result['sha256']})","",
           "## Scope","",line(report["authorization"]),"",
           *[f"- {line(item)}" for item in report["scope_limits"]],"",
           "## Tool and job outcomes",""]
    for key,item in sorted(report["recorded_jobs"].items()):
        lines.append(f"- {line(key)} Ã‚Â· {line(item['status'])} Ã‚Â· job {line(item.get('job') or 'unassigned')}")
        for tool in item.get("tools",[]):
            lines.append(f"  - {line(tool['tool'])} Ã‚Â· {line(tool['status'])} Ã‚Â· {line(tool.get('code',''))}")
        if item.get("evidence_error"):
            lines.append(f"  - Evidence error {line(item['evidence_error'])}")
    evidence=report["validated_evidence"]
    lines.extend(["","## Comparison outcomes",""])
    if evidence["status"]=="verified_raw_replay":
        for row in evidence["checks"]:
            reason=f" Ã‚Â· {line(row['reason'])}" if row.get("reason") else ""
            values=f" Ã‚Â· observed {line(row['left'])}, expected {line(row['right'])} {line(row['unit'])}" if "left" in row else ""
            lines.append(f"- {line(row['id'])} Ã‚Â· {line(row['effective_status'])}{values}{reason}")
        if evidence.get("complete_state"):
            lines.append(f"- Complete-state trace Ã‚Â· {line(evidence['complete_state']['verdict'])}")
        lines.extend(["","### Original evidence",""])
        lines.extend(f"- {item['path']} ({item['sha256']})" for item in evidence["exports"])
    else:
        lines.append(f"Runtime replay did not qualify Ã‚Â· {line(evidence['code'])}. The recorded job outcome is retained above.")
    lines.extend(["","## Unassessed scope","",*[f"- {line(item)}" for item in report["unassessed"]],
                  "","## Supplemental references and history",""])
    for row in report["supplements"]:
        lines.append(f"- {line(row['kind'])} Ã‚Â· {line(row['artifact']['path'])} Ã‚Â· {line(row['scope'])}")
    for item in report["history_receipts"]:
        lines.append(f"- Reviewed historical context Ã‚Â· {item['path']} ({item['sha256']})")
    if not report["supplements"] and not report["history_receipts"]:
        lines.append("No supplemental reference was attached or retrieved for this report.")
    lines.extend(["","## Reviewer interpretation and remediation",""])
    for advisory in report["advisory_reviews"]:
        for row in advisory["items"]:
            lines.append(f"- {line(row['check'])} Ã‚Â· {line(row['status'])} Ã‚Â· {line(', '.join(row['refs']))}")
            lines.append(f"  - Interpretation Ã‚Â· {line(row['explanation'])}")
            lines.append(f"  - Proposed remediation Ã‚Â· {line(row['remediation'])} Ã‚Â· {line(row['remediation_validation'])}")
        for row in advisory["contradictions"]:
            lines.append(f"- Reviewer disagreement Ã‚Â· {line(row['check'])} Ã‚Â· recorded {line(row['deterministic'])} Ã‚Â· advisory {line(row['opinion'])}")
    if not report["advisory_reviews"]:
        lines.append("No separate reviewer opinion has been recorded.")
    lines.extend(["","Production assurance remains unestablished.",""])
    return "\n".join(lines)


def main(root,args):
    action=args.audit_action
    if action=="guide":
        return audit.WINDOWS_GUIDE,0
    if action=="engines":
        return auditor_catalog.engines(root,args.engine,args.missing),0
    if action=="start":
        return audit.start(root,args.file,args.sha256),0
    identity=args.session
    if action=="inventory":
        return audit.inventory(root,identity),0
    if action=="status":
        return audit.status(root,identity,args.debug),0
    if action=="plan":
        plan=audit.plan(root,identity,args.file,args.sha256,args.state_reference,args.state_sha256)
        return plan,2 if plan["status"]=="unsupported" else 0
    approval=args.approval_sha256
    if action=="run":
        outcome=audit.run(root,identity,approval,args.queue_only)
        failures={"failed","blocked","timed_out","cancelled","incomplete"}
        workers=outcome.get("engine_workers",{}).values()
        failed=any(item["status"] in failures or any(tool["status"] in failures for tool in item.get("tools",[]))
                   for item in workers)
        return outcome,3 if failed else 0
    if action=="packet":
        return audit.packet(root,identity,approval),0
    if action=="review":
        return audit.review(root,identity,approval,args.file,args.sha256),0
    if action=="history":
        if args.record:
            audit.selected(root,identity,approval)
        knowledge=audit.history(root,identity,args.requirement,approval,args.limit)
        if args.record:
            raw=audit.prep.encoded(knowledge)
            target=audit.folder(identity)+f"/history/{approval}/{sha256(raw).hexdigest()}.json"
            knowledge={**knowledge,"receipt":audit.publish(root,target,raw)}
        return knowledge,0
    if action=="report":
        report=audit.report(root,identity,approval)
        base=audit.folder(identity)+"/reports"
        receipts=[]
        for dig in audit.files(root,audit.folder(identity)+f"/history/{approval}"):
            path=audit.folder(identity)+f"/history/{approval}/{dig}.json"
            binding={"path":path,"sha256":dig}
            if audit.app.pin(root,path)!=binding:
                raise Blocked("audit_history_receipt_changed")
            receipts.append(binding)
        report["history_receipts"]=receipts
        output=report if args.format=="json" else render(report)
        if args.export:
            ext="json" if args.format=="json" else "md"
            raw=audit.prep.encoded(output) if ext=="json" else output.encode("utf-8")
            receipt=audit.publish(root,f"{base}/{sha256(raw).hexdigest()}.{ext}",raw)
            return {"status":report["status"],"report":receipt,"session":identity},0
        return output,0
    raise Blocked("audit_unknown_command")
