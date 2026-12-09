# APRIV

**Agent Post-Rollback Integrity Verifier**

Specification Version: 0.1.0  
Status: Draft  
Project Stage: Initial Prototype / MVP

> Don't trust the rollback. Verify the state.

---

## 1. Project Overview

APRIV (Agent Post-Rollback Integrity Verifier) is an independent, read-only verification framework designed to evaluate whether a system's state satisfies predefined recovery requirements after a rollback operation.

APRIV does not perform rollback operations, repair damaged state, or replace existing recovery mechanisms. Instead, it independently obtains or references recovery baselines, observes post-rollback state, evaluates recovery invariants, and produces evidence-based verification results.

APRIV is designed to support heterogeneous AI Agent environments through a standardized core, defined invocation interfaces, and an extensible adapter system.

The framework separates the responsibilities of baseline acquisition, state observation, verification, and recovery execution. Recovery operations remain the responsibility of external recovery mechanisms.

The primary goal of APRIV is to make rollback results independently verifiable rather than relying solely on the success reports of the rollback mechanism itself.

This specification distinguishes the long-term project vision from the concrete requirements of version 0.1.0.

## 2. Problem Statement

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
- The baseline acquisition process captures an inconsistent state.
- Different Agent environments expose different capabilities and interfaces.

Existing rollback mechanisms primarily focus on performing recovery operations. APRIV focuses on independently evaluating the results of those operations.

A general verification framework must also address how trustworthy baselines are obtained, how different Agent environments are integrated, and how the limitations of each observation method are represented.

## 3. Project Vision and Scope

### 3.1 Long-Term Vision

The long-term vision of APRIV is to provide a general, extensible framework for post-rollback integrity verification across heterogeneous Agent environments and different state domains.

Potential state domains include:

- File systems.
- Databases.
- Application and service configurations.
- Agent memory and internal state.
- External APIs and remote services.
- Multi-Agent environments.
- Other observable external resources.

APRIV aims to provide a common verification model without requiring every Agent or state domain to use the same internal implementation.

The long-term framework is expected to provide:

- A standardized core for baseline management, evidence management, and verification.
- Standardized invocation interfaces for Agent environments and external tools.
- An adapter system for domain-specific baseline acquisition and state observation.
- An independently managed runtime for acquisition and verification tasks.
- Optional integration mechanisms for enforcing baseline acquisition before Agent task execution.
- A user interface for configuring integrations, managing baselines, and reviewing reports.
- Extensible protocols and development tools for third-party adapters.

These capabilities represent the project vision. They are not commitments for version 0.1.0.

### 3.2 Version 0.1.0 Scope

Version 0.1.0 focuses on establishing a minimal, reproducible end-to-end verification workflow.

The initial prototype aims to:

1. Obtain or establish a trusted recovery baseline for a limited state domain.
2. Define a limited set of recovery invariants.
3. Independently observe the post-rollback state.
4. Compare observed state against the baseline and invariants.
5. Identify confirmed state differences.
6. Distinguish confirmed differences from situations where verification is inconclusive.
7. Produce a structured verification report containing supporting evidence.

The initial implementation will use a limited and controlled set of state domains. A workspace file system is a candidate for the first implementation.

The initial prototype may use a built-in acquisition mechanism rather than implementing the complete third-party adapter ecosystem.

Version 0.1.0 does not aim to support every Agent, rollback mechanism, database, state domain, or external service.

### 3.3 Responsibility Boundaries

APRIV is responsible for:

- Managing and validating recovery baselines.
- Coordinating supported baseline acquisition and observation mechanisms.
- Evaluating recovery invariants.
- Managing verification evidence.
- Producing verification results and reports.
- Exposing defined interfaces for external integrations.

APRIV is not responsible for:

- Executing rollback operations.
- Repairing or restoring damaged business state.
- Replacing Agent task schedulers or rollback systems.
- Guaranteeing that every external state can be observed or captured.
- Guaranteeing that every Agent environment supports enforceable task interception.

External recovery mechanisms remain responsible for performing recovery operations. APRIV independently evaluates their results.

## 4. Design Principles

### 4.1 Independence

APRIV should not rely exclusively on the Agent or rollback mechanism being evaluated.

Where practical, baseline acquisition, evidence storage, and verification should be separated from the Agent's execution authority.

