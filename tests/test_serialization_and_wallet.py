import unittest

from src import Block, Blockchain, Transaction, Wallet


class TestSerializationAndWalletMessaging(unittest.TestCase):
    def test_transaction_and_block_from_dict_round_trip(self):
        tx = Transaction("Alice", "Bob", 12.5, timestamp=1234.0)
        tx.sign("alice-secret")
        reconstructed_tx = Transaction.from_dict({**tx.to_dict(), "signature": tx.signature})
        self.assertEqual(reconstructed_tx.compute_hash(), tx.compute_hash())
        self.assertEqual(reconstructed_tx.signature, tx.signature)

        block = Block(index=1, transactions=[tx], previous_hash="0" * 64, timestamp=2000.0)
        block.mine_block(1)
        reconstructed_block = Block.from_dict(block.to_dict())
        self.assertEqual(reconstructed_block.hash, block.hash)
        self.assertEqual(reconstructed_block.merkle_root, block.merkle_root)
        self.assertEqual(reconstructed_block.transaction_count(), 1)

        with self.assertRaises(ValueError):
            Transaction.from_dict("not-a-dict")
        with self.assertRaises(ValueError):
            Transaction.from_dict({"sender": "Alice"})
        with self.assertRaises(ValueError):
            Block.from_dict("not-a-dict")
        with self.assertRaises(ValueError):
            Block.from_dict({"index": 0, "previous_hash": "0" * 64, "transactions": "bad"})

    def test_blockchain_serialization_and_pending_lookup(self):
        chain = Blockchain(difficulty=1, mining_reward=50.0)
        chain.mine_pending_transactions("Alice")

        tx = Transaction("Alice", "Bob", 15.0, timestamp=3000.0)
        tx.sign("alice-key")
        self.assertTrue(chain.add_transaction(tx))

        self.assertEqual(len(chain.get_pending_transactions_for("Alice")), 1)
        self.assertEqual(len(chain.get_pending_transactions_for("Bob")), 1)
        self.assertEqual(chain.get_pending_transactions_for("Charlie"), [])
        self.assertEqual(chain.get_pending_transactions_for("   "), [])

        exported = chain.to_dict()
        restored = Blockchain.from_dict(exported)
        self.assertEqual(restored.get_chain_length(), 2)
        self.assertEqual(restored.get_pending_count(), 1)
        self.assertTrue(restored.is_chain_valid())
        self.assertEqual(restored.get_balance("Alice"), 50.0)

        with self.assertRaises(ValueError):
            Blockchain.from_dict({"chain": []})

    def test_wallet_message_signing_and_verification(self):
        alice = Wallet("Alice")
        bob = Wallet("Bob")

        signature = alice.sign_message("Authorize login #42")
        self.assertTrue(alice.verify_message("Authorize login #42", signature))
        self.assertFalse(alice.verify_message("Authorize login #43", signature))
        self.assertFalse(bob.verify_message("Authorize login #42", signature))
        self.assertFalse(alice.verify_message("", signature))
        self.assertFalse(alice.verify_message("Authorize login #42", ""))

        with self.assertRaises(ValueError):
            alice.sign_message("")


if __name__ == "__main__":
    unittest.main()
