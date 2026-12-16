from collections import deque
from typing import Any, Dict, List, Set
from .block import Block
from .blockchain import Blockchain
from .transaction import Transaction


class Node:
    """
    Simulates a peer-to-peer full node in the decentralized network.
    Maintains a local ledger copy, synchronizes with connected peers,
    and applies longest-valid-chain consensus to resolve network forks.
    """

    def __init__(self, node_id: str, difficulty: int = 2):
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("node_id must be a non-empty string")
        self.node_id = node_id.strip()
        self.blockchain = Blockchain(difficulty=difficulty)
        self.peers: Set["Node"] = set()

    def connect_peer(self, peer: "Node") -> None:
        """Establishes bidirectional peer connection."""
        if isinstance(peer, Node) and peer is not self:
            self.peers.add(peer)
            peer.peers.add(self)

    def broadcast_transaction(self, tx: Transaction) -> int:
        """Broadcasts a transaction to all connected network peers."""
        if not isinstance(tx, Transaction):
            return 0

        accepted_count = 0
        if self.blockchain.add_transaction(tx):
            accepted_count += 1

        for peer in self.peers:
            if peer.blockchain.add_transaction(tx):
                accepted_count += 1
        return accepted_count

    def mine_and_broadcast(self, miner_address: str) -> Block:
        """Mines pending transactions locally and propagates the updated chain across connected peers."""
        new_block = self.blockchain.mine_pending_transactions(miner_address)
        visited: Set["Node"] = {self}
        queue = deque(self.peers)

        while queue:
            peer = queue.popleft()
            if peer in visited:
                continue
            visited.add(peer)
            if peer.resolve_conflicts([self.blockchain.chain]):
                for neighbor in peer.peers:
                    if neighbor not in visited:
                        queue.append(neighbor)

        return new_block

    def sync_with_peers(self) -> bool:
        """Pulls chains from all direct peers and adopts the longest valid chain."""
        return self.resolve_conflicts([peer.blockchain.chain for peer in self.peers])

    def _prune_pending_transactions(self) -> None:
        """Removes pending transactions that are already confirmed or lack funds on the new chain."""
        confirmed_hashes = {
            tx.compute_hash()
            for block in self.blockchain.chain
            for tx in block.transactions
        }
        remaining: List[Transaction] = []
        pending_spend: Dict[str, float] = {}

        for tx in self.blockchain.pending_transactions:
            if not isinstance(tx, Transaction) or not tx.is_valid():
                continue
            if tx.compute_hash() in confirmed_hashes:
                continue

            already_pending = pending_spend.get(tx.sender, 0.0)
            if self.blockchain.get_balance(tx.sender) - already_pending < tx.amount:
                continue

            remaining.append(tx)
            pending_spend[tx.sender] = round(already_pending + tx.amount, 8)

        self.blockchain.pending_transactions = remaining

    def resolve_conflicts(self, peer_chains: List[List[Block]]) -> bool:
        """
        Consensus Algorithm: Adopts the longest valid chain in the network.
        Returns True if the node's local chain was replaced.
        """
        if not isinstance(peer_chains, list):
            return False

        longest_chain: List[Block] = self.blockchain.chain
        max_length = len(self.blockchain.chain)

        for chain in peer_chains:
            if not isinstance(chain, list) or len(chain) <= max_length:
                continue
            if not all(isinstance(block, Block) for block in chain):
                continue

            candidate_blockchain = Blockchain(
                difficulty=self.blockchain.difficulty,
                mining_reward=self.blockchain.mining_reward,
            )
            candidate_blockchain.chain = chain
            if candidate_blockchain.is_chain_valid():
                max_length = len(chain)
                longest_chain = chain

        if longest_chain is not self.blockchain.chain:
            self.blockchain.chain = list(longest_chain)
            self._prune_pending_transactions()
            return True

        return False

    def __repr__(self) -> str:
        return f"<Node {self.node_id} (Blocks: {len(self.blockchain.chain)}, Peers: {len(self.peers)})>"

    def disconnect_peer(self, peer: "Node") -> None:
        """Removes a bidirectional peer connection (simulates a network partition)."""
        if not isinstance(peer, Node):
            return
        self.peers.discard(peer)
        peer.peers.discard(self)

    def peer_count(self) -> int:
        """Returns the number of active peer connections."""
        return len(self.peers)

    def get_peer_ids(self) -> List[str]:
        """Returns a sorted list of connected peer node IDs."""
        return sorted(peer.node_id for peer in self.peers)

    def get_status(self) -> Dict[str, Any]:
        """Returns a summary snapshot of this node's ledger and peer state."""
        return {
            "node_id": self.node_id,
            "chain_length": self.blockchain.get_chain_length(),
            "pending_count": self.blockchain.get_pending_count(),
            "peer_count": self.peer_count(),
            "latest_block_hash": self.blockchain.get_latest_block().hash,
        }
