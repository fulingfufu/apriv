APRIV

Agent Post-Rollback Integrity Verifier

Specification Version: 0.1.0
Status: Draft
Project Stage: Initial Prototype / MVP

«Don't trust the rollback. Verify the state.»

---

1. Project Overview

APRIV (Agent Post-Rollback Integrity Verifier) is an independent, read-only verification framework designed to evaluate whether a system's state satisfies predefined recovery requirements after a rollback operation.

APRIV does not perform rollback operations, repair damaged state, or replace existing recovery mechanisms. Instead, it independently observes the post-rollback state, compares it against a trusted recovery baseline and predefined recovery invariants, and produces an evidence-based verification result.

The primary goal of APRIV is to make rollback results independently verifiable rather than relying solely on the success reports of the rollback mechanism itself.

This specification distinguishes the long-term project vision from the concrete requirements of version 0.1.0.

2. Problem Statement

AI Agents can modify files, databases, configurations, application data, and other external resources while performing tasks.

When an Agent makes a mistake, a rollback mechanism may attempt to restore the system to an earlier state. However, a rollback operation reporting success does not necessarily mean that every relevant state has actually been restored.

Potential problems include:

- Some modifications remain after rollback.
- Only part of the affected state is restored.
- Different resources are restored inconsistently.
- The rollback mechanism reports success without sufficient evidence.
- Some resources cannot be inspected.
- The observed state changes during verification.
- The recovery baseline itself is incomplete or untrustworthy.

Existing rollback mechanisms primarily focus on performing recovery operations. APRIV focuses on independently evaluating the results of those operations.

3. Project Vision and Scope

3.1 Long-Term Vision

The long-term vision of APRIV is to provide a general verification framework for post-rollback integrity across different state domains.

Potential state domains include:

- File systems
- Databases
- Application and service configurations
- Agent memory and internal state
- External APIs and remote services
- Multi-Agent environments
- Other observable external resources

The long-term objective is to make recovery verification extensible across heterogeneous systems while maintaining explicit verification boundaries and traceable evidence.

These capabilities represent the project vision. They are not commitments for version 0.1.0.

3.2 Version 0.1.0 Scope

Version 0.1.0 focuses on establishing a minimal, reproducible end-to-end verification workflow.

The initial prototype aims to:

1. Obtain or establish a trusted recovery baseline.
2. Define a limited set of recovery invariants.
3. Independently observe the post-rollback state.
4. Compare observed state against the baseline and invariants.
5. Identify confirmed state differences.
6. Distinguish confirmed differences from situations where verification is inconclusive.
7. Produce a structured verification report containing supporting evidence.

The initial implementation will use a limited and controlled set of state domains.

Candidate implementation domains may include file systems and SQLite databases. Their final selection will be determined during technical investigation and prototype design.

Version 0.1.0 does not aim to support every Agent, rollback mechanism, database, or external service.

4. Design Principles

4.1 Independence

APRIV should not rely exclusively on the Agent or rollback mechanism being evaluated.

4.2 Read-Only Verification

APRIV should not intentionally modify the business state being verified.

Any unavoidable side effects associated with observation must be documented and controlled.

4.3 Evidence-Based Results

Every verification conclusion must be supported by identifiable evidence.

4.4 Fail-Closed

Insufficient, incomplete, conflicting, or unreliable evidence must never be interpreted as a successful verification.

4.5 Explicit Verification Scope

Every verification operation must declare what it checks and what it does not check.

A successful result must not imply that unobserved resources have also been restored.

4.6 Extensibility

The verification model should allow additional state domains and verification methods to be introduced without redesigning the entire framework.

5. Core Concepts

5.1 Recovery Baseline

A Recovery Baseline is a trusted reference representing the expected state against which post-rollback observations are evaluated.

Possible sources include independently captured snapshots, trusted version history, or other verifiable records.

A rollback mechanism's own success report must not be treated as sufficient proof of the baseline or of successful recovery.

The trustworthiness, completeness, and integrity of the baseline are fundamental concerns.

5.2 Recovery Invariants

Recovery Invariants are conditions that must hold after rollback.

They may include:

- Exact equality with a previous value.
- The absence of unauthorized modifications.
- Consistency between related resources.
- Compliance with predefined state constraints.

Not every invariant necessarily requires byte-for-byte equality.

5.3 Observed State

Observed State is the state independently collected by APRIV after the rollback operation.

5.4 Evidence

Evidence is the information used to support a verification conclusion.

Examples include:

- File contents and hashes.
- Database records.
- Version identifiers.
- Timestamps.
- Snapshot references.
- Structured observation results.

Evidence should be traceable to its source and associated with the verification operation that collected it.

5.5 Verification Scope

Verification Scope defines the resources, conditions, and boundaries covered by a verification operation.

It should identify relevant resources and explicitly disclose any exclusions or inaccessible areas.

6. Verification Model

The initial verification workflow consists of the following stages:

