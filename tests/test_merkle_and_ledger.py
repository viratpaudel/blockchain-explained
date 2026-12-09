import unittest

from src import (
    Block,
    Blockchain,
    Node,
    Transaction,
    compute_merkle_proof,
    compute_merkle_root,
    verify_merkle_proof,
)


class TestMerkleProofs(unittest.TestCase):
    def test_merkle_proof_generation_and_verification_for_even_and_odd_blocks(self):
        txs = [
            Transaction("Alice", "Bob", float(i + 1), timestamp=100.0 + i, signature=f"sig{i}")
            for i in range(3)  # Odd count triggers sibling duplication
        ]
        block = Block(index=1, transactions=txs, previous_hash="0" * 64)

        for tx in txs:
            proof = block.get_merkle_proof(tx)
            self.assertIsNotNone(proof)
            self.assertTrue(verify_merkle_proof(tx.compute_hash(), proof, block.merkle_root))

        # Single-transaction block produces an empty proof path equal to root
        single_block = Block(index=1, transactions=[txs[0]], previous_hash="0" * 64)
        single_proof = single_block.get_merkle_proof(txs[0])
        self.assertEqual(single_proof, [])
        self.assertTrue(verify_merkle_proof(txs[0].compute_hash(), single_proof, single_block.merkle_root))

        # Missing or tampered inputs must fail verification
        other_tx = Transaction("Dan", "Eve", 5.0, timestamp=200.0, signature="other")
        self.assertIsNone(compute_merkle_proof(txs, other_tx))
        self.assertFalse(verify_merkle_proof(other_tx.compute_hash(), block.get_merkle_proof(txs[0]), block.merkle_root))
        self.assertFalse(verify_merkle_proof(txs[0].compute_hash(), [{"position": "invalid", "hash": "abc"}], block.merkle_root))
        self.assertFalse(verify_merkle_proof("", [], compute_merkle_root(txs)))


class TestTransactionGuardsAndLedgerIntegrity(unittest.TestCase):
    def test_transaction_timestamp_guards_and_signature_verification(self):
        for bad_ts in (True, -1.0, float("nan"), float("inf"), "not-a-timestamp"):
            tx = Transaction("Alice", "Bob", 5.0, timestamp=bad_ts, signature="sig")
            self.assertFalse(tx.is_valid())

        tx = Transaction("Alice", "Bob", 5.0, timestamp=1000.0)
        self.assertFalse(tx.verify_signature("alice-key"))
        tx.sign("alice-key")
        self.assertTrue(tx.verify_signature("alice-key"))
        self.assertFalse(tx.verify_signature("wrong-key"))
        self.assertFalse(tx.verify_signature("   "))

    def test_floating_point_exact_spend_and_transaction_history(self):
        chain = Blockchain(difficulty=1, mining_reward=0.3)
        chain.mine_pending_transactions("Alice")

        tx1 = Transaction("Alice", "Bob", 0.1, timestamp=10.0)
        tx1.sign("alice-key")
        tx2 = Transaction("Alice", "Charlie", 0.2, timestamp=11.0)
        tx2.sign("alice-key")

        self.assertTrue(chain.add_transaction(tx1))
        self.assertTrue(chain.add_transaction(tx2))
        chain.mine_pending_transactions("Miner")

        self.assertEqual(chain.get_balance("Alice"), 0.0)
        self.assertEqual(chain.get_balance("Bob"), 0.1)
        self.assertEqual(chain.get_balance("Charlie"), 0.2)
        self.assertEqual(len(chain.get_transaction_history("Alice")), 3)
        self.assertEqual(chain.get_transaction_history("   "), [])

    def test_chain_validation_rejects_replay_overspend_and_coinbase_inflation(self):
        # 1. Replay attack across blocks
        replay_chain = Blockchain(difficulty=1, mining_reward=50.0)
        replay_chain.mine_pending_transactions("Alice")
        tx = Transaction("Alice", "Bob", 10.0, timestamp=50.0)
        tx.sign("alice-key")
        self.assertTrue(replay_chain.add_transaction(tx))
        replay_chain.mine_pending_transactions("Miner1")
        self.assertTrue(replay_chain.is_chain_valid())

        forged_replay_block = Block(
            index=3,
            transactions=[Transaction("COINBASE", "Miner2", 50.0, timestamp=51.0), tx],
            previous_hash=replay_chain.get_latest_block().hash,
        )
        forged_replay_block.mine_block(1)
        replay_chain.chain.append(forged_replay_block)
        self.assertFalse(replay_chain.is_chain_valid())

        # 2. Coinbase reward inflation
        inflated_chain = Blockchain(difficulty=1, mining_reward=50.0)
        inflated_block = Block(
            index=1,
            transactions=[Transaction("COINBASE", "Attacker", 500.0, timestamp=52.0)],
            previous_hash=inflated_chain.get_latest_block().hash,
        )
        inflated_block.mine_block(1)
        inflated_chain.chain.append(inflated_block)
        self.assertFalse(inflated_chain.is_chain_valid())

        # 3. Overspending inside a forged block
        overspend_chain = Blockchain(difficulty=1, mining_reward=50.0)
        bad_spend = Transaction("EmptyAccount", "Attacker", 25.0, timestamp=53.0)
        bad_spend.sign("attacker-key")
        overspend_block = Block(
            index=1,
            transactions=[Transaction("COINBASE", "Miner", 50.0, timestamp=54.0), bad_spend],
            previous_hash=overspend_chain.get_latest_block().hash,
        )
        overspend_block.mine_block(1)
        overspend_chain.chain.append(overspend_block)
        self.assertFalse(overspend_chain.is_chain_valid())


class TestMultiHopNodeSync(unittest.TestCase):
    def test_multi_hop_gossip_and_pull_sync(self):
        node_a = Node("NodeA", difficulty=1)
        node_b = Node("NodeB", difficulty=1)
        node_c = Node("NodeC", difficulty=1)
        node_a.connect_peer(node_b)
        node_b.connect_peer(node_c)

        # Mining on A propagates through B to C in a 2-hop topology
        node_a.mine_and_broadcast("MinerA")
        self.assertEqual(node_c.blockchain.get_chain_length(), 2)
        self.assertEqual(node_c.blockchain.get_latest_block().hash, node_a.blockchain.get_latest_block().hash)

        # A late-joining node D pulls the longest valid chain via sync_with_peers
        node_d = Node("NodeD", difficulty=1)
        node_d.connect_peer(node_c)
        self.assertTrue(node_d.sync_with_peers())
        self.assertEqual(node_d.blockchain.get_chain_length(), 2)
        self.assertFalse(node_d.sync_with_peers())


if __name__ == "__main__":
    unittest.main()
