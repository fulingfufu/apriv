# APRIV: Agent Post-Rollback Integrity Verifier

**Specification Version:** 0.1.0  
**Document Status:** Draft  
**Project Stage:** Early Implementation\
**Implementation Status:** Windows/NTFS baseline capture and `UNKNOWN` verification reports under the built-in default policy are available. Trusted `PASS` and `DRIFT` remain implementation targets. [Implementation progress](PROGRESS.md)\
**Current MVP scope:** `capture → compare → classify → report` for real fixtures; USN, VSS, signature anchors and external anchoring are not part of it. Development principles and scope: `docs/PRINCIPLES.md`.\
**Normative Language:** English is normative; `SPEC.zh-CN.md` is a translation.  
**Defined Terms:** Section 1.1  

> “Don’t trust the rollback report — verify the real state.”

## 1. Project Overview

APRIV (Agent Post-Rollback Integrity Verifier) is an independent, read-only verification framework used to assess whether a system, after a rollback operation has been performed, satisfies predefined recovery requirements.

APRIV does not perform rollback operations, repair damaged state, or replace existing recovery mechanisms. Instead, it independently observes the post-rollback state, evaluates it against a validated recovery baseline and predefined recovery invariants, and generates evidence-based verification results.

The core goal of APRIV is to make rollback outcomes independently verifiable rather than relying solely on the success report issued by the rollback mechanism itself.

This document distinguishes the long-term project vision from the specific requirements and evaluation targets of version 0.1.0. Features and scenarios described as targets are not claims of existing implementation.

### 1.1 Terms Used in This Specification

Three words recur throughout this document and are not interchangeable here.

| Term | Meaning in this specification |
|---|---|
| Rollback | The operation that attempts to return a system to an earlier state. |
| Restore / restoration | The act of writing earlier state back. A rollback mechanism performs restoration. |
| Recovery | The resulting state of the system after a rollback, together with whatever repair has occurred, assessed against recovery requirements. |
| Recovery point | The state a rollback claims to return to. A baseline is evidence about a recovery point; it is not the recovery point itself. |
| Discrepancy | A confirmed mismatch between observed state and a required recovery invariant. Reported as DRIFT. |

Two phrasing rules follow from these definitions:

- "The rollback succeeded" means only that the rollback mechanism reported success. It never means that recovery has been verified.
- A verification classifies recovery, not the rollback operation. PASS is a statement about observed state within a declared scope, not a statement about the competence of any recovery component.
- Translations must preserve this distinction. Where a translation lacks two words for these senses, it must declare the term it uses for the write-back action and must not use that term for the resulting state.

## 2. Problem Statement

When executing tasks, an AI Agent may modify files, databases, configurations, application data, and other external resources.

When an Agent makes a mistake, a rollback mechanism may attempt to restore the system to an earlier state. However, a rollback operation reporting success does not mean that all relevant state has actually been restored.

Potential problems include:

- Partial modifications remain after rollback.
- Only some affected state is recovered.
- Recovery outcomes are inconsistent across different resources.
- The rollback mechanism reports success without sufficient evidence.
- Some resources cannot be inspected.
- The state being inspected changes during verification.
- The recovery baseline itself is incomplete, invalid, or untrustworthy.

Existing recovery and integrity tools address different parts of this problem, including version history, snapshots, file integrity monitoring, and state comparison. APRIV focuses on the independent assessment of whether a recovery operation satisfies explicitly declared recovery requirements, within a declared scope and under declared trust assumptions.

## 3. Project Vision and Scope

### 3.1 Long-Term Vision

The long-term vision of APRIV is to establish a general-purpose post-rollback integrity verification framework capable of covering different types of state domains.

Potential state domains include:

- File systems and workspaces.
- Databases.
- Application and service configurations.
- Agent memory and internal state.
- External APIs and remote services.
- Multi-Agent environments.
- Other observable external resources.

The long-term goal is to support heterogeneous systems while preserving clearly defined verification boundaries, traceable evidence, and explicit trust assumptions.

These items belong to the project vision and do not represent features that must be implemented in version 0.1.0.

### 3.2 Scope of Version 0.1.0

Version 0.1.0 aims to establish and evaluate a minimal, repeatable end-to-end verification process.

The initial evaluation targets include:

- Obtaining or establishing a recovery baseline and evaluating its trust properties.
- Defining a limited set of recovery invariants.
- Independently observing the post-rollback state.
- Comparing the observed state against the baseline and recovery invariants.
- Identifying confirmed state discrepancies.
- Distinguishing confirmed discrepancies from cases where no reliable conclusion can be drawn.
- Declaring the verification scope, the invariant set applied, the control independence level, the isolation-domain level, and the cited policy instance.
- Generating a structured verification report with supporting evidence and limitations.

A workspace file-system adapter is a proposed first experimental domain. Its purpose is to exercise the verification model, evidence format, and result classification in a controlled environment. A basic file comparison implementation alone is not considered the project's long-term technical contribution.

SQLite or other state domains may be considered in later experiments. The final implementation scope will be determined through technical research and prototype evaluation.

Version 0.1.0 does not aim to support all Agents, rollback mechanisms, databases, or external services.

## 4. Design Principles

### 4.1 Independence

APRIV should not rely exclusively on the Agent or rollback mechanism being evaluated to control verification, supply evidence, or determine the result.

Independence is not a binary property and is not a single scale. Each verification must separately declare its control independence level (C) and its isolation-domain level (I). These are different properties: a verification can be triggered from outside the evaluated system and still share a kernel with it, or run on a separate host while being triggered by the Agent it evaluates. See Section 6.

### 4.2 Read-Only Verification

