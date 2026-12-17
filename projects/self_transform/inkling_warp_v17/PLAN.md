North-star link: Can one resident Inkling learn different boundaries for the same work in 40 project roles from 16 corrections each, answer once for both projects and remove either project without changing the survivor?
Headroom check: Prior open jobs with two unrelated checks reached 128/160 with cached examples and 141/160 with retrospective code selection. No pair of fixed Inkling histories contained 144 complete answers. Here at least 140 of 480 items need different answers by project, so even an otherwise perfect project-blind rule fails on at least 29.2% across the stream. The actual later headroom is unknown until controls run. Do not transfer the earlier scores.

# Project-specific advice on a common item

**The question and evidence are identical for two projects, but a yes for one project need not mean yes for the other.** A model that has learned a subject can still miss what its owner wants. Test whether feedback carries that distinction and whether both judgments can use one read of the item.

## Regime audit and scope

The earlier work already covered twenty jobs and a range of file sizes. Increasing the size of an output adjustment, pooling mistakes across jobs, and using one whole job's prior accuracy to select its representation all missed useful properties. Stop fitting new thresholds on the old decisions. In particular the old score could rise if a model understood just one of two unrelated questions better. It did not measure competing preferences on the same evidence. Retain chat checks, explicit permission to learn, full costs and isolated removal.

These are new, fictional development cases. Use a separate author and scorer with no access to earlier cases or competing implementations. Keep the independent criterion sheets and labels off the model workers. Freeze judgments before ordering. Record any unresolved ambiguity and resolve before splitting or reject that family. Never read a previous reserve. This is a first test of the workload and cannot confer either rung on its own.

## Order and information

* Use the [shared brief](BRIEF.md). The unit is a family with two project roles. Twenty families, 24 items each. Order the items of each job by ascending hexadecimal SHA-256 of the UTF-8 string `paired-owner-v1/items/ID` with ID the item identifier. Order the 20 jobs in round r by the same construction on `paired-owner-v1/jobs/r/ID` with r a decimal integer from 0. Do not stratify on answers. Retain the same sequence for every arm.
* Every job sees 16 earlier items answered before feedback. Follow with eight items per job without updating. Supply title, question, item and the selected projects. Each project may use only its own earlier labels, or both label sets for a joint request. There is no access to project criteria or future labels. No special ordering by label. Only the owner confirms an answer. No action is performed.
* The primary score is exact agreement on both decisions for the 160 later requests. Also show all 320 learning turns, complete results on conflicting and on agreeing items, each project separately, job-level wins and losses, and the mistakes when changing whether both projects are present. Show family counts as well as request counts. An error corrected by a person is still a model error.

## First physical screen

Start with controls. Use the same Reploid scheduler, unmodified 48-visit computation, neutral 3,000-token shared conversation, all experts present and memory limits from the earlier direct trial. Independently check the boot and final bank, the exact chat hash and both facts. Charge all confirmations, history storage, repeats, selection and rebuilding. No live service changes or user data. Keep a single private GPU worker. Test on two toy jobs before scoring. Record failures.

* **Alone.** Keep two independent histories per family, each with its own question and its version of the examples. Answer Yes or No twice. This is the clean behavior one project receives when its partner is absent. Equal prompts and input sharing may reuse an identical first computation. Measure actual work.
* **Together.** Keep both decisions side by side on the same examples. Answer A then B using ordinary Yes or No outputs. B sees A's proposal. In teaching always store both confirmed answers. This baseline also reads the item once.
* **Set.** Keep the same paired examples. Use one ordinary word for a set of projects. Take one constrained choice among None, A, B and Both. A or B on its own means only that project. The per-project files hold the same owner decisions as in the other methods. Compare the saved input, inference and update work to both controls. Count a mistake on either project as a failed set. Model logits, answer order, route and history records are possible inputs to an independent check. A one-token output by itself proves no advantage.
* **Plain and retrieval.** Include the set wording without demonstrations and with the nearest four previously labeled items from this family. Disclose the absence of a trained mapping at cold start. A no-feedback model can use its own priors for each project. Also calculate the ceiling for any method forced to give the same decision to both projects.

Repeat one later item per family with unchanged history. On representative removals drop the joint state, reconstruct one project from only its saved and approved file, and compare against the alone history with the same chunk boundaries. Require the surviving decisions, logits, bank, routing and history to match before using a rebuilt lesson. A removal that requires reading saved examples is not instant. The original chat must remain available, with the original facts. This is advisory, with no committed answer in chat.

## Decisions

This exercise asks whether a shared representation is viable before further optimization. Prefer a simpler method with equal quality and lower total cost. Continue with joint representation only if it matches the number correct on conflicting items and total complete answers from separate histories while reducing measured elapsed time or retained history. Otherwise keep solo histories as the quality reference and quantify which choices leaked between projects. Include cache preparation and removal when comparing costs. One physical recording is descriptive. Close a performance claim when the advantage is smaller than noise.

Before any promotion test, compare the best ordinary application program, calibrated prompting, retrieval, ordinary and activated adapters and a larger generic peer under the same information and resource ceilings. Require an exact, reproducible mechanism advantage over the strongest fair rival, predeclared criteria for that claim, a fresh unseen comparison, blinded grading and independent replay. A changed user preference or a prompt that ties the mechanism is useful product evidence only.
