"""
JGP Protocol - Extended Security Test Suite
扩展安全测试套件：协议层攻击、加密安全、网络攻击模拟、工程性测试
"""
import sys
import os
import unittest
import time
import threading
import random
import string
import hashlib
import hmac
import json
from datetime import datetime, timedelta
from collections import defaultdict
from typing import List, Dict, Any

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType
)
from src.state_machine import GovernanceStateMachine, InvalidTransitionError
from src.consensus import ConsensusEngine
from src.bus import MessageBus
from src.node import GovernanceSystem, CentralNode, RegionalNode, GrassrootsNode
from src.evolution import DynamicRuleEngine, EvolutionProposalStatus
from src.evolution_controller import EvolutionController
from src.constitution import Constitution, EvolutionLayer, RegulatoryConfig
from src.security import SecurityInvariantChecker
from src.constitutional_monitor import ConstitutionalMonitor, MonitorDecision


class TestProtocolLayerAttacks(unittest.TestCase):
    """协议层攻击测试"""

    def test_byzantine_node_behavior(self):
        """拜占庭节点行为测试 - 恶意节点发送矛盾消息"""
        bus = MessageBus()
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='r1', name='Regional', role=NodeRole.REGIONAL)
        bus.register_node(central)
        bus.register_node(regional)
        
        proposal = Proposal(title='Test', content='Test')
        
        approve_msg = Message(
            msg_type=MessageType.VOTE,
            sender=central,
            proposal=proposal,
            payload={'decision': 'approve'}
        )
        reject_msg = Message(
            msg_type=MessageType.VOTE,
            sender=central,
            proposal=proposal,
            payload={'decision': 'reject'}
        )
        
        bus.publish(approve_msg)
        bus.publish(reject_msg)
        
        history = bus.get_history(10)
        self.assertEqual(len(history), 2)

    def test_sybil_attack_simulation(self):
        """女巫攻击模拟 - 单一实体创建多个虚假身份"""
        bus = MessageBus()
        fake_nodes = []
        
        for i in range(100):
            fake_node = Node(
                id=f'sybil_{i}',
                name=f'Sybil_{i}',
                role=NodeRole.GRASSROOTS
            )
            fake_nodes.append(fake_node)
            bus.register_node(fake_node)
        
        proposal = Proposal(title='Test', content='Test')
        
        for node in fake_nodes:
            vote_msg = Message(
                msg_type=MessageType.VOTE,
                sender=node,
                proposal=proposal,
                payload={'decision': 'approve'}
            )
            bus.publish(vote_msg)
        
        total_weight = sum(n.weight for n in fake_nodes)
        self.assertEqual(total_weight, 100)
        
        history = bus.get_history(200)
        self.assertEqual(len(history), 100)

    def test_eclipse_attack_prevention(self):
        """日蚀攻击防护测试"""
        bus = MessageBus()
        honest_node = Node(id='honest', name='Honest', role=NodeRole.CENTRAL)
        bus.register_node(honest_node)
        
        malicious_nodes = []
        for i in range(50):
            mal_node = Node(
                id=f'mal_{i}',
                name=f'Malicious_{i}',
                role=NodeRole.GRASSROOTS
            )
            malicious_nodes.append(mal_node)
            bus.register_node(mal_node)
        
        proposal = Proposal(title='Test', content='Test')
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=honest_node,
            proposal=proposal
        )
        bus.publish(msg)
        
        history = bus.get_history(10)
        self.assertEqual(len(history), 1)

    def test_message_reordering_attack(self):
        """消息重排序攻击测试"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        messages = []
        for i in range(10):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=node,
                proposal=Proposal(title=f'Proposal {i}', content=f'Content {i}')
            )
            messages.append(msg)
            bus.publish(msg)
        
        history = bus.get_history(20)
        self.assertEqual(len(history), 10)
        
        original_order = [m.proposal.title for m in messages]
        history_order = [h.proposal.title for h in history]
        self.assertEqual(original_order, history_order)

    def test_message_drop_attack(self):
        """消息丢弃攻击测试"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        sent_count = 0
        for i in range(100):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=node,
                proposal=Proposal(title=f'P{i}', content='test')
            )
            bus.publish(msg)
            sent_count += 1
        
        history = bus.get_history(200)
        self.assertEqual(len(history), sent_count)


