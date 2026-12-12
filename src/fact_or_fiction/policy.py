"""Security and write-gate policy for Fact or Fiction."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import ActionIntent


class PolicyViolation(PermissionError):
    """Raised when an operation violates read-only or path-containment rules."""


@dataclass
class PolicyGuard:
    """Enforces read-only default, digest-bound ActionIntents, and path containment."""

    read_only: bool = True
    workspace_root: Path = Path(".")

    def resolve_safe_path(self, target: str | Path) -> Path:
        """Resolve a path and ensure it stays inside workspace_root."""
        root = self.workspace_root.resolve()
        candidate = (root / target).resolve() if not Path(target).is_absolute() else Path(target).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise PolicyViolation(
                f"Path escapes workspace root: {candidate} is outside {root}"
            ) from exc
        return candidate

    def authorize_mutation(
        self,
        intent: ActionIntent | None,
        action: str,
        target: str,
        payload: Any,
    ) -> ActionIntent:
        """Verify that mutation is permitted and the ActionIntent matches the payload."""
        if self.read_only:
            raise PolicyViolation(
                f"Read-only court refuses mutation '{action}'. "
                "Provide a writable policy or use --dry-run."
            )
        if intent is None:
            raise PolicyViolation(
                f"Missing digest-bound ActionIntent for mutation '{action}'."
            )
        if intent.action != action or intent.target != target:
            raise PolicyViolation(
                f"ActionIntent mismatch: expected ({action}, {target}), "
                f"got ({intent.action}, {intent.target})."
            )
        raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        expected_digest = hashlib.sha256(raw).hexdigest()
        if intent.payload_digest != expected_digest:
            raise PolicyViolation(
                "ActionIntent payload_digest does not match current mutation payload."
            )
        return intent
