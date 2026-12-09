APRIV: Agent Post-Rollback Integrity Verifier
Specification Version: 0.1.0
Document Status: Draft
Project Stage: Initial Prototype / MVP

“Don’t trust the rollback report — verify the real state.”

1. Project Overview
APRIV (Agent Post-Rollback Integrity Verifier) is an independent, read-only verification framework used to assess whether a system, after a rollback operation has been performed, satisfies predefined recovery requirements.

APRIV does not perform rollback operations, does not repair damaged state, and does not replace existing recovery mechanisms. Instead, it independently observes the post-rollback state, compares it against a trusted recovery baseline and predefined recovery invariants, and generates evidence-based verification results.

The core goal of APRIV is: to make rollback outcomes independently verifiable, rather than relying solely on the success report issued by the rollback mechanism itself.

This document explicitly distinguishes between the project’s long-term vision and the specific requirements of version 0.1.0.

2. Problem Statement
When executing tasks, an AI Agent may modify files, databases, configurations, application data, and other external resources.

When an Agent makes a mistake, a rollback mechanism may attempt to restore the system to an earlier state. However, a rollback operation reporting success does not mean that all relevant state has actually been restored.

Potential problems include:

Partial modifications still remain after rollback.
Only some of the affected state is recovered.
Recovery outcomes are inconsistent across different resources.
The rollback mechanism reports success without sufficient evidence.
Some resources cannot be inspected.
The state being inspected changes again during the verification process.
The recovery baseline itself is incomplete or untrustworthy.
Existing rollback mechanisms focus primarily on performing the recovery operation, whereas APRIV focuses on independently assessing the actual outcome of those operations.

3. Project Vision and Scope
3.1 Long-Term Vision
The long-term vision of APRIV is to establish a general-purpose post-rollback integrity verification framework capable of covering different types of state domains.

Potential state domains include:

File systems
Databases
Application and service configurations
Agent memory and internal state
External APIs and remote services
Multi-agent environments
Other observable external resources
The long-term goal is to enable the verification framework to scale to heterogeneous systems, with clearly defined verification boundaries and traceable evidence preserved.

These items belong to the project vision and do not represent features that must be implemented in version 0.1.0.

3.2 Scope of Version 0.1.0
The focus of version 0.1.0 is to establish a minimal, repeatable end-to-end verification process.

The goals of the initial prototype include:

Obtaining or establishing a trusted recovery baseline.
Defining a limited set of recovery invariants.
Independently observing the post-rollback state.
Comparing the actually observed state against the baseline and recovery invariants.
Identifying confirmed state discrepancies.
Distinguishing between confirmed discrepancies and cases where no reliable conclusion can be drawn.
Generating a structured verification report with supporting evidence.
The initial implementation will select only a limited and controllable set of state domains.

File systems and SQLite databases can serve as candidate implementation domains. The final choice will be determined during the technical research and prototype design phase.

Version 0.1.0 does not aim to support all Agents, all rollback mechanisms, all databases, or all external services.

4. Design Principles
4.1 Independence
Credential separation (require): APRIV must operate as an entity independent of the system under evaluation; its evidence storage and report output locations must not be writable by that entity.
Permission superset declaration (require): Every verification report must list the read credentials actually used by APRIV and explicitly declare which write scopes of the evaluated system they do and do not cover.
Temporal constraints (require): The report must declare the start and end times of the verification window, and whether the evaluated system was in an isolated state during that window; if it was not isolated, this must be disclosed as a limitation under limitations.
Baseline chain of trust (require): The baseline must be traceable to its generating entity and generation time; when it cannot be traced, the conclusion can only be UNKNOWN (which is exactly implemented as a hard rule by §9.3, rather than being merely a reminder).
4.2 Read-Only Verification
APRIV should not actively modify the business state being verified.

If observation operations inevitably produce side effects, those side effects must be recorded and controlled.

4.3 Evidence-Based
Every verification conclusion must be supported by identifiable evidence.

4.4 Fail-Closed
When evidence is insufficient, incomplete, conflicting, or unreliable, it must never be interpreted as a successful verification.

4.5 Explicit Verification Scope
Every verification must explicitly state what was checked and what was not checked.

A successful verification does not mean that unobserved resources have also been recovered.

4.6 Extensibility
The verification model should allow new state domains and verification methods to be added later without redesigning the entire framework.

5. Core Concepts
5.1 Recovery Baseline
A recovery baseline is a trusted reference state used to evaluate the state actually observed after rollback.

Possible sources include independently captured snapshots, trusted version histories, or other verifiable records.

The success report issued by the rollback mechanism under evaluation must not, on its own, be taken as proof that the recovery baseline is trustworthy or that recovery has succeeded.

The trustworthiness, completeness, and provenance of the baseline are core concerns for APRIV.

5.2 Recovery Invariants
Recovery invariants are conditions that must be satisfied after rollback.

For example:

Exactly identical to a previous value.
No unauthorized modifications exist.
Consistency is maintained across related resources.
Predefined state constraints are satisfied.
Not all recovery invariants require exact byte-for-byte equality.

5.3 Observed State
The observed state is the system state independently collected by APRIV after the rollback operation has completed.

5.4 Evidence
Evidence is the information used to support a verification conclusion.

For example:

File contents and their hash values.
Database records.
Version identifiers.
Timestamps.
Snapshot references.
Structured observation results.
Evidence should be traceable to its source and associated with the verification operation that collected it.

5.5 Verification Scope
The verification scope defines the resources, conditions, and boundaries covered by a verification.

It should explicitly list the relevant resources and disclose all excluded or inaccessible parts.

