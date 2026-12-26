import math
import time
from typing import Any, Dict, List, Optional, Set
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
        pending_spend = round(
            sum(
                tx.amount for tx in self.pending_transactions
                if tx.sender == transaction.sender
            ),
            8,
        )
        if round(sender_balance - pending_spend, 8) < transaction.amount:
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

    def get_transaction_history(self, address: str) -> List[Transaction]:
        """Returns all confirmed transactions involving `address` as sender or recipient."""
        if not isinstance(address, str) or not address.strip():
            return []

        return [
            tx
            for block in self.chain
            for tx in block.transactions
            if tx.sender == address or tx.recipient == address
        ]

    def get_transaction_by_hash(self, tx_hash: str) -> Optional[Transaction]:
        """Searches confirmed blocks for a transaction matching `tx_hash`, or returns None."""
        if not isinstance(tx_hash, str) or not tx_hash:
            return None

        for block in self.chain:
            match = block.get_transaction(tx_hash)
            if match is not None:
                return match
        return None

    def get_total_supply(self) -> float:
        """Returns the total circulating coin supply minted across all confirmed blocks."""
        total = sum(
            tx.amount
            for block in self.chain
            for tx in block.transactions
            if tx.sender in ("NETWORK", "COINBASE")
        )
        return round(total, 8)

    @staticmethod
    def _is_valid_genesis(genesis: Block) -> bool:
        if genesis.index != 0 or genesis.previous_hash != "0" * 64:
            return False
        return genesis.compute_hash() == genesis.hash and genesis.has_valid_transactions()

    def _apply_block_ledger_rules(
        self,
        block: Block,
        balances: Dict[str, float],
        seen_tx_hashes: Set[str],
    ) -> bool:
        coinbase_count = 0
        expected_reward = round(self.mining_reward, 8)

        for tx in block.transactions:
            if tx.sender == "NETWORK":
                return False

            if tx.sender == "COINBASE":
                coinbase_count += 1
                if coinbase_count > 1 or tx.amount != expected_reward:
                    return False
                balances[tx.recipient] = round(balances.get(tx.recipient, 0.0) + tx.amount, 8)
                continue

            tx_hash = tx.compute_hash()
            if tx_hash in seen_tx_hashes:
                return False
            seen_tx_hashes.add(tx_hash)

            sender_balance = balances.get(tx.sender, 0.0)
            if round(sender_balance - tx.amount, 8) < 0:
                return False

            balances[tx.sender] = round(sender_balance - tx.amount, 8)
            balances[tx.recipient] = round(balances.get(tx.recipient, 0.0) + tx.amount, 8)

        return True

    def is_chain_valid(self) -> bool:
        """
        Performs full cryptographic and ledger audit of the blockchain:
        1. Validates sequential block indices and previous_hash linkage.
        2. Recalculates block hashes to detect any tampering with header/nonce.
        3. Recalculates Merkle roots and enforces replay, balance, and coinbase rules.
        4. Verifies Proof of Work difficulty constraint.
        """
        if not self.chain:
            return False

        genesis = self.chain[0]
        if not self._is_valid_genesis(genesis):
            return False

        balances: Dict[str, float] = {}
        seen_tx_hashes: Set[str] = set()
        for tx in genesis.transactions:
            balances[tx.recipient] = round(balances.get(tx.recipient, 0.0) + tx.amount, 8)

        target_prefix = "0" * self.difficulty

        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]

            if current.index != i:
                return False

            if current.previous_hash != previous.hash:
                return False

            if current.compute_hash() != current.hash:
                return False

            if not current.has_valid_transactions():
                return False

            if not current.hash.startswith(target_prefix):
                return False

            if not self._apply_block_ledger_rules(current, balances, seen_tx_hashes):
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

    def get_block_by_hash(self, block_hash: str) -> Optional[Block]:
        """Returns the confirmed block matching `block_hash`, or None if not found."""
        if not isinstance(block_hash, str) or not block_hash:
            return None
        for block in self.chain:
            if block.hash == block_hash:
                return block
        return None

    def get_unique_addresses(self) -> Set[str]:
        """Returns the set of non-protocol addresses appearing in confirmed blocks."""
        addresses: Set[str] = set()
        for block in self.chain:
            for tx in block.transactions:
                if tx.sender not in ("NETWORK", "COINBASE"):
                    addresses.add(tx.sender)
                addresses.add(tx.recipient)
        return addresses

    def get_pending_transactions_for(self, address: str) -> List[Transaction]:
        """Returns pending mempool transactions where `address` is sender or recipient."""
        if not isinstance(address, str) or not address.strip():
            return []
        return [
            tx
            for tx in self.pending_transactions
            if tx.sender == address or tx.recipient == address
        ]

    def to_dict(self) -> Dict[str, Any]:
        """Exports the blockchain configuration, ledger blocks, and mempool as a dictionary."""
        return {
            "difficulty": self.difficulty,
            "mining_reward": self.mining_reward,
            "chain": [block.to_dict() for block in self.chain],
            "pending_transactions": [tx.to_dict() for tx in self.pending_transactions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Blockchain":
        """Reconstructs a Blockchain instance from a serialized dictionary."""
        if not isinstance(data, dict):
            raise ValueError("data must be a dictionary")
        if "chain" not in data or not isinstance(data["chain"], list) or not data["chain"]:
            raise ValueError("chain must be a non-empty list")

        pending_raw = data.get("pending_transactions", [])
        if not isinstance(pending_raw, list):
            raise ValueError("pending_transactions must be a list")

        instance = cls(
            difficulty=data.get("difficulty", 3),
            mining_reward=data.get("mining_reward", 50.0),
        )
        instance.chain = [Block.from_dict(block_data) for block_data in data["chain"]]
        instance.pending_transactions = [Transaction.from_dict(tx_data) for tx_data in pending_raw]
        return instance