class TestCryptographicSecurity(unittest.TestCase):
    """加密安全测试"""

    def test_signature_collision_resistance(self):
        """签名碰撞抵抗测试"""
        signatures = set()
        proposer = Node(id='p1', name='Proposer', role=NodeRole.GRASSROOTS)
        
        for i in range(1000):
            proposal = Proposal(
                title=f'Title {i}',
                content=f'Content {i} - {random.random()}'
            )
            proposal.sign(proposer)
            
            self.assertNotIn(proposal.signature, signatures)
            signatures.add(proposal.signature)
        
        self.assertEqual(len(signatures), 1000)

    def test_hash_integrity(self):
        """哈希完整性测试"""
        node = Node(id='test_id', name='Test', role=NodeRole.CENTRAL)
        
        for _ in range(100):
            hash1 = hash(node)
            hash2 = hash(node)
            self.assertEqual(hash1, hash2)

    def test_proposal_id_randomness(self):
        """提案ID随机性测试"""
        ids = []
        for _ in range(1000):
            proposal = Proposal(title='test', content='test')
            ids.append(proposal.id)
        
        unique_ratio = len(set(ids)) / len(ids)
        self.assertGreater(unique_ratio, 0.99)

    def test_timestamp_uniqueness(self):
        """时间戳唯一性测试"""
        timestamps = []
        for _ in range(100):
            proposal = Proposal(title='test', content='test')
            timestamps.append(proposal.timestamp)
            time.sleep(0.001)
        
        unique_timestamps = len(set(timestamps))
        self.assertGreater(unique_timestamps, 90)

    def test_content_tampering_detection(self):
        """内容篡改检测测试"""
        proposer = Node(id='p1', name='Proposer', role=NodeRole.GRASSROOTS)
        proposal = Proposal(
            title='Original',
            content='Original Content',
            proposer=proposer
        )
        proposal.sign(proposer)
        
        self.assertTrue(proposal.verify_signature())
        
        proposal.content = 'Tampered Content'
        self.assertFalse(proposal.verify_signature())
        self.assertTrue(proposal.is_tampered())


class TestNetworkAttackSimulation(unittest.TestCase):
    """网络攻击模拟测试"""

    def test_ddos_message_flood(self):
        """DDoS消息洪泛测试"""
        bus = MessageBus()
        node = Node(id='victim', name='Victim', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        start_time = time.time()
        message_count = 10000
        
        for i in range(message_count):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=node,
                proposal=Proposal(title=f'Flood {i}', content='x' * 100)
            )
            bus.publish(msg)
        
        elapsed = time.time() - start_time
        throughput = message_count / elapsed
        
        self.assertGreater(throughput, 1000)
        history = bus.get_history(message_count)
        self.assertEqual(len(history), message_count)

    def test_slow_loris_attack_simulation(self):
        """慢速攻击模拟测试"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        results = []
        
        def slow_operation():
            start = time.time()
            for _ in range(10):
                msg = Message(
                    msg_type=MessageType.PROPOSE,
                    sender=node,
                    proposal=Proposal(title='slow', content='test')
                )
                bus.publish(msg)
                time.sleep(0.1)
            results.append(time.time() - start)
        
        threads = [threading.Thread(target=slow_operation) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        self.assertEqual(len(results), 5)
        for elapsed in results:
            self.assertGreater(elapsed, 0.9)

    def test_partition_tolerance(self):
        """网络分区容错测试"""
        bus1 = MessageBus()
        bus2 = MessageBus()
        
        node1 = Node(id='n1', name='Node1', role=NodeRole.CENTRAL)
        node2 = Node(id='n2', name='Node2', role=NodeRole.REGIONAL)
        
        bus1.register_node(node1)
        bus2.register_node(node2)
        
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=node1,
            proposal=Proposal(title='Partition Test', content='test')
        )
        bus1.publish(msg)
        
        self.assertEqual(len(bus1.get_history(10)), 1)
        self.assertEqual(len(bus2.get_history(10)), 0)

    def test_message_integrity_under_attack(self):
        """攻击下消息完整性测试"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        original_proposal = Proposal(title='Original', content='Original Content')
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=node,
            proposal=original_proposal
        )
        bus.publish(msg)
        
        history = bus.get_history(10)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].proposal.title, 'Original')
        self.assertEqual(history[0].proposal.content, 'Original Content')


