# APRIV: Agent Post-Rollback Integrity Verifier

**Specification Version:** 0.1.0  
**Document Status:** Draft  
**Project Stage:** Specification and Research  
**Implementation Status:** Not yet implemented

> “Don’t trust the rollback report — verify the real state.”

## 1. Project Overview

APRIV (Agent Post-Rollback Integrity Verifier) is an independent, read-only verification framework used to assess whether a system, after a rollback operation has been performed, satisfies predefined recovery requirements.

APRIV does not perform rollback operations, repair damaged state, or replace existing recovery mechanisms. Instead, it independently observes the post-rollback state, evaluates it against a validated recovery baseline and predefined recovery invariants, and generates evidence-based verification results.

The core goal of APRIV is to make rollback outcomes independently verifiable rather than relying solely on the success report issued by the rollback mechanism itself.

This document distinguishes the long-term project vision from the specific requirements and evaluation targets of version 0.1.0. Features and scenarios described as targets are not claims of existing implementation.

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
- Declaring the verification scope and independence level.
- Generating a structured verification report with supporting evidence and limitations.

A workspace file-system adapter is a proposed first experimental domain. Its purpose is to exercise the verification model, evidence format, and result classification in a controlled environment. A basic file comparison implementation alone is not considered the project's long-term technical contribution.

SQLite or other state domains may be considered in later experiments. The final implementation scope will be determined through technical research and prototype evaluation.

Version 0.1.0 does not aim to support all Agents, rollback mechanisms, databases, or external services.

## 4. Design Principles

### 4.1 Independence

APRIV should not rely exclusively on the Agent or rollback mechanism being evaluated to control verification, supply evidence, or determine the result.

Independence is not a binary property. Each verification must declare its actual independence level and relevant trust boundaries. See Section 6.

### 4.2 Read-Only Verification

APRIV should not actively modify the business state being verified.

If observation operations inevitably produce side effects, adapters must describe and record relevant behavior and potential side effects. The initial implementation should avoid operations that may modify or consume the state being verified.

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

A baseline is not automatically trustworthy merely because it exists or can be read. Its provenance, capture conditions, integrity protection, completeness, and relevance to the intended recovery point must be evaluated.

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

It must identify relevant resources and disclose excluded, unsupported, or inaccessible parts.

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

### 6.5 Out-of-Scope Adversaries and Limitations

Version 0.1.0 does not claim protection against a fully compromised operating system kernel, hypervisor, firmware, or physical host.

A verifier running on the same compromised host may be deceived even if it uses a separate process or account. Stronger isolation may require a separate security domain, host, or externally anchored trust service.

APRIV must disclose when its assumptions do not cover these threats. It must not describe process separation or a separate user account as proof of complete independence.

### 6.6 Independence Levels

APRIV defines the following preliminary independence levels as a descriptive capability model. They are not security certifications, and a higher level does not automatically guarantee trustworthy results.

| Level | Description | Typical limitation |
|---|---|---|
| **L0 — Self-Reported** | The evaluated Agent or rollback component supplies its own status or evidence. | No independent observation is established. |
| **L1 — Agent-Invoked** | The Agent explicitly invokes APRIV, but the Agent or its runtime may control invocation timing and continuation. | Invocation does not establish a mandatory execution gate or prevent interference. |
| **L2 — Host-Integrated** | The Agent Host or runtime invokes or coordinates APRIV through lifecycle hooks or controlled execution interfaces. | The Host may still share privileges, storage, or failure domains with the evaluated system. |
| **L3 — Out-of-Band Verifier** | APRIV operates as a separately controlled process or service with separately managed identity and protected evidence storage. | Shared kernel, hypervisor, infrastructure, or baseline-provider compromise may remain possible. |

The level describes the integration and control arrangement for a specific verification. It does not measure every aspect of baseline trust, evidence quality, or coverage.

Every verification report must declare:

- The claimed independence level.
- The components and identities controlling invocation and execution.
- Whether the verifier has a separate process, account, host, or security domain.
- Whether the Agent or rollback mechanism can write to baseline, evidence, or report storage.
- Relevant shared failure domains.
- Known limitations and unverified assumptions.

If the actual arrangement does not satisfy the description of a level, the report must declare a lower applicable level or UNKNOWN where the level cannot be established.

### 6.7 Execution Gating

An instruction in a system prompt asking an Agent to invoke APRIV does not constitute an enforceable execution gate.

A mandatory gate requires control by a component that can actually prevent or delay task execution, such as an Agent Host, scheduler, or runtime with appropriate authority.

APRIV may expose integration interfaces for such controls, but the existence of an interface does not prove that a host has enforced it. Reports and documentation must distinguish voluntary invocation from host-enforced execution control.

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

The result should be UNKNOWN unless independent, valid evidence is sufficient to establish a confirmed discrepancy under the declared policy.

A baseline supplied solely by the Agent or rollback mechanism under evaluation must not automatically be considered trustworthy.

### 7.5 Baseline Capture and Execution Quiescence

A baseline may be invalid for its intended purpose if it is captured while relevant state is changing.

Where required and supported, baseline acquisition should use a controlled quiescence or snapshot mechanism. This may include pausing task scheduling, waiting for managed operations to finish, restricting writes, or using a state-domain snapshot facility.

A simple idle-status response or process check is not proof that no relevant activity can occur. A quiescence claim must identify the controlled execution domain, the mechanism used, and the limitations.

APRIV must distinguish:

- **QUIESCENT:** The required controlled domain is confirmed stable under the declared mechanism.
- **BUSY:** Relevant activity is known to be ongoing.
- **UNKNOWN:** The system cannot establish whether relevant activity is ongoing or prevent new activity.

Only a quiescence state that satisfies the baseline policy may permit baseline capture. This does not prove that unrelated external resources are idle.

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

1. **Baseline Acquisition:** Obtain a baseline and evaluate its required trust properties.
2. **Scope Definition:** Determine the resources and recovery invariants to be checked.
3. **Independence Assessment:** Determine and record the applicable independence level and trust boundaries.
4. **State Observation:** Independently collect the post-rollback state.
5. **Evidence Validation:** Check evidence availability, integrity, completeness, freshness, and relevance.
6. **Invariant Evaluation:** Evaluate the observed state against the baseline and recovery invariants.
7. **Result Classification:** Determine whether the result is PASS, DRIFT, or UNKNOWN.
8. **Report Generation:** Generate a structured report containing evidence, trust assumptions, independence declarations, and limitations.

If the baseline is invalid, evidence is insufficient, a necessary resource cannot be inspected, or required independence conditions are not met, APRIV must not output PASS.

## 10. Verification Results

APRIV defines three primary verification outcomes.

### 10.1 PASS — Verification Succeeded

The declared verification scope has been checked, all required invariants are satisfied, and the evidence meets the declared verification policy.

PASS is valid only for the explicitly declared scope, baseline trust policy, and independence assumptions.

### 10.2 DRIFT — Confirmed Recovery Discrepancy

DRIFT means that valid evidence confirms a discrepancy between the observed post-rollback state and one or more required recovery invariants.

The term is used as a defined APRIV result label. It does not require that the discrepancy developed gradually over time.

Where possible, the report should identify affected resources, relevant invariants, and supporting evidence.

If some parts of the scope remain unobservable, the report must disclose those coverage gaps. A confirmed discrepancy may be reported alongside unresolved limitations, provided the evidence supporting the discrepancy is itself valid.

### 10.3 UNKNOWN — Cannot Be Determined

APRIV cannot reliably determine whether the recovery requirements have been satisfied.

Possible causes include:

- Baseline missing, invalid, or insufficiently trusted.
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
- Baseline identifier, provenance, capture time, and trust assessment.
- Observed resources and collection methods.
- Evaluated recovery invariants.
- Independence level and relevant trust boundaries.
- Observer identity and permission scope, without exposing secret credentials.
- Evidence references and integrity metadata.
- Detected discrepancies.
- Unobservable resources and unsupported conditions.
- Final result and limitations.

Reports should distinguish evidence that confirms a discrepancy from evidence that is merely insufficient to draw a conclusion.

Evidence storage should be protected according to the declared threat model. Where feasible, reports should include cryptographic references that allow later integrity checks. A report's own hash or signature does not prove that the original observations were complete or correct.

## 12. Security and Reliability Requirements

### 12.1 Observation Side Effects

Some read operations may produce side effects, such as access logs, metadata changes, message consumption, or API usage changes.

Adapters must document relevant observation behavior and potential side effects. The initial implementation should avoid operations that may modify or consume the state being verified.

### 12.2 Concurrent State Changes

The observed state may change during verification.

Where supported, the implementation should detect relevant changes during observation through mechanisms such as snapshots, version identifiers, controlled write restrictions, or repeated observations.

Repeated scans alone do not guarantee detection of every possible concurrent change. The report must disclose the consistency mechanism and its limitations.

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

The novelty and practical value of this positioning remain research questions and must be tested through a documented review of related tools and academic work.

## 14. Development and Evaluation for Version 0.1.0

Version 0.1.0 aims to evaluate whether a limited but complete post-rollback verification workflow can be implemented in a controlled environment.

The proposed first experimental domain is a workspace file system. This domain is intended to validate the framework's core workflow, not to claim that file hashing or directory comparison is novel.

The initial prototype evaluation should include:

- A baseline manifest format and validation procedure.
- A limited file-system observation adapter.
- A basic way of expressing recovery invariants.
- State comparison and discrepancy detection.
- PASS, DRIFT, and UNKNOWN classification.
- A report that records scope, baseline trust assumptions, independence level, evidence, and limitations.
- Repeatable test scenarios.

### 14.1 Initial Evaluation Scenarios

**Scenario A — Complete Recovery**

Modify a controlled workspace, perform a rollback, and conduct an independent check.

Expected result: PASS only if all required checks are complete and the baseline, evidence, and independence requirements are satisfied.

**Scenario B — Incomplete Recovery**

Modify several files, perform a rollback that restores only some of them, and inspect the workspace.

Expected result: DRIFT, supported by evidence identifying the residual discrepancies.

**Scenario C — Insufficient Observation Capability**

A required resource cannot be read or inspected.

Expected result: UNKNOWN if the declared verification scope cannot be fully evaluated.

**Scenario D — Untrusted Baseline**

The baseline is missing, altered, lacks required provenance, or cannot satisfy the declared trust policy.

Expected result: UNKNOWN, not PASS.

**Scenario E — Baseline Tampering Attempt**

Attempt to modify baseline or evidence material using the evaluated Agent's available permissions.

Expected result: The protection mechanism should prevent or detect the modification within its declared threat model. If integrity cannot be established, the result must not be PASS.

**Scenario F — Concurrent Modification**

Modify a resource while observation is in progress.

Expected result: UNKNOWN when the implementation cannot establish a sufficiently consistent observation under its declared policy.

These are evaluation targets and do not indicate that the related features have already been implemented.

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

A possible initial scope includes relative paths, entry types, file sizes, regular-file content hashes, directories including empty directories, and symbolic-link target strings without following links.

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
- More comprehensive performance and security evaluations.

Future development will be determined by experimental results, technical feasibility, and actual user needs.

## 17. Project Goals

APRIV aims to establish an independent, evidence-based method for assessing post-rollback integrity.

Version 0.1.0 will evaluate whether a limited but complete verification workflow can be implemented with explicit baseline trust, independence, evidence, and scope declarations.

The long-term goal is to extend this model into a reusable verification framework for increasingly complex Agent environments.

> Don’t trust the rollback report — verify the real state.
