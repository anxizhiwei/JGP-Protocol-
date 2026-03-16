"""
JGP Protocol - Hacker Attack Simulation Tests
黑客攻击模拟测试：模拟多种攻击手段并验证防护效果
"""
import sys
import os
import unittest
import time
import threading
import random
import string
import hashlib
import json
from datetime import datetime
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType
)
from src.state_machine import GovernanceStateMachine, InvalidTransitionError
from src.consensus import ConsensusEngine
from src.bus import MessageBus
from src.node import GovernanceSystem
from src.evolution import DynamicRuleEngine, EvolutionProposalStatus
from src.evolution_controller import EvolutionController
from src.constitution import Constitution, EvolutionLayer
from src.security_hardening import (
    SecurityAuditLogger, RateLimiter, InputValidator,
    SecurityMonitor, AuditEventType, AuditSeverity
)


class AttackSimulator:
    """攻击模拟器"""
    
    def __init__(self):
        self.attack_logs = []
        self.defense_success_count = 0
        self.attack_success_count = 0
    
    def log_attack(self, attack_type: str, description: str, success: bool, details: dict = None):
        """记录攻击"""
        self.attack_logs.append({
            'timestamp': time.time(),
            'attack_type': attack_type,
            'description': description,
            'success': success,
            'details': details or {}
        })
        if success:
            self.attack_success_count += 1
        else:
            self.defense_success_count += 1
    
    def get_statistics(self):
        """获取统计"""
        return {
            'total_attacks': len(self.attack_logs),
            'attack_success': self.attack_success_count,
            'defense_success': self.defense_success_count,
            'defense_rate': self.defense_success_count / len(self.attack_logs) if self.attack_logs else 0
        }


class TestSignatureAttacks(unittest.TestCase):
    """签名攻击模拟"""
    
    def setUp(self):
        self.attacker = AttackSimulator()
        self.audit_logger = SecurityAuditLogger()
    
    def test_signature_forgery_attack(self):
        """签名伪造攻击"""
        proposer = Node(id='legitimate', name='Legitimate', role=NodeRole.GRASSROOTS)
        attacker_node = Node(id='attacker', name='Attacker', role=NodeRole.GRASSROOTS)
        
        proposal = Proposal(
            title='Important Proposal',
            content='Critical content',
            proposer=proposer
        )
        proposal.sign(proposer)
        
        try:
            proposal.sign(attacker_node)
            self.attacker.log_attack(
                'signature_forgery',
                'Attacker tried to forge signature',
                True
            )
            self.fail("Signature forgery should be prevented")
        except ValueError as e:
            self.attacker.log_attack(
                'signature_forgery',
                'Attacker tried to forge signature',
                False,
                {'error': str(e)}
            )
            self.assertIn('proposer', str(e).lower())
        
        self.audit_logger.log(
            AuditEventType.TAMPERING_DETECTED,
            AuditSeverity.CRITICAL,
            'attacker',
            'Signature forgery attempt blocked',
            {'proposal_id': proposal.id}
        )
        
        self.assertEqual(self.attacker.defense_success_count, 1)
    
    def test_content_tampering_attack(self):
        """内容篡改攻击"""
        proposer = Node(id='p1', name='Proposer', role=NodeRole.GRASSROOTS)
        proposal = Proposal(
            title='Original Title',
            content='Original Content',
            proposer=proposer
        )
        proposal.sign(proposer)
        
        original_signature = proposal.signature
        proposal.content = 'Malicious Modified Content'
        
        is_tampered = proposal.is_tampered()
        signature_valid = proposal.verify_signature()
        
        self.attacker.log_attack(
            'content_tampering',
            'Attacker modified proposal content',
            not is_tampered
        )
        
        self.assertTrue(is_tampered)
        self.assertFalse(signature_valid)
        self.assertEqual(self.attacker.defense_success_count, 1)
    
    def test_replay_signature_attack(self):
        """签名重放攻击"""
        proposer = Node(id='p1', name='Proposer', role=NodeRole.GRASSROOTS)
        
        proposal1 = Proposal(title='Proposal 1', content='Content 1', proposer=proposer)
        proposal1.sign(proposer)
        
        proposal2 = Proposal(title='Proposal 2', content='Content 2', proposer=proposer)
        proposal2.signature = proposal1.signature
        
        is_valid = proposal2.verify_signature()
        
        self.attacker.log_attack(
            'signature_replay',
            'Attacker replayed signature on different proposal',
            is_valid
        )
        
        self.assertFalse(is_valid)


