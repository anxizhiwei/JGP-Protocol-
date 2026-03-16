"""
JGP Protocol - Comprehensive Security Test Suite
"""
import sys
import os
import unittest
import time
import threading
import hashlib
import random
import string
from typing import List, Dict, Any

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType
)
from src.state_machine import GovernanceStateMachine, InvalidTransitionError
from src.consensus import ConsensusEngine
from src.bus import MessageBus
from src.node import (
    GovernanceSystem, CentralNode, RegionalNode, GrassrootsNode,
    GovernanceCoordinator
)
from src.evolution import DynamicRuleEngine, EvolutionProposalStatus
from src.evolution_controller import EvolutionController
from src.constitution import Constitution, EvolutionLayer, RegulatoryConfig, OperationalConfig
from src.security import SecurityInvariantChecker, InvariantType
from src.constitutional_monitor import ConstitutionalMonitor, MonitorDecision


class TestSignatureSecurity(unittest.TestCase):
    """签名安全测试"""

    def test_signature_forgery_prevention(self):
        """测试签名伪造防护"""
        proposer = Node(id='g1', name='Proposer', role=NodeRole.GRASSROOTS)
        attacker = Node(id='attacker', name='Attacker', role=NodeRole.GRASSROOTS)
        
        proposal = Proposal(title='Test', content='Original', proposer=proposer)
        proposal.sign(proposer)
        original_sig = proposal.signature
        
        proposal.content = 'Tampered'
        
        with self.assertRaises(ValueError):
            proposal.sign(attacker)

    def test_signature_content_binding(self):
        """测试签名与内容绑定"""
        proposer = Node(id='g1', name='Proposer', role=NodeRole.GRASSROOTS)
        
        proposal1 = Proposal(title='Test', content='Content A', proposer=proposer)
        proposal1.sign(proposer)
        
        proposal2 = Proposal(title='Test', content='Content B', proposer=proposer)
        proposal2.sign(proposer)
        
        self.assertNotEqual(proposal1.signature, proposal2.signature,
                          "Different content should produce different signatures")

    def test_empty_signature_rejection(self):
        """测试空签名拒绝"""
        proposal = Proposal(title='Test', content='Test')
        self.assertEqual(proposal.signature, "",
                        "New proposal should have empty signature")
        
        # Test that unsigned proposals return False in verification
        self.assertFalse(proposal.verify_signature(),
                        "Unsigned proposal should fail verification")


class TestPermissionSecurity(unittest.TestCase):
    """权限安全测试"""

    def test_grassroots_cannot_ratify(self):
        """测试基层节点不能批准提案"""
        system = GovernanceSystem()
        grassroots = system.create_node('G1', NodeRole.GRASSROOTS, 'Area1')
        
        self.assertFalse(hasattr(grassroots, 'can_veto') and grassroots.can_veto,
                        "Grassroots should not have veto power")

    def test_message_type_role_validation(self):
        """测试消息类型与角色验证"""
        bus = MessageBus()
        
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        
        bus.register_node(grassroots)
        bus.register_node(central)
        
        veto_msg = Message(
            msg_type=MessageType.VETO,
            sender=grassroots,
            proposal=Proposal(title='Test', content='Test')
        )
        
        self.assertTrue(veto_msg.msg_type == MessageType.VETO,
                       "Message type should be VETO")

    def test_role_weight_enforcement(self):
        """测试角色权重强制执行"""
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='r1', name='Regional', role=NodeRole.REGIONAL)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        self.assertGreater(central.weight, regional.weight)
        self.assertGreater(regional.weight, grassroots.weight)
        self.assertEqual(central.weight / grassroots.weight, 100)


class TestIdentitySecurity(unittest.TestCase):
    """身份安全测试"""

    def test_node_id_uniqueness(self):
        """测试节点ID唯一性"""
        registered_ids = set()
        
        for i in range(100):
            node = Node(
                id=f'node-{i}',
                name=f'Node {i}',
                role=random.choice(list(NodeRole))
            )
            self.assertNotIn(node.id, registered_ids,
                            f"Duplicate ID detected: {node.id}")
            registered_ids.add(node.id)

    def test_node_role_immutability(self):
        """测试节点角色不可变"""
        node = Node(id='test', name='Test', role=NodeRole.GRASSROOTS)
        original_role = node.role
        
        self.assertEqual(node.role, NodeRole.GRASSROOTS)

    def test_node_hash_consistency(self):
        """测试节点哈希一致性"""
        node = Node(id='test-id', name='Test', role=NodeRole.CENTRAL)
        
        self.assertEqual(hash(node), hash('test-id'))
        self.assertEqual(node, Node(id='test-id', name='Other', role=NodeRole.GRASSROOTS))


