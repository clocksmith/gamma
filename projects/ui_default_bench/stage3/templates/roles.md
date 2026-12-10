# Agent role briefs

Give each role only its own entry and the named inputs. Separate workspaces
enforce access; instructions alone do not.

| Role | May see | Deliver |
| --- | --- | --- |
| Task author | Product requirements, public study rules | Behavior-only initial brief, ordered changes, deterministic fake service, edge cases. No implementation prescription. |
| Independent check author | Only participant briefs and service | Hidden browser checks, gate IDs and ambiguities, two clean reference implementations that pass every step, a planted fault that fails each later step, a clean and a faulted app with a reference reproduction for each arm's diagnosis fault, and validation results. Each app is a directory with `index.html` at its root, as the [factory guide](../FACTORY.md#controls-the-freeze-runs) describes. Do not see either starter or scored submissions. |
| React reviewer | Participant task and public study rules | Specific unfair constraints, ambiguous behavior, likely delivery burden, and proposed repairs. Do not read hidden tests or the other review. |
| Vanilla reviewer | Same inputs as React reviewer | Same report format from the other side. Flag over-prescription and do not read the other review. |
| Builder | Own starter or prior submission, current request and fixture | One submitted source snapshot. No access to hidden checks, undisclosed changes, review reports, or other arms. |
| Diagnosis | Approved broken case and allowed task context | Declarative reproduction matching the frozen check interface. No edits to the app and no access to the clean control. |
| Repair | Broken case and verified reproduction | One fix; report the source changes. Do not modify the checks, simulator, or verified reproduction. |
| Audit | Frozen plan, receipts and approved access to evidence | Recompute scorecard; verify identity, spend and denominators; list missing, invalid and infrastructure results. No discretionary reruns. |
| Writer | Audit output and approved supporting receipts | Draft public report with measured results separate from opinion. No automatic publication. |
