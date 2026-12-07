import hashlib
import json
import math
import time
from typing import Any, Dict, Optional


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
        if isinstance(amount, bool):
            self.amount = float("nan")
        else:
            try:
                self.amount = round(float(amount), 8)
            except (TypeError, ValueError):
                self.amount = float("nan")
        self.timestamp = time.time() if timestamp is None else timestamp
        self.signature = signature

    def to_dict(self) -> Dict[str, Any]:
        """Returns a canonical dictionary of transaction fields."""
        return {
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": self.amount,
            "timestamp": self.timestamp,
        }

    def compute_hash(self) -> str:
        """Calculates the unique SHA-256 hash of the transaction data."""
        canonical_json = json.dumps(self.to_dict(), sort_keys=True)
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def sign(self, private_signer_key: str) -> None:
        """Simulates signing transaction with private key using deterministic HMAC-SHA256."""
        if not isinstance(private_signer_key, str) or not private_signer_key.strip():
            raise ValueError("private_signer_key must be a non-empty string")
        tx_hash = self.compute_hash()
        signature_material = f"{private_signer_key}:{tx_hash}".encode("utf-8")
        self.signature = hashlib.sha256(signature_material).hexdigest()

    def is_valid(self) -> bool:
        """Validates transaction integrity and positive finite amount."""
        if not isinstance(self.sender, str) or not self.sender.strip():
            return False
        if not isinstance(self.recipient, str) or not self.recipient.strip():
            return False
        if not math.isfinite(self.amount) or self.amount <= 0:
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
