"""
Blockchain Reference Implementation Package.
Pure Python educational blockchain simulator demonstrating Proof of Work,
Merkle roots and proofs, cryptographic transaction verification, and ledger consensus.
"""

from .block import Block, compute_merkle_proof, compute_merkle_root, verify_merkle_proof
from .blockchain import Blockchain
from .node import Node
from .transaction import Transaction
from .wallet import Wallet

__all__ = [
    "Block",
    "Blockchain",
    "Node",
    "Transaction",
    "Wallet",
    "compute_merkle_proof",
    "compute_merkle_root",
    "verify_merkle_proof",
]