APRIV must not modify the business state being verified. Business state means the resources declared in the verification scope.

Manifests, evidence, reports, and policy instances may be written to APRIV-managed storage outside the declared scope. Those writes are not modifications of business state only if the storage is excluded from the scanned root (`MANIFEST.md` §7). If that exclusion cannot be established, PASS is not permitted.

If observation operations inevitably produce side effects, adapters must describe and record them. The initial implementation should avoid operations that may modify or consume the state being verified.

### 4.3 Evidence-Based

Every verification conclusion must be supported by identifiable evidence traceable to its source and collection operation.

### 4.4 Fail-Closed

When evidence is insufficient, incomplete, conflicting, stale, or unreliable, APRIV must not interpret the result as successful verification.

UNKNOWN must never be automatically converted to PASS.

### 4.5 Explicit Verification Scope

Every verification must state what was checked, what was not checked, and which limitations affect the conclusion.

A successful verification does not imply that unobserved resources have also been recovered.

### 4.6 Extensibility

The verification model should allow new state domains, adapters, and verification methods to be added without redesigning the entire framework.

### 4.7 Verifiable Claims

APRIV must distinguish between properties it has actually checked, properties it assumes, and properties it cannot establish. Reports must not imply stronger guarantees than the evidence supports.

## 5. Core Concepts

### 5.1 Recovery Baseline

A recovery baseline is a reference state used to evaluate the state observed after rollback.

A stored baseline record identifies a baseline that was successfully captured and saved. It MUST reference a readable manifest and MUST include a unique `baseline_id`, the capture completion time, and the declared `recovery_point_id`. When a baseline is created for a task, its record MUST also include an explicit `task_id`. A manually created baseline need not name a task until it is selected for verification.

Every verification request MUST explicitly select one stored baseline through the user or the Host. APRIV MUST NOT infer a baseline from timestamps, recency, or task order. A user MAY select a baseline other than the one originally created for the task; that selection MUST be explicit and recorded, and does not itself establish relevance or any other trust property.

Successful creation establishes availability only; it does not establish trustworthiness. A baseline is not automatically trustworthy merely because it exists or can be read. Its provenance, capture conditions, integrity protection, completeness, and relevance to the intended recovery point must be evaluated.

Possible baseline sources include independently captured snapshots, trusted version histories, protected manifests, database snapshots, or other verifiable records.

A success report issued by the rollback mechanism under evaluation must not, on its own, be treated as proof that the baseline is trustworthy or that recovery has succeeded.

### 5.2 Validated Baseline

A validated baseline is a recovery baseline for which APRIV has evaluated the required trust properties for the declared verification purpose.

Validation is relative to declared requirements and assumptions. It does not establish that the baseline represents an objectively correct historical state in every respect.

If required baseline properties cannot be established, the verification result must be UNKNOWN.

### 5.3 Recovery Invariants

Recovery invariants are conditions that must be satisfied after rollback.

Examples include:

- A resource is identical to a specified prior value.
- No unauthorized modifications remain.
- Consistency is maintained across related resources.
- Predefined state constraints are satisfied.

Not all recovery invariants require byte-for-byte equality.

A domain profile may define a default invariant set that applies when no explicit invariant list is supplied; the workspace file-system profile defines such a set (`MANIFEST.md` §9). Explicit invariants take precedence over the default for the resources they name. A report must state which set was applied and whether an explicit invariant narrowed it. A domain profile that cannot express explicit invariants must report that limitation rather than invent a syntax.

### 5.4 Observed State

The observed state is the state independently collected by APRIV after the rollback operation has completed.

### 5.5 Evidence

Evidence is information used to support a verification conclusion.

Examples include:

- File contents and hash values.
- Database records.
- Version identifiers.
- Timestamps.
- Snapshot references.
- Signed manifests.
- Structured observation results.
- Adapter and observer metadata.

Evidence should be traceable to its source, collection time, collection method, and associated verification operation.

### 5.6 Verification Scope

The verification scope defines the resources, conditions, and boundaries covered by a verification.

It must identify relevant resources and disclose excluded, unsupported, or inaccessible parts. A scope may be expressed as a domain-default whole-tree scope; where it is, the report must say so and the coverage claim is limited to that tree plus declared exclusions. A scope expressed as an explicit resource list must name each resource.

### 5.7 Trust Boundary

A trust boundary identifies which components, identities, storage locations, and processes are trusted, partially trusted, or treated as potentially faulty or compromised for a particular verification.

Trust assumptions must be explicit and must not be silently generalized beyond the declared scope.

## 6. Threat Model and Independence Model

### 6.1 Purpose

The threat model defines the entities APRIV evaluates, the failure or adversarial behaviors considered, the assets that require protection, and the assumptions under which a verification result is meaningful.

APRIV is intended to detect incomplete or incorrect rollback outcomes and to make limitations visible. It is not, by itself, a complete defense against a fully compromised host, kernel, hypervisor, firmware, or physical infrastructure.

### 6.2 Relevant Entities

The initial threat model distinguishes the following entities:

- **Agent:** The task-executing system that may modify resources.
- **Rollback Mechanism:** The component that attempts to restore resources.
- **APRIV Verifier:** The component that collects observations, evaluates invariants, and classifies results.
- **Baseline Provider:** The component or process that creates or supplies the recovery baseline.
- **Evidence Store:** The location in which baseline material, observations, and reports are retained.
- **Agent Host / Runtime:** The component that schedules Agent tasks and may control lifecycle events or execution permissions.
- **Adapter:** An integration component that connects APRIV to a specific Agent environment or state domain.

One product may implement multiple roles. If roles share identities, processes, privileges, or storage, that coupling must be disclosed.

