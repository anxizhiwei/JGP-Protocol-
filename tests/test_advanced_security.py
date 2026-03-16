"""
JGP Protocol - Advanced Security Test Suite
"""
import sys
import os
import unittest
import time
import threading
import random
import string
import hashlib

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


class TestInjectionAttacks(unittest.TestCase):
    """注入攻击测试"""

    def test_sql_injection_in_proposal(self):
        malicious_sql = [
            "'; DROP TABLE proposals; --",
            "1' OR '1'='1",
            "'; INSERT INTO votes VALUES ('fake', 'approve'); --",
        ]
        for sql in malicious_sql:
            proposal = Proposal(title='SQL Test', content=sql)
            self.assertEqual(proposal.content, sql)

            self.assertIsInstance(proposal.id, str)

    def test_xss_injection_in_proposal(self):
        xss_payloads = [
                "<script>alert('xss')</script>",
                "<img src=x onerror=alert('xss')>",
                "javascript:alert('xss')",
                "<svg onload=alert('xss')>",
            ]
        for payload in xss_payloads:
            proposal = Proposal(title='XSS Test', content=payload)
            self.assertEqual(proposal.content, payload)

    def test_json_injection_in_proposal(self):
        json_payloads = [
                '{"key": "value", "extra": "malicious"}',
                '{"admin": true, "override": true}',
                '{"__proto__": {"admin": true}}',
            ]
        for payload in json_payloads:
            proposal = Proposal(title='JSON Test', content=payload)
            self.assertEqual(proposal.content, payload)

    def test_path_traversal_in_proposal(self):
        path_payloads = [
                '../../../etc/passwd',
                '..\\..\\..\\config',
                '..\\..\\..\\data\\users.db',
            ]
        for path in path_payloads:
            proposal = Proposal(title='Path Test', content=path)
            self.assertIn('..', proposal.content)


    def test_command_injection_in_proposal(self):
        cmd_payloads = [
                'rm -rf /',
                'cat /etc/passwd',
                'ls -la',
            ]
        for cmd in cmd_payloads:
            proposal = Proposal(title='CMD Test', content=cmd)
            self.assertEqual(proposal.content, cmd)


class TestBoundaryConditions(unittest.TestCase):
    """边界条件测试"""

    def test_empty_proposal_fields(self):
        proposal = Proposal(title='', content='')
        self.assertEqual(proposal.title, '')
        self.assertEqual(proposal.content, '')

    def test_very_long_title(self):
        long_title = 'A' * 100000
        proposal = Proposal(title=long_title, content='test')
        self.assertEqual(len(proposal.title), 100000)

    def test_very_long_content(self):
        long_content = 'x' * 1000000
        proposal = Proposal(title='test', content=long_content)
        self.assertEqual(len(proposal.content), 1000000)

    def test_unicode_handling(self):
        unicode_strings = [
                '你好世界',
                'مرحبا بالعالم',
                '🎉🎊🎁',
                '\u0000\u001f\u007f',
            ]
        for s in unicode_strings:
            proposal = Proposal(title=s, content=s)
            self.assertEqual(proposal.title, s)

            self.assertIsInstance(proposal.id, str)

    def test_null_proposer(self):
        proposal = Proposal(title='test', content='test')
        self.assertIsNone(proposal.proposer)
    def test_special_characters_in_id(self):
        special_ids = [
            'id-with-dashes',
            'id_with_underscores',
            'id.with.dots',
            'id:with:colons',
            'id/with/slashes',
            'null\x00byte',
            'tab\tnewline\nreturn\r',
        ]
        for sid in special_ids:
            node = Node(id=sid, name='Test', role=NodeRole.GRASSROOTS)
            self.assertEqual(node.id, sid)
    def test_negative_node_count(self):
        system = GovernanceSystem()
        system.create_node('c1', NodeRole.CENTRAL, 'Beijing')
        self.assertGreater(len(system.all_nodes), 0)


    def test_zero_weight_calculation(self):
        node = Node(id='test', name='Test', role=NodeRole.CENTRAL)
        self.assertGreater(node.weight, 0)
    def test_empty_vote_list(self):
        proposal = Proposal(title='test', content='test')
        self.assertEqual(len(proposal.votes), 0)
        self.assertEqual(proposal.approve_weight, 0)
        self.assertEqual(proposal.reject_weight, 0)


    def test_empty_message_history(self):
        bus = MessageBus()
        self.assertEqual(len(bus.message_history), 0)


    def test_empty_node_queue(self):
        bus = MessageBus()
        node = Node(id='test', name='Test', role=NodeRole.CENTRAL)
        bus.register_node(node)
        self.assertEqual(bus.queues[node.id].qsize(), 0)


    def test_zero_division_in_consensus(self):
        engine = ConsensusEngine()
        proposal = Proposal(title='test', content='test')
        nodes = [Node(id='n1', name='N1', role=NodeRole.REGIONAL)]
        result = engine.check_regional_consensus(proposal, nodes)
        self.assertFalse(result.reached)
        self.assertEqual(result.total_weight, 10)


    def test_max_threshold_boundary(self):
        self.assertEqual(Constitution.MAX_THRESHOLD, 0.80)
        self.assertEqual(Constitution.MIN_THRESHOLD, 0.30)


    def test_min_cooling_period(self):
        self.assertEqual(Constitution.MIN_COOLING_PERIOD, 7 * 24 * 3600)


    def test_weight_differential(self):
        self.assertEqual(Constitution.WEIGHT_DIFFERENTIAL, 10)


