import hashlib
import hmac
import json
import time
from typing import Any, Dict, List, Optional
from .transaction import Transaction


def _hash_pair(left_hash: str, right_hash: str) -> str:
    """Hashes two concatenated child Merkle node digests using SHA-256."""
    combined = (left_hash + right_hash).encode("utf-8")
    return hashlib.sha256(combined).hexdigest()


def _advance_merkle_level(hashes: List[str]) -> List[str]:
    """Computes the parent level of a binary Merkle tree, duplicating an odd trailing hash."""
    padded = list(hashes)
    if len(padded) % 2 != 0:
        padded.append(padded[-1])

    return [_hash_pair(padded[i], padded[i + 1]) for i in range(0, len(padded), 2)]


def compute_merkle_root(transactions: List[Transaction]) -> str:
    """Computes the binary Merkle root hash from an array of transactions."""
    if not transactions:
        return hashlib.sha256(b"empty_block").hexdigest()

    hashes = [tx.compute_hash() for tx in transactions]
    while len(hashes) > 1:
        hashes = _advance_merkle_level(hashes)

    return hashes[0]


def compute_merkle_proof(
    transactions: List[Transaction],
    target_tx: Transaction,
) -> Optional[List[Dict[str, str]]]:
    """
    Generates a Merkle audit path proving `target_tx` is included in `transactions`.
    Returns a list of sibling steps (`{"position": "left"|"right", "hash": str}`),
    or None if `target_tx` is not present.
    """
    if not transactions or not isinstance(target_tx, Transaction):
        return None

    target_hash = target_tx.compute_hash()
    hashes = [tx.compute_hash() for tx in transactions]
    try:
        index = hashes.index(target_hash)
    except ValueError:
        return None

    proof: List[Dict[str, str]] = []
    while len(hashes) > 1:
        padded = list(hashes)
        if len(padded) % 2 != 0:
            padded.append(padded[-1])

        if index % 2 == 0:
            proof.append({"position": "right", "hash": padded[index + 1]})
        else:
            proof.append({"position": "left", "hash": padded[index - 1]})

        hashes = _advance_merkle_level(hashes)
        index //= 2

    return proof


def verify_merkle_proof(
    tx_hash: str,
    proof: List[Dict[str, str]],
    merkle_root: str,
) -> bool:
    """Verifies a Merkle audit path against a known block Merkle root."""
    if not isinstance(tx_hash, str) or not tx_hash:
        return False
    if not isinstance(merkle_root, str) or not merkle_root:
        return False
    if not isinstance(proof, list):
        return False

    current_hash = tx_hash
    for step in proof:
        if not isinstance(step, dict):
            return False
        position = step.get("position")
        sibling_hash = step.get("hash")
        if not isinstance(sibling_hash, str) or not sibling_hash:
            return False
        if position == "left":
            current_hash = _hash_pair(sibling_hash, current_hash)
        elif position == "right":
            current_hash = _hash_pair(current_hash, sibling_hash)
        else:
            return False

    return hmac.compare_digest(current_hash, merkle_root)


class Block:
    """Represents a discrete block in the ledger chain containing verified transactions."""

    def __init__(
        self,
        index: int,
        transactions: List[Transaction],
        previous_hash: str,
        timestamp: Optional[float] = None,
        nonce: int = 0,
        merkle_root: Optional[str] = None,
    ):
        self.index = index
        self.transactions = list(transactions) if transactions is not None else []
        self.previous_hash = previous_hash
        self.timestamp = time.time() if timestamp is None else timestamp
        self.nonce = nonce
        self.merkle_root = compute_merkle_root(self.transactions) if merkle_root is None else merkle_root
        self.hash = self.compute_hash()

    def compute_hash(self) -> str:
        """Calculates double-SHA-256 header hash satisfying Nakamoto block architecture."""
        header_data = {
            "index": self.index,
            "previous_hash": self.previous_hash,
            "merkle_root": self.merkle_root,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
        }
        canonical_str = json.dumps(header_data, sort_keys=True).encode("utf-8")
        first_round = hashlib.sha256(canonical_str).digest()
        return hashlib.sha256(first_round).hexdigest()

    def mine_block(self, difficulty: int) -> int:
        """
        Executes Proof-of-Work: repeatedly increments the nonce until the hash
        begins with `difficulty` number of leading zeros.
        """
        if isinstance(difficulty, bool) or not isinstance(difficulty, int) or difficulty < 0:
            raise ValueError("difficulty must be a non-negative integer")

        target_prefix = "0" * difficulty
        start_time = time.time()
        hashes_calculated = 0

        while not self.hash.startswith(target_prefix):
            self.nonce += 1
            self.hash = self.compute_hash()
            hashes_calculated += 1

        elapsed = max(time.time() - start_time, 0.0001)
        return int(hashes_calculated / elapsed)

    def has_valid_transactions(self) -> bool:
        """Verifies that all contained transactions are valid and Merkle root matches."""
        if not isinstance(self.transactions, list):
            return False

        for tx in self.transactions:
            if not isinstance(tx, Transaction) or not tx.is_valid():
                return False

        return self.merkle_root == compute_merkle_root(self.transactions)

    def get_merkle_proof(self, target_tx: Transaction) -> Optional[List[Dict[str, str]]]:
        """Returns the Merkle audit path for `target_tx` within this block."""
        return compute_merkle_proof(self.transactions, target_tx)

    def to_dict(self) -> Dict[str, Any]:
        """Provides human-readable JSON representation of the block."""
        return {
            "index": self.index,
            "hash": self.hash,
            "previous_hash": self.previous_hash,
            "merkle_root": self.merkle_root,
            "nonce": self.nonce,
            "timestamp": self.timestamp,
            "transactions": [tx.to_dict() for tx in self.transactions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Block":
        """Reconstructs a Block instance from a dictionary."""
        if not isinstance(data, dict):
            raise ValueError("data must be a dictionary")
        for key in ("index", "previous_hash", "transactions"):
            if key not in data:
                raise ValueError(f"missing required block field: {key}")
        if not isinstance(data["transactions"], list):
            raise ValueError("transactions must be a list")

        transactions = [Transaction.from_dict(tx) for tx in data["transactions"]]
        block = cls(
            index=data["index"],
            transactions=transactions,
            previous_hash=data["previous_hash"],
            timestamp=data.get("timestamp"),
            nonce=data.get("nonce", 0),
            merkle_root=data.get("merkle_root"),
        )
        if "hash" in data and isinstance(data["hash"], str):
            block.hash = data["hash"]
        return block

    def __repr__(self) -> str:
        return f"<Block #{self.index} [Hash: {self.hash[:10]}.. Nonce: {self.nonce}]>"

    def transaction_count(self) -> int:
        """Returns the number of transactions in this block."""
        return len(self.transactions)

    def get_transaction(self, tx_hash: str) -> Optional[Transaction]:
        """Returns the transaction matching `tx_hash` in this block, or None."""
        if not isinstance(tx_hash, str) or not tx_hash:
            return None
        for tx in self.transactions:
            if tx.compute_hash() == tx_hash:
                return tx
        return None

    def contains_transaction(self, tx_hash: str) -> bool:
        """Returns True if `tx_hash` is included in this block."""
        return self.get_transaction(tx_hash) is not None