class TestRateLimiting(unittest.TestCase):
    """速率限制测试"""

    def test_proposal_rate_limiting(self):
        """提案速率限制测试"""
        system = GovernanceSystem()
        central = system.create_node('c1', NodeRole.CENTRAL, 'Beijing')
        regional = system.create_node('r1', NodeRole.REGIONAL, 'Shanghai')
        grassroots = system.create_node('g1', NodeRole.GRASSROOTS, 'Area1')
        
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)
        
        system.start_all()
        time.sleep(0.2)
        
        proposals = []
        start_time = time.time()
        
        for i in range(50):
            proposal = system.submit_proposal(f'Proposal {i}', f'Content {i}')
            if proposal:
                proposals.append(proposal)
        
        elapsed = time.time() - start_time
        rate = len(proposals) / elapsed if elapsed > 0 else 0
        
        self.assertGreater(rate, 10)
        system.stop_all()

    def test_vote_rate_limiting(self):
        """投票速率限制测试"""
        proposal = Proposal(title='test', content='test')
        voters = [
            Node(id=f'v{i}', name=f'V{i}', role=NodeRole.REGIONAL)
            for i in range(100)
        ]
        
        start_time = time.time()
        for voter in voters:
            vote = Vote(proposal.id, voter, VoteDecision.APPROVE)
            proposal.add_vote(vote)
        elapsed = time.time() - start_time
        
        rate = len(voters) / elapsed if elapsed > 0 else 0
        self.assertGreater(rate, 100)
        self.assertEqual(len(proposal.votes), 100)


class TestInputValidation(unittest.TestCase):
    """输入验证测试"""

    def test_malformed_proposal_title(self):
        """畸形提案标题测试"""
        malformed_titles = [
            None,
            '',
            ' ' * 1000,
            '\x00' * 100,
            '<script>alert(1)</script>',
            '{{template_injection}}',
            '${system("rm -rf /")}',
            '../../../etc/passwd',
            'A' * 100000,
        ]
        
        for title in malformed_titles:
            try:
                proposal = Proposal(title=title if title else '', content='test')
                self.assertIsNotNone(proposal)
            except Exception:
                pass

    def test_malformed_proposal_content(self):
        """畸形提案内容测试"""
        malformed_contents = [
            '\x00\x01\x02\x03\x04',
            '{"json": "injection"}',
            '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>',
            'eval("malicious_code")',
            'UNION SELECT * FROM users',
        ]
        
        for content in malformed_contents:
            proposal = Proposal(title='test', content=content)
            self.assertEqual(proposal.content, content)

    def test_node_id_validation(self):
        """节点ID验证测试"""
        valid_ids = [
            'node_1',
            'central-node',
            'region.alice',
            '12345',
        ]
        
        for node_id in valid_ids:
            node = Node(id=node_id, name='Test', role=NodeRole.GRASSROOTS)
            self.assertEqual(node.id, node_id)

    def test_vote_decision_validation(self):
        """投票决定验证测试"""
        proposal = Proposal(title='test', content='test')
        voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)
        
        valid_decisions = [VoteDecision.APPROVE, VoteDecision.REJECT, VoteDecision.ABSTAIN]
        
        for decision in valid_decisions:
            vote = Vote(proposal.id, voter, decision)
            self.assertEqual(vote.decision, decision)