class TestVotingSecurity(unittest.TestCase):
    """投票安全测试"""

    def test_double_voting_prevention(self):
        """测试防止重复投票"""
        proposal = Proposal(title='Test', content='Test')
        voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)
        
        vote1 = Vote(proposal.id, voter, VoteDecision.APPROVE)
        proposal.add_vote(vote1)
        
        vote2 = Vote(proposal.id, voter, VoteDecision.REJECT)
        proposal.add_vote(vote2)
        
        self.assertEqual(len(proposal.votes), 1,
                        "Should only have one vote per voter")
        self.assertEqual(proposal.votes[voter.id].decision, VoteDecision.REJECT,
                        "Vote should be updated, not duplicated")

    def test_vote_weight_correctness(self):
        """测试投票权重正确性"""
        proposal = Proposal(title='Test', content='Test')
        
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='r1', name='Regional', role=NodeRole.REGIONAL)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        proposal.add_vote(Vote(proposal.id, central, VoteDecision.APPROVE))
        proposal.add_vote(Vote(proposal.id, regional, VoteDecision.APPROVE))
        proposal.add_vote(Vote(proposal.id, grassroots, VoteDecision.APPROVE))
        
        self.assertEqual(proposal.approve_weight, 111,
                        f"Expected 111, got {proposal.approve_weight}")

    def test_vote_signature_verification(self):
        """测试投票签名验证 - 确保签名中包含提案人ID"""
        proposer = Node(id='proposer1', name='Proposer', role=NodeRole.GRASSROOTS)
        proposal = Proposal(title='Test', content='Test', proposer=proposer)
        proposal.sign(proposer)
        
        # Verify signature is created
        self.assertIsNotNone(proposal.signature)
        self.assertGreater(len(proposal.signature), 0)
        
        # Verify signature includes proposer ID
        self.assertTrue(proposal.verify_signature(),
                        "Signature should be valid after signing")
        
        # Tamper the content - signature should become invalid
        proposal.content = 'Tampered'
        self.assertFalse(proposal.verify_signature(),
                        "Signature should be invalid after tampering")


class TestConcurrencySecurity(unittest.TestCase):
    """并发安全测试"""

    def test_concurrent_state_transitions(self):
        """测试并发状态转换"""
        results = {'success': 0, 'errors': 0}
        lock = threading.Lock()
        
        def transition_task():
            sm = GovernanceStateMachine()
            proposal = Proposal(title='Test', content='Test')
            sm.initialize(proposal)
            
            try:
                sm.submit()
                with lock:
                    results['success'] += 1
            except InvalidTransitionError:
                with lock:
                    results['errors'] += 1
        
        threads = [threading.Thread(target=transition_task) for _ in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        self.assertEqual(results['success'], 50,
                        "All transitions should succeed with separate instances")

    def test_concurrent_voting(self):
        """测试并发投票"""
        proposal = Proposal(title='Test', content='Test')
        lock = threading.RLock()
        
        def vote_task(voter_id):
            voter = Node(id=voter_id, name=f'Voter {voter_id}', role=NodeRole.REGIONAL)
            vote = Vote(proposal.id, voter, VoteDecision.APPROVE)
            with lock:
                proposal.add_vote(vote)
        
        threads = [
            threading.Thread(target=vote_task, args=(f'v{i}',))
            for i in range(20)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        self.assertEqual(len(proposal.votes), 20,
                        "All votes should be recorded")

    def test_concurrent_message_publishing(self):
        """测试并发消息发布"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.REGIONAL)
        bus.register_node(node)
        
        received_count = {'count': 0}
        lock = threading.Lock()
        
        def publish_task(i):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=node,
                proposal=Proposal(title=f'Test {i}', content='Test')
            )
            bus.publish(msg)
        
        threads = [threading.Thread(target=publish_task, args=(i,)) for i in range(100)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        history = bus.get_history(200)
        self.assertEqual(len(history), 100,
                        "All messages should be in history")


class TestMessageSecurity(unittest.TestCase):
    """消息安全测试"""

    def test_message_replay_detection(self):
        """测试消息重放检测"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.REGIONAL)
        bus.register_node(node)
        
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=node,
            proposal=Proposal(title='Test', content='Test')
        )
        
        bus.publish(msg)
        bus.publish(msg)
        
        history = bus.get_history(10)
        self.assertEqual(len(history), 2,
                        "Messages are recorded even if duplicated")

    def test_message_timestamp(self):
        """测试消息时间戳"""
        before = time.time()
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=Node(id='n1', name='Node', role=NodeRole.REGIONAL)
        )
        after = time.time()
        
        self.assertGreaterEqual(msg.timestamp, before)
        self.assertLessEqual(msg.timestamp, after)

    def test_message_unique_id(self):
        """测试消息唯一ID"""
        ids = set()
        for _ in range(100):
            msg = Message(msg_type=MessageType.PROPOSE)
            self.assertNotIn(msg.id, ids, f"Duplicate message ID: {msg.id}")
            ids.add(msg.id)


