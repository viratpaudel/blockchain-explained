import hashlib
import hmac
import math
import secrets
from typing import Optional
from .transaction import Transaction


class Wallet:
    """
    Represents an asymmetric cryptographic user wallet.
    Generates private keys, derives public addresses, and signs transactions.
    """

    def __init__(self, name: str, private_key: Optional[str] = None):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must be a non-empty string")
        if private_key is not None and (not isinstance(private_key, str) or not private_key.strip()):
            raise ValueError("private_key must be a non-empty string when provided")

        self.name = name.strip()
        self.private_key = private_key if private_key is not None else secrets.token_hex(32)
        self.address = self._derive_address(self.private_key)

    @staticmethod
    def _derive_address(private_key: str) -> str:
        """Derives a deterministic public address by hashing the private key material."""
        first_hash = hashlib.sha256(private_key.encode("utf-8")).hexdigest()
        second_hash = hashlib.sha256(first_hash.encode("utf-8")).hexdigest()
        return f"0x{second_hash[:40]}"

    def create_transaction(self, recipient_address: str, amount: float) -> Transaction:
        """Creates and cryptographically signs an outbound transaction."""
        if not isinstance(recipient_address, str) or not recipient_address.strip():
            raise ValueError("recipient_address must be a non-empty string")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount <= 0:
            raise ValueError("amount must be a finite, positive number")

        tx = Transaction(
            sender=self.address,
            recipient=recipient_address.strip(),
            amount=amount,
        )
        tx.sign(self.private_key)
        return tx

    def __repr__(self) -> str:
        return f"<Wallet {self.name} [{self.address[:8]}...{self.address[-4:]}]>"

    def get_balance(self, blockchain) -> float:
        """Queries the blockchain ledger and returns this wallet's current balance."""
        return blockchain.get_balance(self.address)

    def sign_message(self, message: str) -> str:
        """Signs an arbitrary text message using this wallet's private key."""
        if not isinstance(message, str) or not message:
            raise ValueError("message must be a non-empty string")
        material = f"{self.private_key}:{message}".encode("utf-8")
        return hashlib.sha256(material).hexdigest()

    def verify_message(self, message: str, signature: str) -> bool:
        """Verifies a message signature against this wallet's private key."""
        if not isinstance(message, str) or not message:
            return False
        if not isinstance(signature, str) or not signature:
            return False
        return hmac.compare_digest(signature, self.sign_message(message))