Adapters and external integrations must declare their trust assumptions and dependencies.

An adapter's successful response must not, by itself, be treated as proof that the acquired baseline is trustworthy.

### 4.2 Read-Only Verification

APRIV should not intentionally modify the business state being verified.

Baseline acquisition may create independent copies, snapshots, or evidence records in APRIV-managed storage. These operations must not be confused with modifying the state being evaluated.

Any unavoidable side effects associated with observation or acquisition must be documented and controlled.

### 4.3 Evidence-Based Results

Every verification conclusion must be supported by identifiable evidence.

Evidence should be traceable to its source, acquisition method, relevant time, and associated verification operation.

### 4.4 Fail-Closed

Insufficient, incomplete, conflicting, or unreliable evidence must never be interpreted as a successful verification.

If required baseline or observation conditions cannot be satisfied, APRIV must report an inconclusive result rather than assume success.

### 4.5 Explicit Verification Scope

Every baseline and verification operation must declare what it covers and what it does not cover.

A successful result must not imply that unobserved resources have also been restored.

### 4.6 Extensibility

The verification model should allow additional state domains, Agent integrations, adapters, and verification methods to be introduced without redesigning the entire framework.

Extensions must follow defined interfaces and explicitly declare their capabilities and limitations.

### 4.7 Separation of Responsibilities

Baseline acquisition, Agent integration, verification, and rollback execution should remain distinct responsibilities.

APRIV may coordinate these operations, but it must not treat the ability to request a rollback as part of its verification responsibility.

## 5. Core Concepts

### 5.1 Recovery Baseline

A Recovery Baseline is a trusted reference representing the expected state against which post-rollback observations are evaluated.

A baseline may contain actual captured state data, structured state descriptions, evidence records, or references to independently maintained snapshots.

Possible acquisition methods include:

- File or volume snapshots.
- Domain-specific backup or export mechanisms.
- Database-native backup mechanisms.
- Trusted version history.
- Structured state observations.
- Other verifiable records.

APRIV must not assume that every state domain can be represented by a direct copy.

Each baseline must identify its source, acquisition method, time, covered state domains, consistency properties, and trust assumptions.

A rollback mechanism's own success report must not be treated as sufficient proof of the baseline or of successful recovery.

### 5.2 Recovery Invariants

Recovery Invariants are conditions that must hold after rollback.

They may include:

- Exact equality with a previous value.
- The absence of unauthorized modifications.
- Consistency between related resources.
- Compliance with predefined state constraints.

Not every invariant necessarily requires byte-for-byte equality.

### 5.3 Observed State

Observed State is the state independently collected by APRIV or its authorized observation adapters after the rollback operation.

The observation method and its limitations must be recorded.

### 5.4 Evidence

Evidence is the information used to support a verification conclusion.

Examples include:

- File contents and hashes.
- Database records.
- Version identifiers.
- Timestamps.
- Snapshot references.
- Structured observation results.
- Adapter acquisition records.
- Integrity verification results.

Evidence should be traceable to its source and associated with the operation that collected it.

### 5.5 Verification Scope

Verification Scope defines the resources, conditions, and boundaries covered by a verification operation.

It should identify relevant resources and explicitly disclose any exclusions or inaccessible areas.

### 5.6 Adapter

An Adapter is an extension component that connects APRIV to a specific Agent environment, state domain, or acquisition and observation mechanism.

An adapter may provide capabilities such as:

- Acquiring baseline state.
- Observing current state.
- Describing supported resources.
- Reporting acquisition consistency.
- Providing evidence references.
- Declaring limitations and side effects.

Adapters must declare their capabilities and trust assumptions. APRIV must not assume that all adapters provide equivalent guarantees.

### 5.7 APRIV Runtime

The APRIV Runtime is the execution environment responsible for managing baseline acquisition, adapter invocation, verification tasks, evidence persistence, and task status.

The long-term design aims to keep runtime tasks independent of the lifecycle of an Agent conversation wherever the host environment permits.

### 5.8 Agent Integration Interface

The Agent Integration Interface is the standardized mechanism through which an Agent environment or external integration can request APRIV operations and receive structured results.

Possible interfaces include APIs, command-line tools, protocol-based integrations, or other defined invocation methods.

The existence of a common interface does not guarantee that every Agent supports every integration capability.

### 5.9 Execution Gate

