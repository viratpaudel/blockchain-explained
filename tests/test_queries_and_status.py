import unittest

from src import Blockchain, Node, Transaction


class TestQueriesAndNodeStatus(unittest.TestCase):
    def test_block_and_blockchain_transaction_lookup_and_supply(self):
        chain = Blockchain(difficulty=1, mining_reward=50.0)
        self.assertEqual(chain.get_total_supply(), 50.0)

        chain.mine_pending_transactions("Alice")
        self.assertEqual(chain.get_total_supply(), 100.0)

        tx = Transaction("Alice", "Bob", 12.5, timestamp=4000.0)
        tx.sign("alice-key")
        self.assertTrue(chain.add_transaction(tx))
        mined_block = chain.mine_pending_transactions("Charlie")

        tx_hash = tx.compute_hash()
        self.assertTrue(mined_block.contains_transaction(tx_hash))
        self.assertIs(mined_block.get_transaction(tx_hash), tx)
        self.assertFalse(mined_block.contains_transaction(""))
        self.assertIsNone(mined_block.get_transaction("nonexistent"))

        self.assertIs(chain.get_transaction_by_hash(tx_hash), tx)
        self.assertIsNone(chain.get_transaction_by_hash(""))
        self.assertIsNone(chain.get_transaction_by_hash("missing-hash"))
        self.assertEqual(chain.get_total_supply(), 150.0)

    def test_block_hash_lookup_and_unique_addresses(self):
        chain = Blockchain(difficulty=1, mining_reward=50.0)
        genesis = chain.get_block_by_index(0)
        self.assertIs(chain.get_block_by_hash(genesis.hash), genesis)
        self.assertIsNone(chain.get_block_by_hash(""))
        self.assertIsNone(chain.get_block_by_hash("nonexistent-block-hash"))
        self.assertEqual(chain.get_unique_addresses(), {"Satoshi"})

        chain.mine_pending_transactions("Alice")
        tx = Transaction("Alice", "Bob", 10.0, timestamp=5000.0)
        tx.sign("alice-key")
        self.assertTrue(chain.add_transaction(tx))
        mined = chain.mine_pending_transactions("Charlie")

        self.assertIs(chain.get_block_by_hash(mined.hash), mined)
        self.assertEqual(
            chain.get_unique_addresses(),
            {"Satoshi", "Alice", "Bob", "Charlie"},
        )

    def test_node_peer_ids_and_status_snapshot(self):
        node_a = Node("Alpha", difficulty=1)
        node_b = Node("Beta", difficulty=1)
        node_c = Node("Gamma", difficulty=1)

        node_a.connect_peer(node_c)
        node_a.connect_peer(node_b)

        self.assertEqual(node_a.get_peer_ids(), ["Beta", "Gamma"])
        status = node_a.get_status()
        self.assertEqual(status["node_id"], "Alpha")
        self.assertEqual(status["chain_length"], 1)
        self.assertEqual(status["pending_count"], 0)
        self.assertEqual(status["peer_count"], 2)
        self.assertEqual(status["latest_block_hash"], node_a.blockchain.get_latest_block().hash)


if __name__ == "__main__":
    unittest.main()
