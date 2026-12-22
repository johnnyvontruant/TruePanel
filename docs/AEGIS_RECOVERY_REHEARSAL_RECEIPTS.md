# AEGIS Recovery Rehearsal Receipts

## Outcome

This increment makes a recovery rehearsal disposable when its evidence changes.
AEGIS may label guidance `RECOVERY_REHEARSAL_TRUSTED` only while one exact receipt
still binds the correlated incident, Pathfinder guidance, machine verifier,
HoloDeck counterfactual model, and privacy-sanitized Black Box frame. The receipt
also carries an evidence-age limit and an explicit expiry.

The model remains read-only. It never performs the recovery, contacts a host,
acts on hardware, or grants control or production-trust authority.

## Architecture

The TruePanel-owned `recovery_rehearsal_receipt` interface canonicalizes and
SHA-256 binds five replaceable subjects:

1. the active correlated incident and probable shared cause;
2. the exact recovery guidance and Pathfinder owner;
3. the machine-verifiable postconditions;
4. the deterministic HoloDeck model and its result; and
5. the sanitized Black Box evidence frame.

A trusted result additionally requires fresh telemetry, a still-unexpired
receipt, a `Successful` simulation phase, all four counterfactual criteria,
zero network or hardware actions, and explicit denial of production mutation,
control authority, and production trust. Any missing, drifted, stale,
inconclusive, failed, error, or authority-bearing evidence becomes one
correlated HOLD incident.

## HoloDeck proof

The shared-cooling fixture removes the modeled loss of fan delivery and requires
the dependent thermal and drive-temperature signals to recover while unrelated
storage and network signals remain stable. Eleven deterministic scenarios cover
one exact trusted rehearsal and ten HOLD paths:

- incident evidence drift;
- guidance drift;
- verifier drift;
- HoloDeck model drift;
- Black Box frame substitution;
- receipt expiry;
- an inconclusive rehearsal;
- a failed verification criterion;
- a production-mutation claim; and
- a network-action claim.

The Recovery Coverage Matrix advances from 254/254 to 265/265. Twenty-four
related signals produce at most one probable-cause incident (96% fewer operator
alerts), and the original shared-cooling lead remains sample 19 versus isolated
threshold sample 46: 27 samples earlier.

## CI contract

CI regenerates the checkride byte-for-byte, requires the reviewed evidence
fixture, runs focused receipt tests, and preserves the receipt checkride with the
existing cross-runner evidence bundle. A new actionable recovery cannot remain
trusted after changing any bound incident, guidance, verifier, simulation, or
Black Box subject without generating and reviewing a new rehearsal.

## Prior-Art Field Report

Research was refreshed on 2026-12-21. Actual source, manifests, tests, or
documentation were inspected for the strongest candidates.