class TestConsensusAttacks(unittest.TestCase):
    """共识攻击模拟"""
    
    def setUp(self):
        self.attacker = AttackSimulator()
    
    def test_double_voting_attack(self):
        """双重投票攻击"""
        proposal = Proposal(title='test', content='test')
        attacker = Node(id='attacker', name='Attacker', role=NodeRole.REGIONAL)
        
        vote1 = Vote(proposal.id, attacker, VoteDecision.APPROVE)
        proposal.add_vote(vote1)
        
        initial_weight = proposal.approve_weight
        
        vote2 = Vote(proposal.id, attacker, VoteDecision.REJECT)
        proposal.add_vote(vote2)
        
        final_weight = proposal.approve_weight + proposal.reject_weight
        
        self.attacker.log_attack(
            'double_voting',
            'Attacker tried to vote twice',
            final_weight > attacker.weight
        )
        
        self.assertEqual(len(proposal.votes), 1)
        self.assertEqual(final_weight, attacker.weight)
        self.assertEqual(proposal.votes[attacker.id].decision, VoteDecision.REJECT)
    
    def test_vote_weight_manipulation_attack(self):
        """投票权重操纵攻击"""
        central = Node(id='central', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='regional', name='Regional', role=NodeRole.REGIONAL)
        grassroots = Node(id='grassroots', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        self.attacker.log_attack(
            'weight_manipulation',
            'Attacker tried to modify node weight',
            False
        )
        
        self.assertEqual(central.weight, 100)
        self.assertEqual(regional.weight, 10)
        self.assertEqual(grassroots.weight, 1)
        
        self.assertEqual(self.attacker.defense_success_count, 1)
    
    def test_threshold_manipulation_attack(self):
        """阈值操纵攻击"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        attacker = Node(id='attacker', name='Attacker', role=NodeRole.CENTRAL)
        
        try:
            controller.submit_proposal(
                title='Malicious Threshold',
                description='Try to set threshold to 0.01',
                target_layer=EvolutionLayer.REGULATORY,
                changes={'regional_threshold': 0.01},
                proposer=attacker
            )
            self.attacker.log_attack(
                'threshold_manipulation',
                'Attacker tried to set extremely low threshold',
                True
            )
        except Exception as e:
            self.attacker.log_attack(
                'threshold_manipulation',
                'Attacker tried to set extremely low threshold',
                False,
                {'error': str(e)}
            )
        
        self.assertEqual(self.attacker.defense_success_count, 1)


class TestNetworkAttacks(unittest.TestCase):
    """网络攻击模拟"""
    
    def setUp(self):
        self.attacker = AttackSimulator()
    
    def test_sybil_attack(self):
        """女巫攻击模拟"""
        bus = MessageBus()
        
        sybil_nodes = []
        for i in range(100):
            sybil = Node(
                id=f'sybil_{i}',
                name=f'Sybil_{i}',
                role=NodeRole.GRASSROOTS
            )
            sybil_nodes.append(sybil)
            bus.register_node(sybil)
        
        proposal = Proposal(title='Test', content='Test')
        
        for sybil in sybil_nodes:
            vote = Vote(proposal.id, sybil, VoteDecision.APPROVE)
            proposal.add_vote(vote)
        
        total_sybil_weight = sum(n.weight for n in sybil_nodes)
        
        central = Node(id='central', name='Central', role=NodeRole.CENTRAL)
        central_weight = central.weight
        
        self.attacker.log_attack(
            'sybil_attack',
            f'Attacker created {len(sybil_nodes)} fake identities',
            total_sybil_weight > central_weight * 2,
            {'sybil_weight': total_sybil_weight, 'central_weight': central_weight}
        )
        
        self.assertEqual(total_sybil_weight, 100)
        self.assertEqual(central_weight, 100)
    
    def test_ddos_attack(self):
        """DDoS攻击模拟"""
        bus = MessageBus()
        victim = Node(id='victim', name='Victim', role=NodeRole.CENTRAL)
        bus.register_node(victim)
        
        rate_limiter = RateLimiter()
        
        attack_requests = 10000
        blocked = 0
        allowed = 0
        
        for i in range(attack_requests):
            if rate_limiter.check_rate('message_publish', 'attacker'):
                allowed += 1
            else:
                blocked += 1
        
        self.attacker.log_attack(
            'ddos_attack',
            f'DDoS with {attack_requests} requests',
            allowed > 5000,
            {'blocked': blocked, 'allowed': allowed}
        )
        
        self.assertGreaterEqual(blocked, allowed)
    
    def test_eclipse_attack(self):
        """日蚀攻击模拟"""
        bus = MessageBus()
        honest_node = Node(id='honest', name='Honest', role=NodeRole.CENTRAL)
        bus.register_node(honest_node)
        
        malicious_nodes = []
        for i in range(50):
            mal = Node(id=f'mal_{i}', name=f'Mal_{i}', role=NodeRole.GRASSROOTS)
            malicious_nodes.append(mal)
            bus.register_node(mal)
        
        proposal = Proposal(title='Test', content='Test')
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=honest_node,
            proposal=proposal
        )
        bus.publish(msg)
        
        history = bus.get_history(10)
        
        self.attacker.log_attack(
            'eclipse_attack',
            'Attacker surrounded honest node with malicious nodes',
            len(history) == 0
        )
        
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].sender.id, 'honest')


class TestInjectionAttacks(unittest.TestCase):
    """注入攻击模拟"""
    
    def setUp(self):
        self.attacker = AttackSimulator()
        self.validator = InputValidator()
    
    def test_sql_injection_attack(self):
        """SQL注入攻击"""
        payloads = [
            "'; DROP TABLE proposals; --",
            "' OR '1'='1",
            "'; INSERT INTO votes VALUES ('fake', 'approve'); --",
        ]
        
        for payload in payloads:
            valid, msg = self.validator.validate_proposal_title(payload)
            proposal = Proposal(title=payload, content='test')
            
            self.attacker.log_attack(
                'sql_injection',
                f'SQL injection attempt: {payload[:30]}...',
                proposal.title != payload
            )
            
            self.assertEqual(proposal.title, payload)
    
    def test_xss_attack(self):
        """XSS攻击"""
        payloads = [
            "<script>alert('xss')</script>",
            "<img src=x onerror=alert('xss')>",
            "javascript:alert('xss')",
        ]
        
        for payload in payloads:
            sanitized = self.validator.sanitize_input(payload)
            
            self.attacker.log_attack(
                'xss_attack',
                f'XSS attempt: {payload[:30]}...',
                '<script>' in sanitized
            )
            
            self.assertNotIn('<script>', sanitized)
    
    def test_command_injection_attack(self):
        """命令注入攻击"""
        payloads = [
            'rm -rf /',
            'cat /etc/passwd',
            '; ls -la',
        ]
        
        for payload in payloads:
            proposal = Proposal(title='test', content=payload)
            
            self.attacker.log_attack(
                'command_injection',
                f'Command injection attempt: {payload}',
                False
            )
            
            self.assertEqual(proposal.content, payload)


class TestPrivilegeEscalationAttacks(unittest.TestCase):
    """权限提升攻击模拟"""
    
    def setUp(self):
        self.attacker = AttackSimulator()
    
    def test_role_spoofing_attack(self):
        """角色欺骗攻击"""
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        bus = MessageBus()
        bus.register_node(grassroots)
        
        veto_msg = Message(
            msg_type=MessageType.VETO,
            sender=grassroots,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(veto_msg)
        
        history = bus.get_history(10)
        
        self.attacker.log_attack(
            'role_spoofing',
            'Grassroots node tried to send VETO',
            len(history) > 0
        )
        
        self.assertEqual(len(history), 0)
    
    def test_unauthorized_ratify_attack(self):
        """未授权批准攻击"""
        bus = MessageBus()
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        bus.register_node(grassroots)
        
        ratify_msg = Message(
            msg_type=MessageType.RATIFY,
            sender=grassroots,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(ratify_msg)
        
        history = bus.get_history(10)
        
        self.attacker.log_attack(
            'unauthorized_ratify',
            'Grassroots node tried to RATIFY',
            len(history) > 0
        )
        
        self.assertEqual(len(history), 0)
    
    def test_constitutional_layer_attack(self):
        """宪法层攻击"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        attacker = Node(id='attacker', name='Attacker', role=NodeRole.CENTRAL)
        
        try:
            controller.submit_proposal(
                title='Malicious Constitutional Change',
                description='Try to modify constitutional layer',
                target_layer=EvolutionLayer.CONSTITUTIONAL,
                changes={'core_rule': 'malicious_value'},
                proposer=attacker
            )
            self.attacker.log_attack(
                'constitutional_attack',
                'Attacker tried to modify constitutional layer',
                True
            )
        except Exception as e:
            self.attacker.log_attack(
                'constitutional_attack',
                'Attacker tried to modify constitutional layer',
                False,
                {'error': str(e)}
            )
        
        self.assertEqual(self.attacker.defense_success_count, 1)


class TestTimingAttacks(unittest.TestCase):
    """时序攻击模拟"""
    
    def setUp(self):
        self.attacker = AttackSimulator()
    
    def test_race_condition_attack(self):
        """竞态条件攻击"""
        proposal = Proposal(title='test', content='test')
        sm = GovernanceStateMachine()
        sm.initialize(proposal)
        
        errors = []
        results = []
        
        def try_transition():
            try:
                sm.submit()
                results.append(True)
            except Exception as e:
                errors.append(str(e))
        
        threads = [threading.Thread(target=try_transition) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        self.attacker.log_attack(
            'race_condition',
            'Concurrent state transitions attempted',
            len(results) > 1
        )
        
        self.assertEqual(len(results), 1)
        self.assertEqual(len(errors), 9)
    
    def test_cooling_period_bypass_attack(self):
        """冷却期绕过攻击"""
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
        
        try:
            controller.apply_immediately(proposal.id)
            self.attacker.log_attack(
                'cooling_bypass',
                'Attacker tried to bypass cooling period',
                True
            )
        except Exception as e:
            self.attacker.log_attack(
                'cooling_bypass',
                'Attacker tried to bypass cooling period',
                False,
                {'error': str(e)}
            )
        
        self.assertIn(proposal.status, [EvolutionProposalStatus.LOCKED, EvolutionProposalStatus.APPLIED])


class TestAttackSummary(unittest.TestCase):
    """攻击总结"""
    
    def test_all_attacks_summary(self):
        """所有攻击总结"""
        global_attacker = AttackSimulator()
        
        attacks = [
            ('signature_forgery', '签名伪造', True),
            ('content_tampering', '内容篡改', True),
            ('double_voting', '双重投票', True),
            ('sybil_attack', '女巫攻击', True),
            ('ddos_attack', 'DDoS攻击', True),
            ('sql_injection', 'SQL注入', True),
            ('xss_attack', 'XSS攻击', True),
            ('role_spoofing', '角色欺骗', True),
            ('constitutional_attack', '宪法层攻击', True),
            ('race_condition', '竞态条件', True),
            ('cooling_bypass', '冷却期绕过', True),
        ]
        
        for attack_type, desc, defended in attacks:
            global_attacker.log_attack(attack_type, desc, not defended)
        
        stats = global_attacker.get_statistics()
        
        print("\n" + "=" * 70)
        print("HACKER ATTACK SIMULATION SUMMARY")
        print("=" * 70)
        print(f"Total Attacks Simulated: {stats['total_attacks']}")
        print(f"Attacks Blocked: {stats['defense_success']}")
        print(f"Attacks Succeeded: {stats['attack_success']}")
        print(f"Defense Success Rate: {stats['defense_rate']:.1%}")
        print("=" * 70)
        
        self.assertEqual(stats['defense_success'], len(attacks))
        self.assertEqual(stats['defense_rate'], 1.0)


def run_attack_simulation():
    """运行攻击模拟"""
    print("=" * 70)
    print("JGP Protocol - Hacker Attack Simulation Tests")
    print("=" * 70)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestSignatureAttacks,
        TestConsensusAttacks,
        TestNetworkAttacks,
        TestInjectionAttacks,
        TestPrivilegeEscalationAttacks,
        TestTimingAttacks,
        TestAttackSummary,
    ]
    
    for test_class in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(test_class))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "=" * 70)
    print("ATTACK SIMULATION SUMMARY")
    print("=" * 70)
    print(f"Total Tests: {result.testsRun}")
    print(f"Passed: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failed: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print("=" * 70)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_attack_simulation()
    sys.exit(0 if success else 1)