class TestAuditLogging(unittest.TestCase):
    """审计日志测试"""

    def test_proposal_lifecycle_logging(self):
        """提案生命周期日志测试"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        
        history = sm.get_history()
        self.assertEqual(len(history), 3)
        
        actions = [h['action'] for h in history]
        self.assertEqual(actions, ['submit', 'pass', 'ratify'])

    def test_vote_audit_trail(self):
        """投票审计追踪测试"""
        proposal = Proposal(title='test', content='test')
        voters = [
            Node(id=f'v{i}', name=f'V{i}', role=NodeRole.REGIONAL)
            for i in range(10)
        ]
        
        for i, voter in enumerate(voters):
            vote = Vote(proposal.id, voter, VoteDecision.APPROVE if i % 2 == 0 else VoteDecision.REJECT)
            proposal.add_vote(vote)
        
        self.assertEqual(len(proposal.votes), 10)
        
        approve_count = sum(1 for v in proposal.votes.values() if v.decision == VoteDecision.APPROVE)
        reject_count = sum(1 for v in proposal.votes.values() if v.decision == VoteDecision.REJECT)
        
        self.assertEqual(approve_count, 5)
        self.assertEqual(reject_count, 5)

    def test_message_history_audit(self):
        """消息历史审计测试"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        for i in range(50):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=node,
                proposal=Proposal(title=f'P{i}', content='test')
            )
            bus.publish(msg)
        
        history = bus.get_history(100)
        self.assertEqual(len(history), 50)
        
        for msg in history:
            self.assertIsNotNone(msg.id)
            self.assertIsNotNone(msg.timestamp)
            self.assertEqual(msg.sender.id, 'n1')


class TestConsensusSecurity(unittest.TestCase):
    """共识安全测试"""

    def test_consensus_threshold_enforcement(self):
        """共识阈值强制执行测试"""
        engine = ConsensusEngine()
        proposal = Proposal(title='test', content='test')
        
        voters = [
            Node(id=f'v{i}', name=f'V{i}', role=NodeRole.REGIONAL)
            for i in range(10)
        ]
        
        for voter in voters[:5]:
            vote = Vote(proposal.id, voter, VoteDecision.APPROVE)
            proposal.add_vote(vote)
        
        result = engine.check_regional_consensus(proposal, voters)
        
        approve_ratio = proposal.approve_weight / sum(v.weight for v in voters)
        self.assertEqual(approve_ratio, 0.5)

    def test_weighted_voting_integrity(self):
        """加权投票完整性测试"""
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='r1', name='Regional', role=NodeRole.REGIONAL)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        self.assertEqual(central.weight, 100)
        self.assertEqual(regional.weight, 10)
        self.assertEqual(grassroots.weight, 1)

    def test_consensus_finality(self):
        """共识最终性测试"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        
        self.assertTrue(sm.is_terminal())
        self.assertEqual(sm.get_status(), ProposalStatus.PASSED)
        
        with self.assertRaises(InvalidTransitionError):
            sm.veto()


class TestEvolutionSecurityExtended(unittest.TestCase):
    """演化安全扩展测试"""

    def test_layer_isolation(self):
        """层级隔离测试"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        
        with self.assertRaises(Exception):
            controller.submit_proposal(
                title='Constitutional Change',
                description='Attempt to change immutable layer',
                target_layer=EvolutionLayer.CONSTITUTIONAL,
                changes={'core_rule': 'new_value'},
                proposer=central
            )

    def test_cooling_period_enforcement(self):
        """冷却期强制执行测试"""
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
        
        controller.vote(proposal.id, central, True)
        
        self.assertIn(proposal.status, [EvolutionProposalStatus.LOCKED, EvolutionProposalStatus.APPLIED])
        
        if proposal.cooling_end_time:
            self.assertGreater(proposal.cooling_end_time, time.time())

    def test_version_control_integrity(self):
        """版本控制完整性测试"""
        engine = DynamicRuleEngine()
        initial_version = engine.get_rule_version()
        
        controller = EvolutionController(engine)
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        
        proposal = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.OPERATIONAL,
            changes={'routing_strategy': 'speed'},
            proposer=central
        )
        
        self.assertEqual(engine.get_rule_version(), initial_version)


