import hashlib
import hmac
import json
import math
import time
from typing import Any, Dict, Optional


def _parse_finite_float(value: Any, decimals: Optional[int] = None) -> float:
    """Converts numeric input to a float (or NaN for booleans/unparseable values)."""
    if isinstance(value, bool):
        return float("nan")
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return float("nan")
    if not math.isfinite(numeric):
        return float("nan")
    return round(numeric, decimals) if decimals is not None else numeric


class Transaction:
    """Represents a financial or state transition between two parties."""

    def __init__(
        self,
        sender: str,
        recipient: str,
        amount: float,
        timestamp: Optional[float] = None,
        signature: Optional[str] = None,
    ):
        self.sender = sender
        self.recipient = recipient
        self.amount = _parse_finite_float(amount, decimals=8)
        self.timestamp = time.time() if timestamp is None else _parse_finite_float(timestamp)
        self.signature = signature

    def to_dict(self) -> Dict[str, Any]:
        """Returns a canonical dictionary of transaction fields."""
        return {
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": self.amount,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Transaction":
        """Reconstructs a Transaction instance from a dictionary."""
        if not isinstance(data, dict):
            raise ValueError("data must be a dictionary")
        for key in ("sender", "recipient", "amount"):
            if key not in data:
                raise ValueError(f"missing required transaction field: {key}")

        return cls(
            sender=data["sender"],
            recipient=data["recipient"],
            amount=data["amount"],
            timestamp=data.get("timestamp"),
            signature=data.get("signature"),
        )

    def compute_hash(self) -> str:
        """Calculates the unique SHA-256 hash of the transaction data."""
        canonical_json = json.dumps(self.to_dict(), sort_keys=True)
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def _compute_signature(self, private_signer_key: str) -> str:
        tx_hash = self.compute_hash()
        signature_material = f"{private_signer_key}:{tx_hash}".encode("utf-8")
        return hashlib.sha256(signature_material).hexdigest()

    def sign(self, private_signer_key: str) -> None:
        """Simulates signing transaction with private key using deterministic SHA-256."""
        if not isinstance(private_signer_key, str) or not private_signer_key.strip():
            raise ValueError("private_signer_key must be a non-empty string")
        self.signature = self._compute_signature(private_signer_key)

    def verify_signature(self, private_signer_key: str) -> bool:
        """Verifies that the attached signature matches the transaction data and signer key."""
        if not self.is_valid():
            return False
        if not isinstance(private_signer_key, str) or not private_signer_key.strip():
            return False
        if not isinstance(self.signature, str):
            return False
        expected = self._compute_signature(private_signer_key)
        return hmac.compare_digest(self.signature, expected)

    def is_valid(self) -> bool:
        """Validates transaction integrity, timestamp, and positive finite amount."""
        if not isinstance(self.sender, str) or not self.sender.strip():
            return False
        if not isinstance(self.recipient, str) or not self.recipient.strip():
            return False
        if not math.isfinite(self.amount) or self.amount <= 0:
            return False
        if not math.isfinite(self.timestamp) or self.timestamp < 0:
            return False

        # Genesis / Coinbase reward transactions have sender 'COINBASE' or 'NETWORK'
        if self.sender in ("COINBASE", "NETWORK"):
            return True

        return isinstance(self.signature, str) and bool(self.signature.strip())

    def __repr__(self) -> str:
        sender = str(self.sender or "")[:8]
        recipient = str(self.recipient or "")[:8]
        return f"<Tx {sender}.. -> {recipient}..: {self.amount} SETU>"

    def to_summary(self) -> str:
        """Returns a compact one-line summary string of the transaction."""
        status = "signed" if self.signature else "unsigned"
        sender = str(self.sender or "")[:10]
        recipient = str(self.recipient or "")[:10]
        return f"[{status}] {sender} -> {recipient} : {self.amount} SETU"