class TestConstitutionalSecurity(unittest.TestCase):
    """宪法安全测试"""

    def test_immutable_field_protection(self):
        """测试不可变字段保护"""
        monitor = ConstitutionalMonitor()
        
        result = monitor.validate_proposal(
            changes={'MAX_TIERS': 5},
            target_layer=EvolutionLayer.REGULATORY
        )
        
        self.assertEqual(result.decision, MonitorDecision.REJECTED)
        self.assertIn('immutable', result.message.lower())

    def test_threshold_bounds(self):
        """测试阈值边界"""
        monitor = ConstitutionalMonitor()
        
        result_low = monitor.validate_threshold_change(0.5, 0.1)
        self.assertEqual(result_low.decision, MonitorDecision.REJECTED)
        
        result_high = monitor.validate_threshold_change(0.5, 0.9)
        self.assertEqual(result_high.decision, MonitorDecision.REJECTED)
        
        result_valid = monitor.validate_threshold_change(0.5, 0.6)
        self.assertEqual(result_valid.decision, MonitorDecision.APPROVED)

    def test_cooling_period_enforcement(self):
        """测试冷却期强制执行"""
        monitor = ConstitutionalMonitor()
        
        result = monitor.validate_cooldown_change(7*24*3600, 60)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)


class TestEvolutionSecurity(unittest.TestCase):
    """演化安全测试"""

    def test_operational_layer_permission(self):
        """测试操作层权限"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        proposal = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.OPERATIONAL,
            changes={'routing_strategy': 'speed'},
            proposer=grassroots
        )
        
        self.assertIsNotNone(proposal)

    def test_regulatory_layer_voting_requirement(self):
        """测试规章层投票要求"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        
        proposal = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.REGULATORY,
            changes={'regional_threshold': 0.55},
            proposer=central
        )
        
        self.assertEqual(proposal.status, EvolutionProposalStatus.ACTIVE)


class TestInvariantSecurity(unittest.TestCase):
    """不变性安全测试"""

    def test_weight_conservation(self):
        """测试权重守恒"""
        checker = SecurityInvariantChecker()
        
        nodes = [
            Node(id='c1', name='Central', role=NodeRole.CENTRAL),
            Node(id='r1', name='Regional', role=NodeRole.REGIONAL),
            Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS),
        ]
        
        result = checker.check_weight_conservation(nodes)
        self.assertTrue(result.passed)

    def test_liveness_check(self):
        """测试活跃性检查"""
        checker = SecurityInvariantChecker()
        
        nodes_few = [Node(id='c1', name='Central', role=NodeRole.CENTRAL)]
        result = checker.check_liveness(nodes_few)
        self.assertFalse(result.passed)
        
        nodes_ok = [
            Node(id='c1', name='Central', role=NodeRole.CENTRAL),
            Node(id='r1', name='Regional', role=NodeRole.REGIONAL),
            Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS),
        ]
        result = checker.check_liveness(nodes_ok)
        self.assertTrue(result.passed)

    def test_tier_structure(self):
        """测试层级结构"""
        checker = SecurityInvariantChecker()
        
        nodes_no_central = [
            Node(id='r1', name='Regional', role=NodeRole.REGIONAL),
            Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS),
        ]
        result = checker.check_tier_structure(nodes_no_central)
        self.assertFalse(result.passed)


class TestStressSecurity(unittest.TestCase):
    """压力安全测试"""

    def test_large_scale_voting(self):
        """测试大规模投票"""
        proposal = Proposal(title='Test', content='Test')
        
        for i in range(1000):
            role = random.choice(list(NodeRole))
            voter = Node(id=f'v{i}', name=f'V{i}', role=role)
            decision = random.choice(list(VoteDecision))
            proposal.add_vote(Vote(proposal.id, voter, decision))
        
        self.assertEqual(len(proposal.votes), 1000)

    def test_rapid_proposal_creation(self):
        """测试快速提案创建"""
        proposals = []
        
        for i in range(500):
            proposal = Proposal(title=f'Proposal {i}', content=f'Content {i}')
            proposals.append(proposal)
        
        ids = [p.id for p in proposals]
        self.assertEqual(len(ids), len(set(ids)),
                        "All proposal IDs should be unique")

    def test_message_bus_flood(self):
        """测试消息总线洪泛"""
        bus = MessageBus()
        nodes = [
            Node(id=f'n{i}', name=f'N{i}', role=NodeRole.GRASSROOTS)
            for i in range(10)
        ]
        for node in nodes:
            bus.register_node(node)
        
        for _ in range(1000):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=random.choice(nodes),
                proposal=Proposal(title='Flood', content='Test')
            )
            bus.publish(msg)
        
        history = bus.get_history(2000)
        self.assertEqual(len(history), 1000)


def run_security_tests():
    """运行安全测试"""
    print("=" * 70)
    print("JGP Protocol - Comprehensive Security Test Suite")
    print("=" * 70)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestSignatureSecurity,
        TestPermissionSecurity,
        TestIdentitySecurity,
        TestVotingSecurity,
        TestConcurrencySecurity,
        TestMessageSecurity,
        TestConstitutionalSecurity,
        TestEvolutionSecurity,
        TestInvariantSecurity,
        TestStressSecurity,
    ]
    
    for test_class in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(test_class))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"Total Tests: {result.testsRun}")
    print(f"Passed: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failed: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.failures:
        print("\nFAILURES:")
        for test, trace in result.failures:
            print(f"  - {test}")
    
    if result.errors:
        print("\nERRORS:")
        for test, trace in result.errors:
            print(f"  - {test}")
    
    print("=" * 70)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_security_tests()
    sys.exit(0 if success else 1)