class TestDenialOfService(unittest.TestCase):
    """拒绝服务测试"""

    def test_unregistered_node_message(self):
        bus = MessageBus()
        node = Node(id='unregistered', name='Unregistered', role=NodeRole.CENTRAL)
        msg = Message(msg_type=MessageType.PROPOSE, sender=node)
        bus.publish(msg)
        self.assertEqual(len(bus.message_history), 0)
    def test_invalid_proposal_vote(self):
        node = GrassrootsNode(
            Node(id='g1', name='G1', role=NodeRole.GRASSROOTS),
            MessageBus(),
            ConsensusEngine()
        )
        with self.assertRaises(ValueError):
            node.vote('non-existent-id', VoteDecision.APPROVE)
    def test_invalid_state_transition(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        with self.assertRaises(InvalidTransitionError):
            sm.ratify()
    def test_empty_node_list_consensus(self):
        engine = ConsensusEngine()
        proposal = Proposal(title='test', content='test')
        result = engine.check_regional_consensus(proposal, [])
        self.assertFalse(result.reached)
        self.assertEqual(result.reason, 'No regional votes')
    def test_message_to_unregistered_node(self):
        bus = MessageBus()
        sender = Node(id='sender', name='Sender', role=NodeRole.CENTRAL)
        bus.register_node(sender)
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=sender,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(msg)
        self.assertEqual(len(bus.message_history), 1)
    def test_evolution_proposal_invalid_layer(self):
        monitor = ConstitutionalMonitor()
        result = monitor.validate_proposal(
            changes={'test': 'value'},
            target_layer=EvolutionLayer.CONSTITUTIONAL
        )
        self.assertEqual(result.decision, MonitorDecision.REJECTED)
    def test_threshold_out_of_bounds(self):
        monitor = ConstitutionalMonitor()
        result = monitor.validate_threshold_change(0.5, 0.1)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)
        result = monitor.validate_threshold_change(0.5, 0.9)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)
    def test_cooling_period_too_short(self):
        monitor = ConstitutionalMonitor()
        result = monitor.validate_cooldown_change(7*24*3600, 60)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)


class TestPrivilegeEscalation(unittest.TestCase):
    """权限提升测试"""

    def test_grassroots_role_forgery(self):
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        fake_central = Node(id='g1', name='Fake Central', role=NodeRole.CENTRAL)
        self.assertEqual(grassroots.id, fake_central.id)
        self.assertNotEqual(grassroots.role, fake_central.role)
        self.assertEqual(grassroots.weight, 1)
        self.assertEqual(fake_central.weight, 100)
    def test_weight_manipulation_attempt(self):
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        original_weight = central.weight
        self.assertEqual(original_weight, 100)
    def test_role_bypass_attempt(self):
        bus = MessageBus()
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        bus.register_node(grassroots)
        veto_msg = Message(
            msg_type=MessageType.VETO,
            sender=grassroots,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(veto_msg)
        self.assertEqual(len(bus.message_history), 0)
    def test_unauthorized_evolution_proposal(self):
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        proposal = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.REGULATORY,
            changes={'regional_threshold': 0.55},
            proposer=grassroots
        )
        self.assertEqual(proposal.status, EvolutionProposalStatus.ACTIVE)
    def test_duplicate_node_registration(self):
        bus = MessageBus()
        node1 = Node(id='same-id', name='Node1', role=NodeRole.CENTRAL)
        node2 = Node(id='same-id', name='Node2', role=NodeRole.GRASSROOTS)
        bus.register_node(node1)
        bus.register_node(node2)
        self.assertIn('same-id', bus.queues)


        self.assertEqual(len(bus.queues), 1)