An Execution Gate is a host-level mechanism that prevents an Agent task from beginning until required APRIV operations have completed successfully.

A prompt instruction asking an Agent to invoke APRIV is not an enforceable execution gate.

Enforcement requires support from the Agent host, scheduler, runtime, or another component with actual authority over task execution.

## 6. Architecture and Integration Model

### 6.1 Core Architecture

The long-term APRIV architecture may consist of the following logical components:

- **APRIV Core:** Provides baseline management, evidence management, invariant evaluation, result classification, and shared data models.
- **APRIV Runtime:** Manages acquisition and verification tasks independently of Agent conversation state where possible.
- **Integration Interfaces:** Expose standardized operations to Agent environments and external applications.
- **Adapter System:** Connects the core to specific Agents, state domains, and acquisition mechanisms.
- **User Interface:** Allows users to configure integrations, select protected workspaces or sessions, manage baselines, and review reports.

These are logical responsibilities. Their physical deployment may vary.

### 6.2 Standardized Invocation

APRIV should expose a documented and stable invocation model.

Potential operations include:

- Create a baseline.
- Query baseline status.
- Retrieve baseline metadata.
- Request post-rollback verification.
- Query verification status.
- Retrieve verification reports and evidence references.
- Discover available adapters and declared capabilities.

The exact API, command syntax, authentication model, and transport protocols will be defined in later technical specifications.

### 6.3 Agent Integration

An Agent may interact with APRIV through an available integration mechanism.

Integration levels may include:

1. **Agent-Initiated Invocation:** The Agent or its tools explicitly request APRIV operations.
2. **Host-Managed Integration:** The Agent host invokes APRIV as part of its task lifecycle.
3. **Enforced Execution Gate:** The Agent host prevents task execution until required baseline acquisition has completed.

Agent-initiated invocation improves accessibility but does not guarantee that an Agent will always invoke APRIV.

A system prompt or instruction may encourage invocation, but must not be treated as a security boundary or enforcement mechanism.

Only an integration with sufficient host-level execution authority can enforce a mandatory pre-execution baseline requirement.

### 6.4 User-Defined and Third-Party Adapters

The long-term design should allow users and third parties to develop adapters for their own Agent environments and state domains.

APRIV should provide a documented adapter protocol and, where practical, a development SDK and compatibility tests.

Adapters must declare:

- Supported Agent environments or state domains.
- Supported acquisition and observation operations.
- Required permissions and credentials.
- Acquisition consistency guarantees.
- Evidence formats and references.
- Known limitations and side effects.
- Version and compatibility information.

An adapter's declaration is not, by itself, proof of its correctness or trustworthiness.

### 6.5 Runtime Independence

APRIV acquisition and verification tasks should not depend on an Agent conversation remaining active.

Where supported by the deployment environment, APRIV should persist task state and continue an already accepted operation if the Agent conversation is paused, suspended, or cancelled.

This does not guarantee survival after operating-system shutdown, process termination, host failure, or loss of required external resources.

Runtime independence is a long-term architectural objective and is not a requirement for the version 0.1.0 prototype.

### 6.6 Execution Gate Limitations

A mandatory pre-execution baseline requires control over the Agent's actual task execution path.

APRIV cannot guarantee that an Agent will wait for baseline acquisition merely by injecting instructions into its system prompt.

If the Agent host does not expose an enforceable interception or scheduling mechanism, APRIV can provide invocation and reporting capabilities but cannot guarantee that the Agent will not begin work first.

The integration must declare whether its execution gate is enforced, advisory, or unavailable.

## 7. Baseline Acquisition Model

### 7.1 Acquisition Methods

APRIV should support different acquisition methods according to the characteristics of each state domain.

Possible methods include:

- Direct copying for suitable static or controlled resources.
- File-system or volume snapshots.
- Database-native backups or exports.
- Domain-specific APIs.
- Version history and audit records.
- Structured observations.
- References to independently maintained snapshots.

A direct copy must not automatically be considered a consistent representation of a state domain.

### 7.2 Baseline Acquisition Requirements

Each acquisition operation should record:

- Baseline identifier.
- Acquisition start and completion times.
- Acquisition source and adapter identity.
- Initiating user, host, or process where available.
- Covered resources and state domains.
- Acquisition method.
- Consistency guarantees and assumptions.
- Integrity information.
- Permissions and relevant access limitations.
- Known omissions and side effects.

