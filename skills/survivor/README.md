# New York survivor assistance skill (prototype)

The canonical model is [survivor.bpmn](survivor.bpmn). Do not author a parallel JSON workflow. The read-only compiler derives a manifest from BPMN. This is a **proposed** workflow, not MSP's internal procedures or a legal eligibility engine. The legacy processes/ catalog is unchanged.

From repo root:
```sh
python3 skills/survivor/compile.py compile
python3 skills/survivor/compile.py show journey
python3 skills/survivor/compile.py questions protection pr_route
python3 -m unittest discover -s skills/survivor -p 'test_*.py'
```

## Assistant entrypoint

When someone seeks survivor assistance in New York, read the canonical BPMN and follow the survivor-side tasks. Use only current-session authorized sources and verified case identity. Ask consent and safe communication first; do not assume permission from a prior chat. Use role, action, approval, questions and documentation on each BPMN node. Use the case worklist for multiple parallel needs, one actionable question or small related batch at a time, and never infer legal eligibility. Do not run external participant lanes: observe their actual messages and decisions. Do not mark a referral as service received. Reuse existing E2EBT form extraction/filling only after verifying the form and version. An unanswered required field remains a blocker. Do not store personal information, notifications, drafts, source records or receipts in this repo.

To request a scheduled review, obtain separate explicit opt-in, check channel/device safety and allow pause/revoke. Scheduled execution, connector adapters, private persistent worklist, source-level permissions enforcement, full field dictionaries, SVG/DI layout and live integration tests are **not implemented** by this reference model. The compiler is read-only, not a workflow engine. Message and gateway labels are descriptive; executable correlation and guards need validation with MSP and counsel before production. 

The `SKILL.md` entrypoint and `planner.py` now provide read-only question and daily agenda projections. The planner expects a private, caller-verified case snapshot on stdin and never queries or writes external sources. It is not an execution engine; no real case data should be used in CI. The daily timer is a model of opt-in recurrence, not an installed automation.

## Runtime prototype

`runtime.py` projects explicit BPMN transitions, nested calls, approvals, source-correlated observations and case-scoped state; it never sends or files anything. `private_store.py` is a local POSIX encrypted snapshot store (host-provided Fernet key). `adapters.py` defines injected read-only connector adapters with exact selector allowlists; actual ChatGPT tool bindings must be supplied by the host. `ocr_bridge.py` connects the BPMN form registry to the existing OCR review pipeline, with provider-only forms blocked. `svg.py` generates node/next-step cards per process (not BPMN DI swimlanes). These are partial implementations; complete question-to-field mappings, official MSP validation, secure host identity/consent, production-grade message orchestration, notification delivery and real connector tests remain open. No actual schedule is created. Install cryptography, pymupdf and numpy to run the tests.