1. Baseline Acquisition: Obtain and validate the recovery baseline.
2. Scope Definition: Identify the resources and invariants to be checked.
3. State Observation: Independently collect the post-rollback state.
4. Evidence Validation: Evaluate evidence availability, integrity, and relevance.
5. Invariant Evaluation: Compare observed state against the baseline and recovery invariants.
6. Result Classification: Determine whether the result is PASS, DRIFT, or UNKNOWN.
7. Report Generation: Produce a structured report with evidence and limitations.

If the baseline is invalid, evidence is insufficient, or required resources cannot be inspected, APRIV must not produce PASS.

7. Verification Results

APRIV defines three primary verification outcomes.

7.1 PASS

The declared verification scope has been checked, all required invariants have been satisfied, and the available evidence meets the verification requirements.

PASS only applies to the explicitly declared scope.

7.2 DRIFT

A confirmed difference exists between the observed state and the expected recovery requirements.

The report should identify the affected resource, the relevant invariant, and the supporting evidence whenever possible.

7.3 UNKNOWN

APRIV cannot reliably determine whether the recovery requirements have been satisfied.

Possible reasons include:

- Missing or invalid baseline.
- Insufficient evidence.
- Inaccessible resources.
- Conflicting observations.
- Incomplete verification coverage.
- Unstable state during observation.

UNKNOWN must never be automatically converted into PASS.

8. Evidence and Traceability

Every verification report should provide enough information to understand how its conclusion was reached.

The initial report format should include:

- Verification identifier.
- Verification timestamp.
- Verification scope.
- Baseline reference.
- Observed resources.
- Evaluated invariants.
- Evidence references.
- Detected differences.
- Final verification result.
- Limitations and unresolved conditions.

Evidence collection should preserve source information and relevant timestamps.

APRIV should distinguish between evidence that proves a difference and evidence that is merely insufficient to establish a conclusion.

9. Safety and Reliability Requirements

9.1 Observation Side Effects

Some read operations may still produce side effects, such as access logs, metadata changes, message consumption, or API usage.

Adapters must document relevant observation behavior and potential side effects.

The initial implementation should avoid operations that may modify or consume the state being verified.

9.2 Concurrent State Changes

The observed state may change while verification is in progress.

The initial implementation should include a basic mechanism to detect relevant state changes during observation, where supported by the selected state domain.

9.3 Baseline Trust

APRIV must document the origin and trust assumptions of each baseline.

A baseline supplied solely by the Agent or rollback mechanism under evaluation must not automatically be considered trustworthy.

9.4 Verification Limitations

APRIV can only make claims supported by its declared scope and collected evidence.

It must not claim that an entire system has been restored when only a subset of its state has been inspected.

10. Version 0.1.0 Development and Evaluation

Version 0.1.0 aims to demonstrate that independent post-rollback verification is technically feasible in a controlled environment.

The initial prototype should include:

- A baseline acquisition or validation mechanism.
- A limited state observation implementation.
- A basic representation of recovery invariants.
- State comparison and difference detection.
- PASS, DRIFT, and UNKNOWN classification.
- Evidence-backed verification reports.
- Reproducible test scenarios.

10.1 Initial Evaluation Scenarios

Scenario A: Complete Recovery

A controlled environment is modified, rolled back, and independently inspected.

Expected result: PASS, provided all required checks and evidence are valid.

Scenario B: Incomplete Recovery

An Agent modifies three files and a database record. The rollback mechanism restores only two files, leaving the remaining changes in place.

Expected result: DRIFT, with evidence identifying the remaining differences.

Scenario C: Insufficient Observability

The observed files appear restored, but a required database resource cannot be accessed.

Expected result: UNKNOWN, because the declared verification scope cannot be fully checked.

Scenario D: Unreliable Baseline

The baseline cannot be validated or its origin is insufficiently trustworthy.

Expected result: UNKNOWN, not PASS.

These scenarios are initial evaluation targets, not claims of existing implementation.

11. Out of Scope for Version 0.1.0

The following capabilities are not required for the initial prototype:

- Universal support for all Agent frameworks.
- Automatic rollback execution.
- Automatic repair of detected differences.
- Full Agent memory rollback verification.
- Cross-Agent state coordination and verification.
- Universal verification of external APIs and remote services.
- Verification of arbitrary physical-world state.
- Formal proof of complete system restoration.

These may be considered in later versions after the initial verification model has been evaluated.

12. Future Development

Potential future directions include:

- Additional state-domain adapters.
- More advanced baseline integrity mechanisms.
- Cross-resource consistency verification.
- Agent memory and internal state verification.
- Multi-Agent environment support.
- Asynchronous recovery and eventual-consistency evaluation.
- More advanced concurrency and snapshot mechanisms.
- Integration with Agent frameworks and rollback systems.
- Stronger evidence integrity and audit capabilities.

Future development will depend on experimental results, technical feasibility, and actual user requirements.

13. Project Objective

APRIV aims to establish an independent and evidence-based approach to evaluating post-rollback integrity.

Version 0.1.0 will focus on proving the feasibility of a limited but complete verification workflow.

The long-term objective is to extend this model into a reusable verification framework for increasingly complex Agent environments.

Don't trust the rollback. Verify the state.