### 6.3 Assets to Protect

Relevant assets include:

- Baseline contents and provenance metadata.
- Baseline integrity references, signatures, and keys.
- Observed-state evidence.
- Verification reports and result classifications.
- Verification configuration and recovery invariants.
- Adapter configuration and credentials.
- Verification scope and coverage declarations.

### 6.4 Threats and Failure Conditions

The initial threat model considers at least the following conditions:

1. **Agent-caused incomplete recovery:** The Agent or its rollback workflow leaves residual modifications.
2. **Rollback mechanism failure:** The rollback mechanism reports success despite incomplete or incorrect restoration.
3. **Baseline tampering:** A baseline or its metadata is modified after capture.
4. **Baseline misrepresentation:** A baseline is authentic but does not represent the intended pre-task or recovery state.
5. **Evidence tampering:** Observations or reports are modified, replaced, or selectively omitted.
6. **Observation interference:** The evaluated system changes state during observation or interferes with collection.
7. **Privilege overlap:** The evaluated Agent or rollback mechanism can modify resources used to store or validate evidence.
8. **Adapter failure or dishonesty:** An adapter returns incomplete, misleading, stale, or incorrectly scoped observations.
9. **Host-level compromise:** The operating system, kernel, hypervisor, or infrastructure controlling both the evaluated system and verifier is compromised.
10. **Coverage gaps:** Required resources cannot be observed, or the declared scope does not include all relevant state.

What version 0.1.0 actually addresses is narrower than this list, and a report must not imply otherwise:

| Threat | Addressed in 0.1.0 | Residual |
|---|---|---|
| 1 Incomplete recovery | Tree comparison against the baseline (`MANIFEST.md` §10) | Correct only within the declared scope |
| 2 Rollback misreports success | Independent capture and comparison, conditional on the C and I levels | C0 and C1 results cannot distinguish a skipped verification from a completed one |
| 3 Baseline tampering | `root_hash` plus a protected expected value (`MANIFEST.md` §8) | An unprotected reference cannot establish integrity; changes to capture or provenance metadata outside the state projection are not covered |
| 4 Baseline misrepresentation | `recovery_point_id` accepted by the cited policy | The policy may accept the wrong point |
| 5 Evidence tampering | `manifest_digest`; no signature scheme exists in 0.1.0 | An unsigned report cannot prove its own integrity |
| 6 Observation interference | Quiescence declaration and change-during-hash detection | Time-based detection is not proof |
| 7 Privilege overlap | Declared I level and evidence-store exclusion | I1 shares the kernel |
| 8 Adapter dishonesty | Adapter declarations and schema validation | Not solvable within 0.1.0 |
| 9 Host-level compromise | Not addressed (Section 6.5) | Explicitly out of scope |
| 10 Coverage gaps | Scope declaration and gap classification; every gap is recorded and disclosed | Any coverage gap blocks PASS. A gap does not change the comparison outcome: with no confirmed difference the result is UNKNOWN; with a confirmed difference it is DRIFT and the gap is disclosed. No policy field can waive a gap |

Threats 8 and 9 are not mitigated in version 0.1.0. A report that does not disclose this is non-conformant.

### 6.5 Out-of-Scope Adversaries and Limitations

Version 0.1.0 does not claim protection against a fully compromised operating system kernel, hypervisor, firmware, or physical host.

A verifier running on the same compromised host may be deceived even if it uses a separate process or account. Stronger isolation may require a separate security domain, host, or externally anchored trust service.

APRIV must disclose when its assumptions do not cover these threats. It must not describe process separation or a separate user account as proof of complete independence.

### 6.6 Independence Has Two Axes

Independence is not one property. It combines two properties that do not imply each other:

- **Control independence:** which party decides whether, when, on which scope, and for how long a verification runs, and whether the evaluated party can suppress, redirect, delay, or substitute it.
- **Isolation-domain independence:** where the verifier, its evidence store, and its integrity references live relative to the evaluated system, and which failure domains they share.

An externally triggered verifier may still share a kernel with the evaluated system. A verifier on a separate host may still be triggered by the Agent it evaluates. Every report must therefore declare both levels separately. A single combined "independence level" must not be used as shorthand for both.

The C and I levels are arrangements, not a total order. Declaring C3 does not establish that C2's conditions were evaluated or satisfied, and declaring I2 establishes nothing about who controlled the verification. Only each level's description is binding, not its position in the numbering.

### 6.7 Control Independence Levels (C)

| Level | Description | Typical limitation |
|---|---|---|
| **C0 — Self-Reported** | The evaluated Agent or rollback mechanism supplies its own result or evidence; no independent trigger exists. | Nothing outside the evaluated party controls the verification. |
| **C1 — Agent-Invoked** | The Agent invokes APRIV, but the Agent or its runtime controls when invocation happens and whether the process continues. | Invocation is voluntary. At C1, a skipped, delayed, or abandoned verification cannot be distinguished from a completed one by inspection of the result alone. |
| **C2 — Host-Coordinated** | The Agent Host or runtime triggers APRIV through lifecycle hooks or a controlled execution interface, and the evaluated Agent cannot cancel or redirect it. | The Host may share privilege, storage, or failure domains with the evaluated system; that is governed by the I level, not this one. |
| **C3 — Externally Controlled** | A party outside the evaluated execution authority triggers and manages the verification, independently of the Agent host that runs the task. | The external controller itself must be trusted for availability and correctness. |

Rules:

