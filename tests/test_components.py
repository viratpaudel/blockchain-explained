import math
import unittest

from src.block import Block, compute_merkle_root
from src.blockchain import Blockchain
from src.node import Node
from src.transaction import Transaction
from src.wallet import Wallet


class TestTransactionAndWallet(unittest.TestCase):
    def test_transaction_rejects_invalid_amounts_and_blank_keys(self):
        for bad_amount in (True, float("inf"), float("nan"), -5.0, 0.0, "not-a-number"):
            tx = Transaction("Alice", "Bob", bad_amount, signature="sig")
            self.assertFalse(tx.is_valid())

        coinbase_inf = Transaction("COINBASE", "Alice", float("inf"))
        self.assertFalse(coinbase_inf.is_valid())

        coinbase_blank_recipient = Transaction("COINBASE", "   ", 50.0)
        self.assertFalse(coinbase_blank_recipient.is_valid())

        valid_tx = Transaction("Alice", "Bob", 12.5)
        with self.assertRaises(ValueError):
            valid_tx.sign("   ")

    def test_transaction_formatting_handles_missing_parties(self):
        tx = Transaction(None, None, 10.0)
        self.assertIn("SETU", repr(tx))
        self.assertIn("[unsigned]", tx.to_summary())

    def test_wallet_validates_initialization_and_outbound_transactions(self):
        with self.assertRaises(ValueError):
            Wallet("   ")
        with self.assertRaises(ValueError):
            Wallet("Alice", private_key="")

        wallet = Wallet("Alice", private_key="deterministic-key")
        self.assertEqual(wallet.name, "Alice")

        for bad_recipient in ("", "   ", None):
            with self.assertRaises(ValueError):
                wallet.create_transaction(bad_recipient, 10.0)

        for bad_amount in (0, -1, True, math.inf, math.nan):
            with self.assertRaises(ValueError):
                wallet.create_transaction("0x1234", bad_amount)


class TestBlockAndBlockchainGuards(unittest.TestCase):
    def test_block_preserves_explicit_empty_merkle_root_and_guards_difficulty(self):
        tx = Transaction("COINBASE", "Miner", 50.0, timestamp=1.0)
        tampered = Block(index=1, transactions=[tx], previous_hash="0" * 64, merkle_root="")
        self.assertEqual(tampered.merkle_root, "")
        self.assertFalse(tampered.has_valid_transactions())

        self.assertEqual(
            compute_merkle_root([]),
            Block(index=0, transactions=[], previous_hash="0" * 64).merkle_root,
        )

        block = Block(index=1, transactions=[tx], previous_hash="0" * 64)
        for bad_diff in (-1, True, "2"):
            with self.assertRaises(ValueError):
                block.mine_block(bad_diff)

    def test_blockchain_validates_indices_types_and_extra_coinbase(self):
        chain = Blockchain(difficulty=1, mining_reward=50.0)
        chain.mine_pending_transactions("  Miner1  ")
        self.assertEqual(chain.get_balance("Miner1"), 50.0)
        self.assertEqual(chain.get_balance(""), 0.0)

        self.assertIsNone(chain.get_block_by_index(True))
        self.assertIsNone(chain.get_block_by_index(-1))
        self.assertFalse(chain.add_transaction(None))

        # Tamper block index while keeping hashes valid for that tampered index
        block1 = chain.get_block_by_index(1)
        block1.index = 99
        block1.mine_block(1)
        self.assertFalse(chain.is_chain_valid())

        # Multiple coinbase rewards in one block must fail validation
        fresh = Blockchain(difficulty=1, mining_reward=50.0)
        tx_a = Transaction("COINBASE", "Attacker", 50.0, timestamp=10.0)
        tx_b = Transaction("COINBASE", "Attacker", 50.0, timestamp=11.0)
        forged_block = Block(
            index=1,
            transactions=[tx_a, tx_b],
            previous_hash=fresh.get_latest_block().hash,
        )
        forged_block.mine_block(1)
        fresh.chain.append(forged_block)
        self.assertFalse(fresh.is_chain_valid())


class TestNodeGuardsAndMempoolPruning(unittest.TestCase):
    def test_node_rejects_invalid_peers_and_malformed_chains(self):
        with self.assertRaises(ValueError):
            Node("   ")

        node = Node("Node1", difficulty=1)
        node.connect_peer(node)
        node.connect_peer(None)
        node.disconnect_peer("not-a-node")
        self.assertEqual(node.peer_count(), 0)
        self.assertEqual(node.broadcast_transaction(None), 0)
        self.assertFalse(node.resolve_conflicts("not-a-list"))
        self.assertFalse(node.resolve_conflicts([["not-a-block"]]))

    def test_node_prunes_confirmed_pending_transactions_after_sync(self):
        node_a = Node("NodeA", difficulty=1)
        node_b = Node("NodeB", difficulty=1)
        node_a.connect_peer(node_b)

        wallet_alice = Wallet("Alice")
        wallet_bob = Wallet("Bob")

        # Give Alice an initial mining reward and propagate block #1
        node_a.mine_and_broadcast(wallet_alice.address)

        # Broadcast Alice -> Bob transaction to both nodes' mempools
        tx = wallet_alice.create_transaction(wallet_bob.address, 20.0)
        accepted = node_a.broadcast_transaction(tx)
        self.assertEqual(accepted, 2)
        self.assertEqual(node_b.blockchain.get_pending_count(), 1)

        # Node A mines block #2 and syncs with Node B; Node B must prune the mined tx
        node_a.mine_and_broadcast("MinerA")
        self.assertEqual(node_b.blockchain.get_pending_count(), 0)
        self.assertEqual(node_b.blockchain.get_balance(wallet_bob.address), 20.0)


if __name__ == "__main__":
    unittest.main()
