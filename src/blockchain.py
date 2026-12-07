import math
import time
from typing import List, Optional
from .block import Block
from .transaction import Transaction


class Blockchain:
    """Manages the distributed ledger chain, mining operations, and consensus validation."""

    def __init__(self, difficulty: int = 3, mining_reward: float = 50.0):
        if not isinstance(difficulty, int) or isinstance(difficulty, bool) or difficulty < 0:
            raise ValueError("difficulty must be a non-negative integer")
        if (
            not isinstance(mining_reward, (int, float))
            or isinstance(mining_reward, bool)
            or not math.isfinite(mining_reward)
            or mining_reward < 0
        ):
            raise ValueError("mining_reward must be a finite, non-negative number")

        self.chain: List[Block] = []
        self.difficulty = difficulty
        self.mining_reward = mining_reward
        self.pending_transactions: List[Transaction] = []
        self.create_genesis_block()

    def create_genesis_block(self) -> None:
        """Constructs block #0 (the genesis block)."""
        genesis_tx = Transaction(
            sender="NETWORK",
            recipient="Satoshi",
            amount=50.0,
            timestamp=1231006505.0,  # Jan 3, 2009 Bitcoin genesis timestamp
            signature="genesis_signature_0000000000",
        )
        genesis_block = Block(
            index=0,
            transactions=[genesis_tx],
            previous_hash="0" * 64,
            timestamp=1231006505.0,
            nonce=2083236893,
        )
        self.chain.append(genesis_block)

    def get_latest_block(self) -> Block:
        """Returns the most recently mined block in the chain."""
        return self.chain[-1]

    def add_transaction(self, transaction: Transaction) -> bool:
        """Validates and appends a transaction to the mempool (pending queue)."""
        if not isinstance(transaction, Transaction):
            return False

        # Reward transactions are created internally; callers cannot mint them through the mempool.
        if transaction.sender in ("COINBASE", "NETWORK"):
            return False

        if not transaction.is_valid():
            return False

        transaction_hash = transaction.compute_hash()
        if any(tx.compute_hash() == transaction_hash for tx in self.pending_transactions):
            return False
        if any(
            tx.compute_hash() == transaction_hash
            for block in self.chain
            for tx in block.transactions
        ):
            return False

        sender_balance = self.get_balance(transaction.sender)
        pending_spend = sum(
            tx.amount for tx in self.pending_transactions
            if tx.sender == transaction.sender
        )
        if sender_balance - pending_spend < transaction.amount:
            return False

        self.pending_transactions.append(transaction)
        return True

    def mine_pending_transactions(self, miner_address: str) -> Block:
        """
        Batches pending transactions, mints the coinbase block reward,
        executes Proof-of-Work, and commits the new block to the chain.
        """
        if not isinstance(miner_address, str) or not miner_address.strip():
            raise ValueError("miner_address must be a non-empty string")

        clean_miner = miner_address.strip()

        # Coinbase transaction (miner reward)
        reward_tx = Transaction(
            sender="COINBASE",
            recipient=clean_miner,
            amount=self.mining_reward,
            timestamp=time.time(),
            signature="coinbase_proof",
        )

        transactions_to_mine = [reward_tx] + self.pending_transactions
        latest_block = self.get_latest_block()

        new_block = Block(
            index=latest_block.index + 1,
            transactions=transactions_to_mine,
            previous_hash=latest_block.hash,
        )

        new_block.mine_block(self.difficulty)
        self.chain.append(new_block)
        self.pending_transactions = []
        return new_block

    def get_balance(self, address: str) -> float:
        """Calculates current ledger balance for an address by aggregating all mined transactions."""
        if not isinstance(address, str) or not address.strip():
            return 0.0

        balance = 0.0
        for block in self.chain:
            for tx in block.transactions:
                if tx.sender == address:
                    balance -= tx.amount
                if tx.recipient == address:
                    balance += tx.amount
        return round(balance, 8)

    def is_chain_valid(self) -> bool:
        """
        Performs full cryptographic audit of the blockchain:
        1. Validates sequential block indices and previous_hash linkage.
        2. Recalculates block hashes to detect any tampering with header/nonce.
        3. Recalculates Merkle roots and validates reward/transaction rules.
        4. Verifies Proof of Work difficulty constraint.
        """
        if not self.chain:
            return False

        genesis = self.chain[0]
        if genesis.index != 0 or genesis.previous_hash != "0" * 64:
            return False
        if genesis.compute_hash() != genesis.hash or not genesis.has_valid_transactions():
            return False

        target_prefix = "0" * self.difficulty

        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]

            if current.index != i:
                return False

            # 1. Verify previous hash pointer
            if current.previous_hash != previous.hash:
                return False

            # 2. Verify hash recalculation
            if current.compute_hash() != current.hash:
                return False

            # 3. Verify Merkle root and transaction integrity
            if not current.has_valid_transactions():
                return False

            coinbase_count = sum(1 for tx in current.transactions if tx.sender == "COINBASE")
            if coinbase_count > 1 or any(tx.sender == "NETWORK" for tx in current.transactions):
                return False

            # 4. Verify Proof of Work target
            if not current.hash.startswith(target_prefix):
                return False

        return True

    def get_chain_length(self) -> int:
        """Returns the total number of blocks in the chain including genesis."""
        return len(self.chain)

    def get_pending_count(self) -> int:
        """Returns the number of transactions currently awaiting mining."""
        return len(self.pending_transactions)

    def get_block_by_index(self, index: int) -> Optional[Block]:
        """Returns the block at the specified index, or None if out of range."""
        if isinstance(index, bool) or not isinstance(index, int):
            return None
        if 0 <= index < len(self.chain):
            return self.chain[index]
        return None