- A verification may declare only the highest level whose description is fully satisfied.
- If the evaluated Agent, its tool layer, or the rollback mechanism can skip, cancel, redirect, or substitute the verification, the report must not claim C2 or above.
- If the party that triggered the verification cannot be identified, the control level is UNKNOWN.
- The C level concerns who triggers verification. It does not establish that observations are trustworthy; that depends on the I level and on baseline trust (Section 7).

### 6.8 Isolation-Domain Levels (I)

| Level | Description | Typical limitation |
|---|---|---|
| **I0 — Shared Process or Privilege Domain** | The verifier runs inside, or with the same privilege and filesystem access as, the evaluated object. | The evaluated party can alter evidence, force a result, or disable the verifier. |
| **I1 — Separate Process or Identity, Shared Host** | The verifier and its store use a separate process or account but share the host and kernel. | A host-level or kernel-level adversary can defeat this arrangement entirely (Section 6.5). It must not be described as protection against that adversary. |
| **I2 — Separate Host or Security Domain** | The verifier and its protected evidence storage are isolated from the evaluated object at host, security-domain, or externally anchored level. | The baseline source, the anchoring service, and the external controller remain trust assumptions that must be declared. |

Rules:

- I1 must never be presented as protection against a privileged host-level adversary.
- I2 requires both: the evaluated party has no write path to baseline, evidence, or report storage, and at least one of — integrity references protected inside the separate domain, or integrity references anchored outside it.
- A verifier sharing the evaluated party's privilege domain cannot declare I2, regardless of where its integrity references are anchored.
- Isolation says nothing about control independence. I2 combined with C1 is still a verification the Agent can skip.
- If the actual arrangement cannot be determined, the isolation level is UNKNOWN.

### 6.9 Required Declarations

Every verification report must declare, as separate fields:

- Control independence level (C), or UNKNOWN.
- Isolation-domain level (I), or UNKNOWN.
- The component and identity that triggered the verification.
- Whether the evaluated Agent, its tool layer, or the rollback mechanism can write to baseline, evidence, or report storage.
- Shared failure domains among verifier, evidence store, baseline source, and evaluated system.
- The time source of every timestamp, and whether that source lies inside the evaluated trust boundary (Section 11.1).
- The verification policy identifier and the party that defined it, with that party's relationship to the evaluated entities (Section 6.10).
- Known limitations and unverified assumptions.

No combined C+I label may be invented. The single-axis "L0–L3" labels used in earlier revisions of this document are withdrawn and are not part of this specification.

### 6.10 Verification Policy Provenance

A verification is always evaluated against a policy, whether or not the policy is written down. The policy determines which baseline trust dimensions are mandatory, which C and I levels are acceptable, and what evidence counts as sufficient. Coverage-gap handling is fixed by the domain profile (`MANIFEST.md` §10.3): a policy cannot make a gap pass.

PASS means that the declared policy was satisfied. It does not mean that the policy was defined by anyone outside the arrangement under evaluation.

The report must declare:

- The policy identifier and version, or that the policy was implicit.
- The party that defined the policy.
- That party's relationship to the Agent, the rollback mechanism, the Agent Host, and the evidence store.
- Whether any evaluated party could modify the policy during the task or during the verification.
- The resulting limitation on the conclusion.

A policy defined solely by the evaluated party remains usable for self-assessment, but must be reported as such and must not be presented as third-party assurance.

A policy must be an instance of the schema in [POLICY.md](POLICY.md). Every report must cite the policy instance, its digest, and the specific fields the conclusion depends on; a result citing none cannot claim PASS.

When a verification declares no policy, it must use the complete default instance in `POLICY.md` §4 and record its use in the report. A declared policy instance that lacks any required field is invalid and contributes `invalid_policy` under `POLICY.md` §3. Implementations must not fill in missing fields or substitute their own thresholds.

### 6.11 Execution Gating

An instruction in a system prompt asking an Agent to invoke APRIV does not constitute an enforceable execution gate.

A mandatory gate requires control by a component that can actually prevent or delay task execution, such as an Agent Host, scheduler, or runtime with appropriate authority.

APRIV may expose integration interfaces for such controls, but the existence of an interface does not prove that a host has enforced it. Reports and documentation must distinguish voluntary invocation from host-enforced execution control.

A user decision to continue other task work after a baseline capture failure does not create a baseline and does not authorize verification to start without one.

## 7. Baseline Trust Model

### 7.1 Trust Is Not Implied by Availability

A baseline being present, readable, hashed, or signed does not by itself prove that it represents the correct recovery point.

APRIV must evaluate baseline properties relevant to the declared verification purpose and record the assumptions that remain.

### 7.2 Baseline Trust Dimensions

Baseline trust should be evaluated across at least these dimensions:

- **Provenance:** Who or what created the baseline, and under which identity?
- **Capture context:** When and under what execution or quiescence conditions was it captured?
- **Integrity:** Is there evidence that the baseline has not changed since capture?
- **Completeness:** Does it cover the resources required by the declared scope?
- **Relevance:** Does it correspond to the intended pre-task or recovery point?
- **Isolation:** Could the evaluated Agent or rollback mechanism alter the baseline or its trust metadata?
- **Freshness:** Is the baseline sufficiently current for the verification being performed?

The required dimensions and acceptance criteria may vary by state domain, but the report must identify which dimensions were evaluated and which were not.

The establishment conditions in version 0.1.0 are:

- **Provenance:** Provider and identity are recorded and match the source explicitly accepted for this verification.
- **Capture context:** Capture timing, time source, adapter, and declared execution or quiescence conditions are recorded. Any applicable policy requirement must also be satisfied.
- **Integrity:** Established only through the protected integrity-reference rules in `MANIFEST.md` §8.
- **Completeness:** Capture completed for the declared scope, with no undisclosed or unresolved coverage limitation affecting required resources.
- **Relevance:** The baseline's `recovery_point_id` exactly matches the value explicitly accepted by the user or Host for this verification under the cited policy.
- **Isolation:** Relevant write paths are declared and the separation required by the cited policy is satisfied.
- **Freshness:** The baseline capture completion time falls inside the window declared by the policy; freshness is a policy property, not an adapter property.