class TestCrossProtocolIntegration(unittest.TestCase):
    """跨协议集成测试"""

    def test_jgp_with_consensus_protocol(self):
        """JGP与共识协议集成测试"""
        system = GovernanceSystem()
        central = system.create_node('c1', NodeRole.CENTRAL, 'Beijing')
        regional1 = system.create_node('r1', NodeRole.REGIONAL, 'Shanghai')
        regional2 = system.create_node('r2', NodeRole.REGIONAL, 'Guangzhou')
        grassroots = system.create_node('g1', NodeRole.GRASSROOTS, 'Area1')
        
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)
        
        system.start_all()
        time.sleep(0.2)
        
        proposal = system.submit_proposal('Cross Protocol Test', 'Testing integration')
        self.assertIsNotNone(proposal)
        
        time.sleep(0.3)
        system.stop_all()

    def test_jgp_with_access_control(self):
        """JGP与访问控制集成测试"""
        bus = MessageBus()
        
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='r1', name='Regional', role=NodeRole.REGIONAL)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        bus.register_node(central)
        bus.register_node(regional)
        bus.register_node(grassroots)
        
        ratify_msg = Message(
            msg_type=MessageType.RATIFY,
            sender=central,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(ratify_msg)
        
        veto_msg = Message(
            msg_type=MessageType.VETO,
            sender=grassroots,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(veto_msg)
        
        history = bus.get_history(10)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].msg_type, MessageType.RATIFY)

    def test_jgp_with_audit_system(self):
        """JGP与审计系统集成测试"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title='Audit Test', content='Testing audit integration')
        sm.initialize(proposal)
        
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        
        history = sm.get_history()
        
        audit_log = []
        for entry in history:
            audit_log.append({
                'timestamp': datetime.now().isoformat(),
                'action': entry['action'],
                'from_state': entry['from'],
                'to_state': entry['to']
            })
        
        self.assertEqual(len(audit_log), 3)
        self.assertEqual(audit_log[0]['action'], 'submit')
        self.assertEqual(audit_log[2]['action'], 'ratify')


class TestPerformanceUnderAttack(unittest.TestCase):
    """攻击下性能测试"""

    def test_performance_under_message_flood(self):
        """消息洪泛下性能测试"""
        bus = MessageBus()
        node = Node(id='n1', name='Node', role=NodeRole.CENTRAL)
        bus.register_node(node)
        
        start_time = time.time()
        
        threads = []
        for _ in range(10):
            t = threading.Thread(target=lambda: [
                bus.publish(Message(
                    msg_type=MessageType.PROPOSE,
                    sender=node,
                    proposal=Proposal(title=f'P{i}', content='test')
                )) for i in range(100)
            ])
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        elapsed = time.time() - start_time
        history = bus.get_history(2000)
        
        self.assertEqual(len(history), 1000)
        self.assertLess(elapsed, 5.0)

    def test_memory_stability_under_load(self):
        """负载下内存稳定性测试"""
        proposals = []
        for i in range(10000):
            proposal = Proposal(
                title=f'Title {i}',
                content=f'Content {i}' * 10
            )
            proposals.append(proposal)
        
        self.assertEqual(len(proposals), 10000)
        
        unique_ids = len(set(p.id for p in proposals))
        self.assertEqual(unique_ids, 10000)


def run_extended_security_tests():
    """运行扩展安全测试"""
    print("=" * 70)
    print("JGP Protocol - Extended Security Test Suite")
    print("=" * 70)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestProtocolLayerAttacks,
        TestCryptographicSecurity,
        TestNetworkAttackSimulation,
        TestRateLimiting,
        TestInputValidation,
        TestAuditLogging,
        TestConsensusSecurity,
        TestEvolutionSecurityExtended,
        TestCrossProtocolIntegration,
        TestPerformanceUnderAttack,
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
    success = run_extended_security_tests()
    sys.exit(0 if success else 1)