### 7.3 Acquisition Consistency

A baseline should represent a sufficiently well-defined state for its declared verification purpose.

If the source changes during acquisition, the adapter must either use a mechanism that provides an appropriate consistent view or report the resulting limitation.

Examples of possible consistency mechanisms include:

- Atomic or point-in-time snapshots.
- Transaction-consistent database backups.
- Controlled write suspension.
- Version-based observation.
- Repeated observations with explicit stability checks.

Repeated observation alone does not guarantee atomic consistency.

If acquisition consistency cannot be established to the required level, the baseline must be marked as limited or unsuitable for the affected verification requirements.

### 7.4 Baseline Independence and Protection

Baseline data and evidence should be stored separately from the state being evaluated whenever practical.

Access controls should prevent the evaluated Agent from modifying protected baseline data and verification evidence.

The protection model must document its assumptions, including the limits of local administrator or equivalent privileged access.

### 7.5 Baseline Trust

APRIV must evaluate baseline provenance, acquisition integrity, completeness, and declared trust assumptions.

A baseline supplied by a user, Agent, adapter, or external system is not automatically trustworthy merely because it was successfully imported.

The baseline's suitability must be evaluated against the requirements of the intended verification operation.

## 8. Verification Model

The verification workflow consists of the following logical stages:

1. **Baseline Acquisition or Selection:** Obtain a baseline or select an existing valid baseline.
2. **Baseline Validation:** Check baseline provenance, integrity, consistency, and suitability.
3. **Scope Definition:** Identify the resources and invariants to be checked.
4. **State Observation:** Independently collect the post-rollback state.
5. **Evidence Validation:** Evaluate evidence availability, integrity, and relevance.
6. **Invariant Evaluation:** Compare observed state against the baseline and recovery invariants.
7. **Result Classification:** Determine whether the result is PASS, DRIFT, or UNKNOWN.
8. **Report Generation:** Produce a structured report with evidence and limitations.

If the baseline is invalid, evidence is insufficient, or required resources cannot be inspected, APRIV must not produce PASS.

## 9. Verification Results

APRIV defines three primary verification outcomes.

### 9.1 PASS

The declared verification scope has been checked, all required invariants have been satisfied, and the available evidence meets the verification requirements.

PASS only applies to the explicitly declared scope.

### 9.2 DRIFT

A confirmed difference exists between the observed state and the expected recovery requirements.

The report should identify the affected resource, the relevant invariant, and the supporting evidence whenever possible.

### 9.3 UNKNOWN

APRIV cannot reliably determine whether the recovery requirements have been satisfied.

Possible reasons include:

- Missing or invalid baseline.
- Insufficient evidence.
- Inaccessible resources.
- Conflicting observations.
- Incomplete verification coverage.
- Unstable state during observation.
- Unreliable acquisition consistency.
- Unverifiable adapter output or provenance.

UNKNOWN must never be automatically converted into PASS.

## 10. Evidence and Traceability

Every verification report should provide enough information to understand how its conclusion was reached.

The report format should include:

- Verification identifier.
- Verification timestamp and window.
- Verification scope.
- Baseline reference and provenance.
- Acquisition method and adapter identity.
- Observed resources.
- Evaluated invariants.
- Evidence references.
- Detected differences.
- Final verification result.
- Limitations and unresolved conditions.

Evidence collection should preserve source information and relevant timestamps.

APRIV should distinguish between evidence that proves a difference and evidence that is merely insufficient to establish a conclusion.

## 11. Safety and Reliability Requirements

### 11.1 Observation Side Effects

Some read operations may still produce side effects, such as access logs, metadata changes, message consumption, or API usage.

Adapters must document relevant observation behavior and potential side effects.

The initial implementation should avoid operations that may modify or consume the state being verified.

### 11.2 Concurrent State Changes

The observed state may change while acquisition or verification is in progress.

The implementation should use mechanisms appropriate to the selected state domain to detect or constrain relevant concurrent changes.

If state stability cannot be established to the required level, the result must reflect that limitation.

### 11.3 Baseline Trust

APRIV must document the origin, acquisition method, integrity, and trust assumptions of each baseline.

A baseline supplied solely by the Agent or rollback mechanism under evaluation must not automatically be considered trustworthy.

### 11.4 Adapter Security