6. Verification Model
The initial verification process includes the following stages:

Baseline Acquisition: Obtain and validate the recovery baseline.
Scope Definition: Determine the resources and recovery invariants to be checked.
State Observation: Independently collect the post-rollback state.
Evidence Validation: Check the availability, completeness, and relevance of the evidence.
Invariant Evaluation: Compare the actually observed state against the baseline and recovery invariants.
Result Classification: Determine whether the result is PASS, DRIFT, or UNKNOWN.
Report Generation: Generate a structured report containing evidence and limitation statements.
If the baseline is invalid, the evidence is insufficient, or a necessary resource cannot be inspected, APRIV must not output PASS.

7. Verification Results
APRIV defines three primary verification outcomes.

7.1 PASS: Verification Succeeded
The declared verification scope has been fully checked, all necessary invariants are satisfied, and the available evidence meets the verification requirements.

PASS is valid only for the explicitly declared verification scope.

7.2 DRIFT: State Deviation
A confirmed discrepancy exists between the actually observed state and the expected recovery requirements.

Where possible, the report should identify the affected resources, the relevant invariants, and the evidence supporting the conclusion.

7.3 UNKNOWN: Cannot Be Determined
APRIV cannot reliably determine whether the recovery requirements have been satisfied.

Possible causes include:

Baseline missing or invalid.
Insufficient evidence.
Resources inaccessible.
Conflicting observation results.
Incomplete verification coverage.
State instability during observation.
UNKNOWN must never be automatically converted to PASS.

8. Evidence and Traceability
Every verification report should provide sufficient information for the user to understand how the verification conclusion was reached.

The initial report format should include:

Verification identifier.
Verification time.
Verification scope.
Baseline reference.
Observed resources.
Evaluated recovery invariants.
Evidence references.
Detected discrepancies.
Final verification result.
Limitations and unresolved issues.
Evidence collection should preserve source information and relevant timestamps.

APRIV should distinguish between two situations: evidence that can prove a discrepancy exists, and evidence that is merely insufficient to draw a conclusion.

9. Security and Reliability Requirements
9.1 Observation Side Effects
Some read operations may still produce side effects, such as access logs, metadata changes, message consumption, or API usage changes.

Adapters must record relevant observation behaviors and their potential side effects.

The initial implementation should avoid operations that may modify or consume the state being verified.

9.2 Concurrent State Changes
During the verification process, the actually observed state may change.

Where supported by the chosen state domain, the initial implementation should include a basic mechanism for detecting relevant state changes that occur during observation.

9.3 Baseline Trust
APRIV must record the provenance and trust assumptions of every recovery baseline.

A baseline provided solely by the Agent or rollback mechanism under evaluation must not automatically be regarded as trustworthy.

9.4 Verification Limitations
APRIV can only draw conclusions about its declared verification scope and the evidence actually collected.

If only part of the system state was checked, it cannot be claimed that the entire system has recovered.

10. Development and Evaluation for Version 0.1.0
Version 0.1.0 aims to demonstrate that, in a controlled environment, independent verification of rollback outcomes is technically feasible.

The initial prototype should include:

A baseline acquisition or validation mechanism.
A limited state observation implementation.
A basic way of expressing recovery invariants.
State comparison and discrepancy detection.
PASS, DRIFT, and UNKNOWN result classification.
Evidence-based verification reports.
Repeatable test scenarios.
10.1 Initial Evaluation Scenarios
Scenario A: Complete Recovery
Modify a controlled environment, perform a rollback, and then conduct an independent check.
Expected result: PASS, provided that all necessary checks have been completed and the evidence is valid.

Scenario B: Incomplete Recovery
An Agent modifies three files and one database record. The rollback mechanism restores only two of the files, and the remaining modifications persist.
Expected result: DRIFT, with evidence that locates the residual discrepancies.

Scenario C: Insufficient Observation Capability
The actually observed files appear to have been recovered, but a necessary database resource is inaccessible.
Expected result: UNKNOWN, because the declared verification scope was not fully checked.

Scenario D: Untrusted Baseline
The recovery baseline cannot be validated, or its provenance lacks sufficient trustworthiness.
Expected result: UNKNOWN, not PASS.

These scenarios are initial evaluation targets and do not indicate that the related features have already been implemented.

11. Features Not Included in Version 0.1.0
The following capabilities are not within the required implementation scope of the initial prototype:

Universal support for all Agent frameworks.
Automatic execution of rollbacks.
Automatic repair of detected discrepancies.
Complete verification of Agent long-term memory rollback.
Cross-Agent state coordination and verification.
Universal verification of all external APIs and remote services.
Verification of arbitrary physical-world state.
Formal proof of complete recovery of an entire system.
These capabilities may serve as research and development directions for subsequent versions after the initial verification model has been evaluated.

12. Future Directions
Potential future directions include:

Adding more state-domain adapters.
More robust baseline integrity verification mechanisms.
Cross-resource consistency verification.
Agent memory and internal state verification.
Multi-agent environment support.
Asynchronous recovery and eventual consistency evaluation.
More sophisticated concurrency detection and snapshot mechanisms.
Integration with Agent frameworks and rollback systems.
Stronger evidence integrity and audit capabilities.
Future development directions will be determined based on experimental results, technical feasibility, and actual user needs.

13. Project Goals
APRIV aims to establish an independent, evidence-based method for post-rollback integrity assessment.

Version 0.1.0 will focus on validating whether a limited yet complete verification process is feasible.

The long-term goal is to extend this verification model into a reusable verification framework suited to increasingly complex Agent environments.

Don’t trust the rollback report — verify the real state.
