# R10 shared V100 lease hardening candidate

Base 7be10a4c641500cb077cc6f310bd62c4636985f5, R9 independent review #217 still open. Completion checker
comment #217/7296938005 found 12 malformed acquire records among 24
history lines and 3 unconfirmed early CPU release records. No evidence
of actual overlap. Preserve the original historical ledger.

Candidate fixes JSON string encoding, explicit unknown GPU/process/unit
queries, post-lock checks, stale reservation HOLD rather than automatic
deletion, unit start identity/ambiguity guard, explicit main/control PID
and cgroup-v2 populated=0 evidence before release. On unconfirmed
termination or start failure, retain state and refuse cooperative
successors; physical flock descriptors cannot survive supervisor exit.
No automatic state reconciliation, no post-unlock unit cleanup.
The revised script is a **candidate, not deployed**. It deliberately
holds when systemd/cgroup evidence is unavailable, including an absent
cgroup. Actual successful path, unit name/identity and lifecycle
compatibility, durable filesystem behavior, failure/recovery, and
both controllers' lock ordering must be independently verified before
adoption. Existing MT dispatchers that ignore the durable HOLD are not
excluded after supervisor exit; MT #27 acknowledgement and adoption
are required. Do not attempt live deployment or resource acquisition
during another project workload. No GPU run or live lease state change.

Offline relay job job_01M8QJC9X300XHWG99T9S1MWBP EXIT0: bash -n and
6/6 shell-function tests using only synthetic/mocked inputs and
temporary locks; no real systemd or GPU dispatch.
Script SHA256 55dcbb4d3e168c743faa7a65aee03dcaea31ebdea59e08687d085660e061b747;
test SHA256 aeff2944175dd567c62d581bdb84efadbf2e7e3fcb3046cabcded43ef9fbcf05.
R9 successful results remain intact. No independent review, production
adoption, new claims, or actual reference labels.
