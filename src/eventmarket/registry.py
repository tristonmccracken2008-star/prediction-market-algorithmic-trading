"""Experiment registry: rules are frozen before results are seen.

* ``freeze`` stores the full specification and its hash in a hash-chained journal.
* ``record_trial`` counts every variant against the budget that was declared in advance.
* ``open_holdout`` allows one read of the sealed data, and only for an unchanged, frozen specification.
* ``amend`` creates a new version and keeps the old one. Nothing can be amended after the holdout was opened.

This makes honest mistakes visible. It is not protection against somebody who deliberately rewrites the whole file.
"""

from __future__ import annotations

import hashlib
import time

from .journal import Journal, canonical


class RegistryError(RuntimeError):
    pass


REQUIRED = ("hypothesis", "primary_metric", "decision_rule", "sample_size", "trial_budget")


def spec_hash(spec: dict) -> str:
    return hashlib.sha256(canonical(spec).encode()).hexdigest()


class ExperimentRegistry:
    def __init__(self, journal: Journal):
        self.journal = journal

    def _records(self, name: str, kind: str) -> list[dict]:
        return [r for r in self.journal.records if r["kind"] == kind and r["experiment"] == name]

    def current(self, name: str) -> dict:
        versions = self._records(name, "FREEZE")
        if not versions:
            raise RegistryError(f"{name} is not frozen")
        return versions[-1]

    def freeze(self, name: str, spec: dict) -> str:
        missing = [key for key in REQUIRED if key not in spec]
        if missing:
            raise RegistryError(f"the specification lacks {missing}")
        if self._records(name, "FREEZE"):
            raise RegistryError(f"{name} is already frozen; use amend")
        return self._freeze(name, spec, 1, "")

    def amend(self, name: str, spec: dict, reason: str) -> str:
        version = self.current(name)["version"]
        if self._records(name, "HOLDOUT_OPENED"):
            raise RegistryError("the holdout was already opened; changes now need a new experiment and new data")
        if not reason.strip():
            raise RegistryError("an amendment needs a reason")
        return self._freeze(name, spec, version + 1, reason)

    def _freeze(self, name: str, spec: dict, version: int, reason: str) -> str:
        digest = spec_hash(spec)
        self.journal.append("FREEZE", time.time_ns(), sync=True, experiment=name, version=version, spec=spec,
                            spec_sha256=digest, reason=reason)
        return digest

    def record_trial(self, name: str, parameters: dict) -> int:
        """Reserve one trial *before* it runs. Returns how many remain."""
        budget, used = self.current(name)["spec"]["trial_budget"], len(self._records(name, "TRIAL"))
        if used >= budget:
            raise RegistryError(f"{name}: the budget of {budget} trials is used up")
        self.journal.append("TRIAL", time.time_ns(), sync=True, experiment=name, parameters=parameters)
        return budget - used - 1

    def open_holdout(self, name: str, spec: dict) -> None:
        if spec_hash(spec) != self.current(name)["spec_sha256"]:
            raise RegistryError("the specification differs from the frozen one")
        if self._records(name, "HOLDOUT_OPENED"):
            raise RegistryError("the holdout can be opened only once")
        self.journal.append("HOLDOUT_OPENED", time.time_ns(), sync=True, experiment=name)

    def report(self, name: str, result: dict) -> None:
        """Record the result. Failures are recorded in the same way as successes."""
        if not self._records(name, "HOLDOUT_OPENED"):
            raise RegistryError("the holdout has not been opened")
        if self._records(name, "RESULT"):
            raise RegistryError("the result is already recorded")
        self.journal.append("RESULT", time.time_ns(), sync=True, experiment=name, result=result)