Adapters may access sensitive Agent or system state and must therefore be treated as security-relevant components.

The architecture should support:

- Explicit permission declarations.
- Least-privilege execution where practical.
- Separation of adapter execution from protected evidence storage.
- Input and output validation.
- Version and compatibility identification.
- Documentation of external dependencies and side effects.

Third-party adapter availability does not imply official endorsement or trust.

### 11.5 Execution Gate Reliability

Where an integration claims to enforce pre-execution baseline acquisition, the enforcement mechanism must be located in a component with actual authority over Agent task execution.

Prompt instructions alone are insufficient.

If the gate cannot verify successful baseline acquisition, it should block the protected task or explicitly report that enforcement was unavailable, according to the configured policy.

### 11.6 Verification Limitations

APRIV can only make claims supported by its declared scope and collected evidence.

It must not claim that an entire system has been restored when only a subset of its state has been inspected.

## 12. Version 0.1.0 Development and Evaluation

Version 0.1.0 aims to demonstrate that independent post-rollback verification is technically feasible in a controlled environment.

The initial prototype should include:

- A baseline acquisition or validation mechanism for a limited state domain.
- A limited state observation implementation.
- A basic representation of recovery invariants.
- State comparison and difference detection.
- PASS, DRIFT, and UNKNOWN classification.
- Evidence-backed verification reports.
- Reproducible test scenarios.

The initial prototype may use a built-in acquisition mechanism. A complete public adapter SDK, universal Agent interface, independent runtime, graphical frontend, and enforceable Agent execution gate are not required for this version.

### 12.1 Initial Evaluation Scenarios

**Scenario A: Complete Recovery**

A controlled environment is modified, rolled back, and independently inspected.

Expected result: PASS, provided all required checks and evidence are valid.

**Scenario B: Incomplete Recovery**

An Agent modifies three files and a database record. The rollback mechanism restores only two files, leaving the remaining changes in place.

Expected result: DRIFT, with evidence identifying the remaining differences.

**Scenario C: Insufficient Observability**

The observed files appear restored, but a required resource cannot be accessed.

Expected result: UNKNOWN, because the declared verification scope cannot be fully checked.

**Scenario D: Unreliable Baseline**

The baseline cannot be validated, its acquisition consistency is insufficient, or its origin is not adequately trustworthy.

Expected result: UNKNOWN, not PASS.

These scenarios are initial evaluation targets, not claims of existing implementation.

## 13. Out of Scope for Version 0.1.0

The following capabilities are not required for the initial prototype:

- Universal support for all Agent frameworks.
- A complete third-party adapter ecosystem.
- A universal Agent lifecycle integration.
- Enforced execution gates across arbitrary Agent hosts.
- A fully independent long-running runtime.
- A complete graphical frontend.
- Automatic rollback execution.
- Automatic repair of detected differences.
- Full Agent memory rollback verification.
- Cross-Agent state coordination and verification.
- Universal verification of external APIs and remote services.
- Verification of arbitrary physical-world state.
- Formal proof of complete system restoration.

These may be considered in later versions after the initial verification model has been evaluated.

## 14. Future Development

Potential future directions include:

- Additional state-domain adapters.
- A standardized adapter protocol and development SDK.
- Standardized Agent invocation interfaces.
- Integration with Agent frameworks and task lifecycle hooks.
- Independent runtime and persistent task management.
- Optional host-enforced execution gates.
- User interface for workspace, session, and baseline management.
- Adapter compatibility testing and security review.
- More advanced baseline integrity mechanisms.
- Cross-resource consistency verification.
- Agent memory and internal state verification.
- Multi-Agent environment support.
- Asynchronous recovery and eventual-consistency evaluation.
- More advanced concurrency and snapshot mechanisms.
- Stronger evidence integrity and audit capabilities.
- Community-maintained and organization-specific adapters.

Future development will depend on experimental results, technical feasibility, security evaluation, and actual user requirements.

## 15. Project Objective

APRIV aims to establish an independent and evidence-based approach to evaluating post-rollback integrity across heterogeneous Agent environments.

Version 0.1.0 will focus on proving the feasibility of a limited but complete verification workflow.

The long-term objective is to extend this model into a reusable and extensible verification framework through standardized interfaces, independent runtime capabilities, and a diverse adapter ecosystem.

> Don't trust the rollback. Verify the state.