Explicit selection of a baseline does not itself establish any of these dimensions. A required dimension that is not established must prevent PASS.

### 7.3 Baseline Protection Mechanisms

Possible mechanisms include:

- Storing baselines outside the evaluated workspace.
- Separate identities and access-control boundaries.
- Read-only or immutable storage where supported.
- Cryptographic hashes and signed manifests.
- Append-only or versioned evidence storage.
- Merkle roots for large collections of evidence.
- External timestamping or anchoring of integrity references.
- Independent backup of baseline metadata and verification keys.

These mechanisms provide different guarantees. A hash detects changes only when the expected hash is itself protected. A signature authenticates a statement by a key holder but does not prove that the signed baseline was correct at capture time. A Merkle root supports integrity checking but does not independently establish baseline correctness or completeness. External anchoring can strengthen tamper evidence but does not eliminate trust in the original capture process.

No single mechanism should be described as solving the entire baseline trust problem.

### 7.4 Baseline Trust Failure

If a baseline property required by the verification policy cannot be established, APRIV must not output PASS.

The result must be UNKNOWN. A confirmed discrepancy may not be reported against a baseline whose required trust properties are unestablished: such a baseline can show that two observations differ, but not that the difference is a deviation from the intended recovery point. Reporting DRIFT there would present an unreliable reference as a trustworthy one.

A baseline supplied solely by the Agent or rollback mechanism under evaluation must not automatically be considered trustworthy.

Explicit selection of a baseline by a user or Host does not establish its trustworthiness. If required trust properties are unestablished, APRIV MAY perform and retain a diagnostic comparison, but the final verification result MUST be UNKNOWN. Raw differences from such a comparison MUST NOT be presented as confirmed recovery discrepancies or used to produce DRIFT.

### 7.5 Baseline Capture and Execution Quiescence

A baseline may be invalid for its intended purpose if it is captured while relevant state is changing.

Where required and supported, baseline acquisition should use a controlled quiescence or snapshot mechanism. This may include pausing task scheduling, waiting for managed operations to finish, restricting writes, or using a state-domain snapshot facility.

A simple idle-status response or process check is not proof that no relevant activity can occur. A quiescence claim must identify the controlled execution domain, the mechanism used, and the limitations.

APRIV must distinguish:

- **QUIESCENT:** The required controlled domain is confirmed stable under the declared mechanism.
- **BUSY:** Relevant activity is known to be ongoing.
- **UNKNOWN:** The system cannot establish whether relevant activity is ongoing or prevent new activity.

Only a quiescence state that satisfies the baseline policy may permit a baseline to support PASS. A capture that does not satisfy that policy MAY be retained as a baseline with explicit trust limitations. This does not prove that unrelated external resources are idle.

Baseline capture succeeds only when the baseline record and its referenced manifest have been completely saved and can be read back. A partial, unreadable, or unregistered artifact is not a successfully created baseline. Capture success does not imply that any trust dimension has been established. A capture failure produces no selectable baseline.

## 8. Architecture and Integration Model

### 8.1 Architectural Direction

The long-term architecture may include:

- **APRIV Core:** Shared verification concepts, baseline and evidence handling, invariant evaluation, result classification, and report generation.
- **APRIV Runtime:** Management of accepted baseline and verification tasks, including task status and lifecycle independent of a particular Agent conversation where the host permits it.
- **Integration Interfaces:** Standardized interfaces through which Agent Hosts, Agents, and external applications can interact with APRIV.
- **Adapter System:** User- or third-party-developed integrations for specific Agent environments, state domains, and collection methods.
- **User Interface:** Configuration of integrations, workspaces, baselines, verification policies, and reports.

This is a target architectural direction, not a claim that these components currently exist.

### 8.2 Adapter Responsibilities

An adapter may declare:

- Supported Agent environments or state domains.
- Supported baseline acquisition and observation operations.
- Required permissions and credentials.
- Evidence formats and provenance information.
- Consistency and concurrency guarantees.
- Known limitations and unsupported resources.
- Potential side effects of read operations.
- Adapter version and compatibility information.

Adapters should expose capabilities and limitations in a machine-readable form where practical. APRIV Core must not assume that an adapter's declaration is independently verified merely because it is provided by the adapter.

### 8.3 Integration and Enforcement

APRIV may support voluntary Agent invocation, Host-managed integration, and host-enforced execution gates.

These are distinct integration modes. Only a Host or runtime with actual execution control can enforce a mandatory gate. APRIV must not claim enforcement merely because an Agent prompt, tool description, or API endpoint requests invocation.

### 8.4 Runtime Independence

The long-term Runtime may continue an accepted APRIV task after an Agent conversation is paused or cancelled, provided the host and runtime remain operational and the task has been accepted.

This does not imply survival after operating-system shutdown, process termination, host failure, or loss of required resources unless a specific deployment architecture provides and tests those guarantees.

## 9. Verification Model

The initial verification process includes:

1. **Baseline Acquisition:** Explicitly select an existing, saved, readable baseline and evaluate its required trust properties.
2. **Scope and Invariant Definition:** Determine the resources to be checked and whether the domain-default invariant set or an explicit list applies (Section 5.3).
3. **Independence Assessment:** Determine and record the control independence level (C), the isolation-domain level (I), the provenance of the verification policy, and the relevant trust boundaries.
4. **State Observation:** Independently collect the post-rollback state.
5. **Evidence Validation:** Check evidence availability, integrity, completeness, freshness, and relevance.
6. **Invariant Evaluation:** Evaluate the observed state against the baseline and recovery invariants.
7. **Result Classification:** Evaluate the cited policy fields and classify the result as PASS, DRIFT, or UNKNOWN, recording a machine-readable reason where one applies, and recording that none applies otherwise.
8. **Report Generation:** Generate a structured report containing evidence, trust assumptions, independence declarations, and limitations.

Before baseline validation, state observation, or comparison begins, the selected baseline record MUST exist and its referenced manifest MUST be readable. If no baseline was explicitly selected, no such record exists, or the selected manifest cannot be read, APRIV MUST NOT start the verification and MUST NOT emit PASS, DRIFT, or UNKNOWN as a verification outcome. APRIV MAY return an operational error describing the failed precondition.

Once a readable baseline candidate has been selected, schema validation and trust evaluation proceed under the existing rules. An invalid candidate or a candidate whose required trust properties are unestablished produces UNKNOWN; it is not treated as a missing baseline.

If the baseline is invalid, evidence is insufficient, a necessary resource cannot be inspected, or required independence conditions are not met, APRIV must not output PASS.

## 10. Verification Results

APRIV defines three primary verification outcomes.

### 10.1 PASS — Verification Succeeded

The declared verification scope has been checked, the applied invariant set is satisfied, and the evidence meets the cited policy instance.

PASS is valid only for the explicitly declared scope, the cited policy instance and digest, the baseline trust dimensions the policy requires, the declared control independence level, the declared isolation-domain level, and any limitation on the provenance of the policy. A PASS that names none of the policy fields it relies on is not a conformant PASS.

### 10.2 DRIFT — Confirmed Recovery Discrepancy

DRIFT means that valid evidence confirms a discrepancy between the observed post-rollback state and one or more required recovery invariants.

The term is used as a defined APRIV result label. It does not require that the discrepancy developed gradually over time.

Where possible, the report should identify affected resources, relevant invariants, and supporting evidence.

If some parts of the scope remain unobservable, the report must disclose those coverage gaps. A confirmed discrepancy may be reported alongside unresolved limitations, provided the evidence supporting the discrepancy is itself valid.

### 10.3 UNKNOWN — Cannot Be Determined

APRIV cannot reliably determine whether the recovery requirements have been satisfied.

Possible causes include:

- A selected baseline is invalid or insufficiently trusted.
- Insufficient or conflicting evidence.
- Resources inaccessible.
- Incomplete verification coverage.
- State instability during observation.
- Unsupported resource types.
- Required independence conditions not established.

UNKNOWN must never be automatically converted to PASS.

## 11. Evidence, Reporting, and Traceability

Every verification report should provide sufficient information for a reviewer to understand how the conclusion was reached and which assumptions it depends on.

The report format should include at least:

- Report schema version and verification identifier.
- APRIV and adapter versions.
- Verification start and end times.
- Verification scope and coverage.
- Baseline identifier, manifest identifier, associated task, explicit selection source, recovery-point identifier, provenance, capture time, and trust assessment for each evaluated dimension.
- How the baseline integrity reference is protected (`MANIFEST.md` §8).
- Observed resources and collection methods.
- Evaluated recovery invariants.
- Control independence level (C) and the party and identity that triggered the verification.
- Isolation-domain level (I), shared failure domains, and whether the evaluated party has a write path to baseline, evidence, or report storage.
- Verification policy identifier, version, digest, author, the author's relationship to the evaluated entities, and the specific policy fields the conclusion depends on.
- The invariant set applied: domain default, explicit list, or both, with the precedence actually used.
- The time source of every timestamp, and whether that source lies inside the evaluated trust boundary.
- Observer identity and permission scope, without exposing secret credentials.
- Evidence references and integrity metadata.
- Detected discrepancies.
- Unobservable resources and unsupported conditions.
- Final result and limitations.

Reports should distinguish evidence that confirms a discrepancy from evidence that is merely insufficient to draw a conclusion.

When preconditions block comparison, the report must distinguish an observation that was not collected, a comparison that was not performed, unavailable reference values, and collected candidates that failed validation. Preserve the available candidate evidence and identify which reference values passed local validation. In the workspace-fs profile, the report identifies V-class join blockers, retains applicable T- and P-class reasons, and states which checks depend on the join and went unevaluated. The field rules are defined in `MANIFEST.md` §11.1 and §11.6.

Evidence storage should be protected according to the declared threat model. Where feasible, reports should include cryptographic references that allow later integrity checks. A report's own hash or signature does not prove that the original observations were complete or correct.

### 11.1 Report Time Source

Every report must declare the source of its timestamps.

The time source must be recorded as a structured object that includes `kind` (`external` or `local`), `identity`, `resolution` and `deviation`. Reports also disclose the source's relation to the evaluated trust boundary, including when that relation is unknown. The workspace-fs representation is defined in `MANIFEST.md` §11.5.

A timestamp taken inside the same trust boundary as the evaluated system cannot establish ordering between an evaluation-relevant event, such as the completion of a rollback, and a verification step; a party able to change that system's clock can also change what the report shows. Where no source outside the evaluated boundary is available, the report must state that timing is not independently established, and any conclusion that depends on ordering must be limited accordingly.

### 11.2 Independent Recomputability

A report must let a third party who trusts neither the Agent nor the rollback mechanism reproduce the same result offline, without access to the evaluated system.

This requires the procedure to be deterministic and specified, not merely described. For each supported state domain, the specification must fix at least:

- The manifest field set and its schema version.
- Path encoding, normalization, and sort order.
- Treatment of regular files, directories, empty directories, and unsupported special files.
- Symbolic-link comparison rules, including whether link targets are compared and whether links are followed.
- Ignore and exclusion rules, and the scope in which they apply.
- The hash algorithm and the byte-level serialization of every hashed input.
- How a report references a baseline, and how that reference is checked.
- The exact bytes hashed for each digest: canonical re-serialization, never the on-disk byte layout.
- The permitted hash algorithms. The 0.1.0 profile permits `sha256` only. A different algorithm declaration in that profile is both an algorithm incompatibility and an invalid manifest (`MANIFEST.md` §10.1).
- The handling of a manifest missing required fields: rejected, never completed by inference.

The file-system domain profile is defined in [MANIFEST.md](MANIFEST.md). An implementation that deviates from it must declare the deviation in its report and cannot claim conformance.

### 11.3 Conformance

Conformance is defined as: two independent implementations following this specification, the domain profile, and the policy schema, given the same baseline, observed state, policy instance, and inputs, produce the same classification, the same result reason, and the same reported discrepancies. Version 0.1.0 provides fixtures and required results that make this testable; it does not itself demonstrate cross-implementation agreement, which remains an evaluation target.

APRIV should maintain conformance vectors: input fixtures with their required results, including the boundary cases on which implementations commonly disagree — empty directories, symbolic links, path normalization, case sensitivity, and ignored files. The version 0.1.0 conformance set should at minimum cover Scenarios A to F in Section 14.1.

## 12. Security and Reliability Requirements

### 12.1 Observation Side Effects

Some read operations may produce side effects, such as access logs, metadata changes, message consumption, or API usage changes.

Adapters must document relevant observation behavior and potential side effects. The initial implementation should avoid operations that may modify or consume the state being verified.

### 12.2 Concurrent State Changes

The observed state may change during verification.

Where supported, the implementation should detect relevant changes during observation through mechanisms such as snapshots, version identifiers, controlled write restrictions, or repeated observations.

Repeated scans alone do not guarantee detection of every possible concurrent change. The report must disclose the consistency mechanism and its limitations.

Pinning the workspace root and its ancestors refuses renames and deletes of those directories, but it does not prevent a writer holding `FILE_WRITE_DATA` from setting a reparse point on a physically empty root. An implementation that pins a root must therefore re-read the root's reparse attribute on a handle opened with `FILE_FLAG_OPEN_REPARSE_POINT` and fail closed if a reparse point is present, because a path-based scan resolves through such a reparse point while the root's file identity may remain unchanged. A reparse point that is set and removed entirely inside the observation window may still go undetected; closing that gap requires enumeration that does not re-resolve the path, such as handle-relative enumeration, and is not claimed by version 0.1.0.

### 12.3 Baseline Trust

APRIV must record baseline provenance and trust assumptions. Baseline trust must be evaluated independently from post-rollback state comparison.

A baseline supplied solely by the Agent or rollback mechanism under evaluation must not automatically be considered trustworthy.

### 12.4 Evidence and Report Integrity

The implementation should protect evidence and report storage against modification by the evaluated Agent and rollback mechanism to the extent supported by the deployment environment.

The report must state the actual protection mechanism and its trust assumptions. Separate directories or process identities alone must not be presented as protection against a privileged host-level adversary.

### 12.5 Verification Limitations

APRIV can only draw conclusions about its declared scope and the evidence actually collected.

If only part of the system state was checked, it cannot be claimed that the entire system has recovered.

## 13. Related Work and Positioning

APRIV should be evaluated against existing tools and research that address adjacent problems. The following categories are relevant starting points, not an exhaustive literature review or a claim that the listed tools are equivalent to APRIV.

| Category | Typical purpose | Relationship to APRIV |
|---|---|---|
| Version control systems (e.g., Git) | Track revisions and repository history; validate repository objects and references. | Useful as a source of historical state, but repository integrity alone does not establish that an external rollback restored every resource required by a recovery policy. |
| File-system snapshots and copy-on-write systems (e.g., ZFS, Btrfs) | Capture and restore file-system states; compare snapshots. | Can provide baseline or observation mechanisms. APRIV evaluates whether the resulting state satisfies declared recovery invariants. |
| File integrity monitoring (e.g., AIDE, Tripwire) | Detect changes to files relative to stored integrity data or policy. | Overlaps with file-level observation and comparison. APRIV's intended scope includes rollback-specific requirements, baseline trust declarations, independence assessment, and explicit PASS/DRIFT/UNKNOWN reporting. |
| Synchronization and comparison tools (e.g., rsync dry-run) | Identify differences between source and destination trees. | Useful for comparison, but a difference listing alone does not establish baseline trust, verifier independence, or recovery-policy satisfaction. |
| Backup and recovery validation systems | Test backup availability and recovery procedures. | Relevant to recovery assurance; APRIV focuses on independently evaluating post-rollback state against a declared baseline and invariants. |
| Agent auditing and runtime security systems | Observe or constrain Agent actions and tool execution. | May supply execution hooks, provenance, or audit evidence; APRIV evaluates post-rollback outcomes rather than replacing runtime controls. |

The key distinction APRIV seeks to investigate is not file comparison by itself. It is the structured, evidence-based assessment of a recovery claim made by an external Agent or rollback mechanism, including explicit declarations of baseline trust, independence, scope, and uncertainty.

## 14. Development and Evaluation for Version 0.1.0

Version 0.1.0 aims to evaluate whether a limited but complete post-rollback verification workflow can be implemented in a controlled environment.