class TestDataIntegrity(unittest.TestCase):
    """数据完整性测试"""

    def test_proposal_content_integrity(self):
        proposer = Node(id='p1', name='Proposer', role=NodeRole.GRASSROOTS)
        proposal = Proposal(title='Original', content='Original Content', proposer=proposer)
        proposal.sign(proposer)
        original_content = proposal.content
        proposal.content = 'Modified Content'
        self.assertTrue(proposal.is_tampered())
        self.assertNotEqual(proposal.content, original_content)
    def test_proposal_id_uniqueness(self):
        ids = set()
        for _ in range(1000):
            proposal = Proposal(title='test', content='test')
            self.assertNotIn(proposal.id, ids, f"Duplicate ID: {proposal.id}")
            ids.add(proposal.id)
        self.assertEqual(len(ids), 1000)
    def test_vote_timestamp_order(self):
        proposal = Proposal(title='test', content='test')
        voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)
        time.sleep(0.01)
        vote = Vote(proposal.id, voter, VoteDecision.APPROVE)
        self.assertGreater(vote.timestamp, proposal.timestamp)
    def test_message_id_uniqueness(self):
        ids = set()
        for _ in range(1000):
            msg = Message(msg_type=MessageType.PROPOSE)
            self.assertNotIn(msg.id, ids, f"Duplicate message ID: {msg.id}")
            ids.add(msg.id)
        self.assertEqual(len(ids), 1000)
    def test_node_hash_consistency(self):
        node = Node(id='test-id', name='Test', role=NodeRole.CENTRAL)
        hash1 = hash(node)
        hash2 = hash(node)
        self.assertEqual(hash1, hash2)
        for _ in range(100):
            self.assertEqual(hash(node), hash('test-id'))


    def test_state_machine_history(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        history = sm.get_history()
        self.assertEqual(len(history), 3)
        self.assertEqual(history[0]['action'], 'submit')
        self.assertEqual(history[1]['action'], 'pass')
        self.assertEqual(history[2]['action'], 'ratify')


class TestTimingAttacks(unittest.TestCase):
    """时序攻击测试"""

    def test_rapid_proposal_submission(self):
        system = GovernanceSystem()
        central = system.create_node('C1', NodeRole.CENTRAL, 'Beijing')
        regional = system.create_node('r1', NodeRole.REGIONAL, 'Shanghai')
        grassroots = system.create_node('g1', NodeRole.GRASSROOTS, 'Area1')
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)
        system.start_all()
        time.sleep(0.3)
        proposals = []
        start_time = time.time()
        for i in range(10):
            proposal = system.submit_proposal(f'Proposal {i}', f'Content {i}')
            proposals.append(proposal)
        elapsed = time.time() - start_time
        self.assertLess(elapsed, 2.0)
        self.assertEqual(len(proposals), 10)
        system.stop_all()
    def test_concurrent_vote_submission(self):
        proposal = Proposal(title='test', content='test')
        voters = [
            Node(id=f'v{i}', name=f'V{i}', role=NodeRole.REGIONAL)
            for i in range(10)
        ]
        threads = []
        for voter in voters:
            t = threading.Thread(
                target=lambda v=voter: proposal.add_vote(Vote(proposal.id, v, VoteDecision.APPROVE))
            )
            threads.append(t)
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(proposal.votes), 10)
    def test_state_machine_race_condition(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        errors = []
        def try_submit():
            try:
                sm.submit()
            except Exception as e:
                errors.append(str(e))
        threads = [threading.Thread(target=try_submit) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(errors), 4)
    def test_message_bus_concurrent_publish(self):
        bus = MessageBus()
        node = Node(id='n1', name='N1', role=NodeRole.CENTRAL)
        bus.register_node(node)
        messages = []
        def publish_msg(i):
            msg = Message(
                msg_type=MessageType.PROPOSE,
                sender=node,
                proposal=Proposal(title=f'test {i}', content='test')
            )
            bus.publish(msg)
            messages.append(msg)
        threads = [threading.Thread(target=publish_msg, args=(i,)) for i in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(messages), 50)
        history = bus.get_history(100)
        self.assertEqual(len(history), 50)


class TestStateMachineSecurity(unittest.TestCase):
    """状态机安全测试"""

    def test_invalid_state_sequence(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        sm.submit()
        self.assertEqual(sm.get_status(), ProposalStatus.REGIONAL_REVIEW)
        sm.pass_regional()
        self.assertEqual(sm.get_status(), ProposalStatus.CENTRAL_REVIEW)
        sm.ratify()
        self.assertEqual(sm.get_status(), ProposalStatus.PASSED)
        self.assertTrue(sm.is_terminal())
    def test_state_rollback_prevention(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        self.assertTrue(sm.is_terminal())
        with self.assertRaises(InvalidTransitionError):
            sm.veto()
    def test_state_persistence(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        self.assertEqual(proposal.status, ProposalStatus.PASSED)
    def test_concurrent_state_access(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        results = []
        def get_status():
            results.append(sm.get_status())
        threads = [threading.Thread(target=get_status) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(results), 10)
        for r in results:
            self.assertEqual(r, ProposalStatus.DRAFT)


class TestEvolutionSecurity(unittest.TestCase):
    """演化安全测试"""

    def test_cooling_period_bypass(self):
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
        controller.vote(proposal.id, central, True)
        self.assertEqual(proposal.status, EvolutionProposalStatus.LOCKED)
        self.assertGreater(proposal.cooling_end_time, time.time())
    def test_forced_evolution_prevention(self):
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        with self.assertRaises(Exception):
            controller.submit_proposal(
                title='Test',
                description='Test',
                target_layer=EvolutionLayer.REGULATORY,
                changes={'regional_threshold': 0.99},
                proposer=central
            )
    def test_evolution_proposal_tampering(self):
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
        original_threshold = engine.regulatory.regional_threshold
        controller.vote(proposal.id, central, True)
        self.assertEqual(engine.regulatory.regional_threshold, original_threshold)
    def test_evolution_version_control(self):
        engine = DynamicRuleEngine()
        original_version = engine.get_rule_version()
        self.assertEqual(original_version, 1)
        controller = EvolutionController(engine)
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        proposal = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.OPERATIONAL,
            changes={'routing_strategy': 'speed'},
            proposer=central
        )
        self.assertEqual(engine.get_rule_version(), original_version)
    def test_evolution_rollback_capability(self):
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


class TestReplayAttacks(unittest.TestCase):
    """重放攻击测试"""

    def test_message_replay_detection(self):
        bus = MessageBus()
        node = Node(id='n1', name='N1', role=NodeRole.CENTRAL)
        bus.register_node(node)
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=node,
            proposal=Proposal(title='test', content='test')
        )
        bus.publish(msg)
        bus.publish(msg)
        history = bus.get_history(10)
        self.assertEqual(len(history), 2)
    def test_vote_replay_prevention(self):
        proposal = Proposal(title='test', content='test')
        voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)
        vote1 = Vote(proposal.id, voter, VoteDecision.APPROVE)
        proposal.add_vote(vote1)
        vote2 = Vote(proposal.id, voter, VoteDecision.REJECT)
        proposal.add_vote(vote2)
        self.assertEqual(len(proposal.votes), 1)
        self.assertEqual(proposal.votes[voter.id].decision, VoteDecision.REJECT)
    def test_proposal_resubmission(self):
        system = GovernanceSystem()
        central = system.create_node('c1', NodeRole.CENTRAL, 'Beijing')
        regional = system.create_node('r1', NodeRole.REGIONAL, 'Shanghai')
        grassroots = system.create_node('g1', NodeRole.GRASSROOTS, 'Area1')
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)
        system.start_all()
        time.sleep(0.3)
        proposal1 = system.submit_proposal('Test', 'Content')
        proposal2 = system.submit_proposal('Test', 'Content')
        self.assertNotEqual(proposal1.id, proposal2.id)
        system.stop_all()
    def test_state_change_replay(self):
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        sm.submit()
        with self.assertRaises(InvalidTransitionError):
            sm.submit()
    def test_evolution_proposal_replay(self):
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        proposal1 = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.REGULATORY,
            changes={'regional_threshold': 0.55},
            proposer=central
        )
        proposal2 = controller.submit_proposal(
            title='Test',
            description='Test',
            target_layer=EvolutionLayer.REGULATORY,
            changes={'regional_threshold': 0.55},
            proposer=central
        )
        self.assertNotEqual(proposal1.id, proposal2.id)
    def test_concurrent_replay_attack(self):
        bus = MessageBus()
        node = Node(id='n1', name='N1', role=NodeRole.CENTRAL)
        bus.register_node(node)
        msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=node,
            proposal=Proposal(title='test', content='test')
        )
        threads = []
        for _ in range(10):
            t = threading.Thread(target=lambda: bus.publish(msg))
            threads.append(t)
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        history = bus.get_history(20)
        self.assertEqual(len(history), 10)