| Candidate | What it supplies or teaches | Maturity / dependency fit | License | Decision |
|---|---|---|---|---|
| [Argo Rollouts analysis types](https://github.com/argoproj/argo-rollouts/blob/master/pkg/apis/rollouts/v1alpha1/analysis_types.go) and [analysis behavior](https://github.com/argoproj/argo-rollouts/blob/master/docs/features/analysis.md) | Separates `Successful`, `Failed`, `Error`, and `Inconclusive`; supports consecutive success, failure, and inconclusive limits. | Mature CNCF deployment controller, but Kubernetes-specific and far heavier than a NAS receipt. | Apache-2.0 | Adapt the explicit result-state semantics; do not import the controller. |
| [LitmusChaos probe engine](https://github.com/litmuschaos/litmus-go/blob/master/pkg/probe/probe.go) | Pre-, during-, continuous-, edge-, and post-chaos probes; records probe verdicts and can stop immediately on failure. | Mature CNCF chaos platform with privileged Kubernetes components inappropriate for BattleStation. | Apache-2.0 | Adapt edge/postcondition and fail-closed probe ideas inside HoloDeck; do not embed. |
| [Salesforce PyRCA Random Walk](https://github.com/salesforce/PyRCA/blob/main/pyrca/analyzers/random_walk.py) | Ranks causes over a directed causal graph and returns traceable cause paths rather than flat alert lists. | Useful research library with tests, but its runtime stack includes NumPy, pandas, scikit-learn, NetworkX, matplotlib, JPype, and optional plotting packages. | BSD-3-Clause | Keep as a future offline calibration oracle. Reject as an appliance/runtime dependency. |
| [Stronghold contract evaluator](https://github.com/mehdi-arfaoui/Stronghold/blob/main/packages/core/src/contracts/contract-evaluator.ts) | Recovery-as-code contracts, worst-case scenario aggregation, and explicit met/violated/unknown verdicts. | Promising and directly relevant, but young and cloud/AWS-oriented. | AGPL-3.0-only | Architectural inspiration only. No code, schema, or package copied because AGPL integration is unsuitable for this increment. |
| [Chaos Mesh](https://github.com/chaos-mesh/chaos-mesh) | Separates fault injection, workflow orchestration, status checks, and recovery observation. | Mature CNCF incubating project; requires Kubernetes controllers and privileged node daemons. | Apache-2.0 | Retain as a future external HoloDeck adapter; reject for NAS runtime use. |
| [Probavi](https://github.com/probavi/probavi) | Continuous restore testing with signed, tamper-evident evidence rather than trusting backup-success logs. | Attractive adjacent design, but pre-alpha and database/containers focused. | Repository license must be rechecked before any adoption. | Learn from disposable restore proof; no integration. |
| [statem verification guide](https://github.com/henryqin1997/statem/blob/main/docs/verification-guide.md) | A receipt should record dependencies whose mutation invalidates it, and freshness proves attempt membership rather than semantic correctness. | Young project; the guidance precisely describes the missing invalidation boundary. | License must be rechecked before any code reuse. | Adapt the idea only; TruePanel implementation is original. |

### Build versus adopt

Build the bounded receipt interface in TruePanel. The implementation is small,
deterministic, dependency-free, and specific to the existing incident, guidance,
HoloDeck, Black Box, and safety contracts. Importing a Kubernetes controller or
the PyRCA scientific stack would add considerable attack and maintenance surface
without improving this narrow evidence-binding problem.

No third-party code, schema, binary, service, credential, or private material was
copied or added. The external projects remain replaceable conceptual or future
adapter references, so no new third-party notice is required.

### Rejected candidates and failed approaches

- Treating a successful simulation as indefinitely trusted was rejected because
  the incident, guidance, verifier, or model can change afterward.
- A timestamp without subject digests was rejected because fresh evidence can
  still describe the wrong incident.
- A digest without expiry was rejected because unchanged but old evidence is not
  evidence about the current machine state.
- A single recovered metric was rejected; the shared cause, dependent signals,
  guidance verifier, and unrelated-signal stability must all agree.
- PyRCA runtime adoption was rejected for dependency weight and because learned
  causal graphs should not silently replace TruePanel's explicit safety policy.
- Stronghold code or schemas were rejected because the repository is
  AGPL-3.0-only and the candidate is too young for a core appliance contract.
- Chaos Mesh and LitmusChaos runtime adoption was rejected because their
  Kubernetes and privileged-injection assumptions do not fit TruePanel's host.

### Collaboration opportunity

The strongest collaboration opportunity is with the Argo Rollouts and
LitmusChaos maintainers around a portable, authority-free analysis/probe receipt
that distinguishes failed, errored, inconclusive, and expired verification.
For causal ranking, Salesforce PyRCA is the best project for JT to approach once
TruePanel has enough privacy-safe Black Box recordings for offline comparison.

## Remaining risks and next step

This proves content binding and freshness mechanics, not the accuracy of the
HoloDeck model, field effectiveness of guidance, operator independence, or safe
physical execution. A SHA-256 receipt is integrity evidence, not a signature or
external timestamp. All evidence is generated inside one development trust
domain.

The strongest next step is to replay this exact interface against an opt-in,
privacy-sanitized Black Box recording of a real resolved cooling incident. The
replay should remain read-only, compare the predicted postconditions with the
recorded recovery, and require independent operator review before any field or
production trust claim.

## Safety status

**NO DEPLOY.** No BattleStation access, host change, service disturbance,
hardware actuation, storage or network operation, credential handling, trust
promotion, or main-branch merge occurred.