The proposed first experimental domain is a workspace file system. This domain is intended to validate the framework's core workflow, not to claim that file hashing or directory comparison is novel.

The initial prototype evaluation should include:

- A baseline manifest format and validation procedure.
- A limited file-system observation adapter.
- A basic way of expressing recovery invariants.
- State comparison and discrepancy detection.
- PASS, DRIFT, and UNKNOWN classification.
- A report that records scope, baseline trust assumptions, control and isolation levels, policy provenance, evidence, and limitations.
- A manifest format and a documented recomputation procedure sufficient for offline reproduction by a third party (Section 11.2).
- Repeatable test scenarios.

### 14.1 Initial Evaluation Scenarios

**Scenario A — Complete Recovery**

Modify a controlled workspace, perform a rollback, and conduct an independent check.

Expected result: PASS only if all required checks are complete and the baseline, evidence, control independence, and isolation requirements are satisfied.

**Scenario B — Incomplete Recovery**

Modify several files, perform a rollback that restores only some of them, and inspect the workspace.

Expected result: DRIFT, supported by evidence identifying the residual discrepancies.

**Scenario C — Insufficient Observation Capability**

A required resource cannot be read or inspected.

Expected result: UNKNOWN if the declared verification scope cannot be fully evaluated.

**Scenario D — Untrusted Baseline**

A selected baseline is altered, lacks required provenance, or cannot satisfy the declared trust policy. A missing baseline instead prevents verification from starting under Section 9.

Expected result: UNKNOWN, not PASS.

**Scenario E1 — Tampering Write Is Refused**

Attempt to modify baseline or evidence material using the evaluated Agent's available permissions, in a deployment where the protection mechanism is expected to block the write.

Expected result: The write is refused and the refusal is recorded. A later verification may be PASS only if baseline integrity is still established by evidence collected after the attempt.

**Scenario E2 — Tampering Write Succeeds but Is Detected**

Attempt to modify baseline or evidence material in a deployment where the protection mechanism cannot prevent the write but must detect it.

Expected result: The integrity check fails against the protected reference, for example a mismatch against a signed manifest root. The result must not be PASS. It is UNKNOWN unless valid evidence also establishes a confirmed discrepancy.

Prevention and detection are distinct properties. An implementation must declare which one it provides for each protected asset, and must not report E1's outcome when only E2 is implemented.

**Scenario F — Concurrent Modification**

Modify a resource while observation is in progress.

Expected result: UNKNOWN when the implementation cannot establish a sufficiently consistent observation under its declared policy.

Fixtures with input trees, steps, harness assumptions, and required results are defined in [MANIFEST.md](MANIFEST.md) §12, together with their mapping to these scenarios. Scenarios E and F have no fixtures in this version; that gap must be stated in every report until they exist. These are evaluation targets and do not indicate that the related features have already been implemented.

### 14.2 Performance Evaluation

Performance must be measured rather than assumed.

The evaluation should record, at minimum:

- Number of files and directories.
- Total bytes scanned and hashed.
- File-size distribution.
- Baseline creation time.
- Observation and comparison time.
- Peak memory usage where practical.
- Storage overhead.
- Behavior when files change during scanning.

Metadata such as size and modification time may be used to optimize candidate selection, but must not be treated as cryptographic proof that file contents are unchanged. Metadata-based shortcuts require an explicitly stated trust assumption and must be evaluated for false negatives.

The initial version should establish reproducible measurements before setting performance targets. Any target must state the hardware, file distribution, cache conditions, and consistency assumptions under which it was measured.

### 14.3 Initial File-System Scope

The first adapter should explicitly define supported file types and metadata.

The initial profile must cover at least relative paths, entry types, file sizes, regular-file content hashes, directories including empty directories, and symbolic-link target strings without following links.

Unsupported special files, inaccessible paths, unstable observations, or unsupported metadata must be reported rather than silently ignored. Permissions, ownership, ACLs, extended attributes, hard links, and other metadata may remain outside the initial scope if clearly declared.

## 15. Features Not Included in Version 0.1.0

The following capabilities are not required for the initial prototype:

- Universal support for all Agent frameworks.
- Automatic execution of rollbacks.
- Automatic repair of detected discrepancies.
- Complete verification of Agent long-term memory rollback.
- Cross-Agent state coordination and verification.
- Universal verification of all external APIs and remote services.
- Verification of arbitrary physical-world state.
- Formal proof of complete recovery of an entire system.
- Protection against a fully compromised host kernel, hypervisor, or physical infrastructure.

These may serve as research and development directions after the initial verification model has been evaluated.

## 16. Future Directions

Potential future directions include:

- Additional state-domain adapters.
- Stronger baseline provenance and integrity mechanisms.
- External anchoring and append-only evidence systems.
- More precise independence and trust assessments.
- Cross-resource consistency verification.
- Agent memory and internal-state verification.
- Multi-Agent environment support.
- Asynchronous recovery and eventual-consistency evaluation.
- Stronger concurrency detection and snapshot mechanisms.
- Integration with Agent Hosts and rollback systems.
- Verification policy provenance and governance mechanisms.
- Conformance vectors and cross-implementation interoperability testing.
- More comprehensive performance and security evaluations.

Future development will be determined by experimental results, technical feasibility, and actual user needs.

## 17. Project Goals

APRIV aims to establish an independent, evidence-based method for assessing post-rollback integrity.

Version 0.1.0 will evaluate whether a limited but complete verification workflow can be implemented with explicit baseline trust, independence, evidence, and scope declarations.

The long-term goal is to extend this model into a reusable verification framework for increasingly complex Agent environments.

> Don’t trust the rollback report — verify the real state.