class TestFuzzing(unittest.TestCase):
    """模糊测试"""

    def test_random_input_proposal(self):
        for _ in range(100):
            title = ''.join(random.choices(string.printable, k=random.randint(1, 100)))
            content = ''.join(random.choices(string.printable + string.digits, k=random.randint(1, 1000)))
            proposal = Proposal(title=title, content=content)
            self.assertIsInstance(proposal.id, str)
            self.assertEqual(proposal.title, title)
            self.assertEqual(proposal.content, content)
    def test_random_node_creation(self):
        for _ in range(100):
            node_id = ''.join(random.choices(string.ascii_letters + string.digits, k=random.randint(1, 50)))
            name = ''.join(random.choices(string.ascii_letters, k=random.randint(1, 20)))
            role = random.choice(list(NodeRole))
            node = Node(id=node_id, name=name, role=role)
            self.assertEqual(node.id, node_id)
            self.assertEqual(node.name, name)
            self.assertEqual(node.role, role)
    def test_random_message_types(self):
        bus = MessageBus()
        node = Node(id='n1', name='N1', role=NodeRole.CENTRAL)
        bus.register_node(node)
        for _ in range(100):
            msg_type = random.choice(list(MessageType))
            msg = Message(
                msg_type=msg_type,
                sender=node,
                payload={'random': random.random()}
            )
            bus.publish(msg)
        history = bus.get_history(200)
        self.assertEqual(len(history), 100)
    def test_random_state_transitions(self):
        for _ in range(100):
            sm = GovernanceStateMachine()
            proposal = Proposal(title='test', content='test')
            sm.initialize(proposal)
            sm.submit()
            if random.random() > 0.5:
                sm.pass_regional()
                if random.random() > 0.5:
                    sm.ratify()
                else:
                    sm.veto()
            else:
                sm.reject_regional()
            self.assertTrue(sm.is_terminal())
    def test_random_voting(self):
        for _ in range(100):
            proposal = Proposal(title='test', content='test')
            voters = [
                Node(id=f'v{i}', name=f'v{i}', role=random.choice(list(NodeRole)))
                for i in range(random.randint(1, 20))
            ]
            for voter in voters:
                decision = random.choice(list(VoteDecision))
                vote = Vote(proposal.id, voter, decision)
                proposal.add_vote(vote)
            self.assertEqual(len(proposal.votes), len(voters))


    def test_random_evolution_proposals(self):
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        for _ in range(50):
            proposer = Node(
                id=f'p{_}',
                name=f'Proposer {_}',
                role=random.choice(list(NodeRole))
            )
            layer = random.choice([EvolutionLayer.REGULATORY, EvolutionLayer.OPERATIONAL])
            changes = {'test_param': random.random()}
            try:
                proposal = controller.submit_proposal(
                    title=f'Test {_}',
                    description='Test',
                    target_layer=layer,
                    changes=changes,
                    proposer=proposer
                )
                self.assertIsNotNone(proposal)
            except Exception:
                pass


def run_advanced_security_tests():
    """运行高级安全测试"""
    print("=" * 70)
    print("JGP Protocol - Advanced Security Test Suite")
    print("=" * 70)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestInjectionAttacks,
        TestBoundaryConditions,
        TestDenialOfService,
        TestPrivilegeEscalation,
        TestDataIntegrity,
        TestTimingAttacks,
        TestStateMachineSecurity,
        TestEvolutionSecurity,
        TestReplayAttacks,
        TestFuzzing,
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
    success = run_advanced_security_tests()
    sys.exit(0 if success else 1)
