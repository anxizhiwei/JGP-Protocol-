"""
JGP Protocol - Cross-Protocol Integration Tests
跨协议集成测试：JGP与其他系统/协议的集成测试
"""
import sys
import os
import unittest
import time
import threading
import json
from datetime import datetime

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
from src.protocol_comparison import ProtocolComparator, ProtocolType


class TestJGPWithAuditSystem(unittest.TestCase):
    """JGP与审计系统集成测试"""

    def setUp(self):
        self.audit_logger = SecurityAuditLogger()
        self.rate_limiter = RateLimiter()
        self.security_monitor = SecurityMonitor(self.audit_logger, self.rate_limiter)

    def test_proposal_creation_audit(self):
        """提案创建审计测试"""
        proposal = Proposal(title='Audit Test', content='Testing audit integration')
        
        self.audit_logger.log(
            AuditEventType.PROPOSAL_CREATE,
            AuditSeverity.INFO,
            'test_node',
            'Proposal created',
            {'proposal_id': proposal.id}
        )
        
        events = self.audit_logger.get_events(event_type=AuditEventType.PROPOSAL_CREATE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].details['proposal_id'], proposal.id)

    def test_vote_cast_audit(self):
        """投票审计测试"""
        proposal = Proposal(title='test', content='test')
        voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)
        
        vote = Vote(proposal.id, voter, VoteDecision.APPROVE)
        proposal.add_vote(vote)
        
        self.audit_logger.log(
            AuditEventType.VOTE_CAST,
            AuditSeverity.INFO,
            voter.id,
            f'Vote cast: {vote.decision.value}',
            {'proposal_id': proposal.id, 'decision': vote.decision.value}
        )
        
        events = self.audit_logger.get_events(event_type=AuditEventType.VOTE_CAST)
        self.assertEqual(len(events), 1)

    def test_security_violation_audit(self):
        """安全违规审计测试"""
        self.audit_logger.log(
            AuditEventType.SECURITY_VIOLATION,
            AuditSeverity.CRITICAL,
            'malicious_node',
            'Unauthorized access attempt',
            {'target': 'central_operations'}
        )
        
        events = self.audit_logger.get_events(severity=AuditSeverity.CRITICAL)
        self.assertEqual(len(events), 1)
        
        alerts = self.security_monitor.get_alerts()
        self.assertEqual(len(alerts), 1)

    def test_audit_statistics(self):
        """审计统计测试"""
        for i in range(10):
            self.audit_logger.log(
                AuditEventType.PROPOSAL_CREATE,
                AuditSeverity.INFO,
                f'node_{i}',
                f'Proposal {i} created'
            )
        
        stats = self.audit_logger.get_statistics()
        self.assertEqual(stats['total_events'], 10)
        self.assertEqual(stats['counters']['proposal_create'], 10)


class TestJGPWithRateLimiting(unittest.TestCase):
    """JGP与速率限制集成测试"""

    def setUp(self):
        self.rate_limiter = RateLimiter()

    def test_proposal_rate_limiting(self):
        """提案速率限制测试"""
        source = 'test_node'
        
        for i in range(100):
            self.assertTrue(self.rate_limiter.check_rate('proposal_create', source))
        
        self.assertFalse(self.rate_limiter.check_rate('proposal_create', source))
        
        remaining = self.rate_limiter.get_remaining('proposal_create', source)
        self.assertEqual(remaining, 0)

    def test_vote_rate_limiting(self):
        """投票速率限制测试"""
        source = 'voter_node'
        
        for i in range(1000):
            self.assertTrue(self.rate_limiter.check_rate('vote_cast', source))
        
        self.assertFalse(self.rate_limiter.check_rate('vote_cast', source))

    def test_rate_limit_violations_tracking(self):
        """速率限制违规追踪测试"""
        source = 'abusive_node'
        
        for i in range(110):
            self.rate_limiter.check_rate('proposal_create', source)
        
        violations = self.rate_limiter.get_violations()
        self.assertIn('proposal_create:abusive_node', violations)


class TestJGPWithInputValidation(unittest.TestCase):
    """JGP与输入验证集成测试"""

    def test_proposal_title_validation(self):
        """提案标题验证测试"""
        valid, msg = InputValidator.validate_proposal_title('Valid Title')
        self.assertTrue(valid)
        
        valid, msg = InputValidator.validate_proposal_title('')
        self.assertFalse(valid)
        
        valid, msg = InputValidator.validate_proposal_title('<script>alert(1)</script>')
        self.assertFalse(valid)

    def test_proposal_content_validation(self):
        """提案内容验证测试"""
        valid, msg = InputValidator.validate_proposal_content('Valid content')
        self.assertTrue(valid)
        
        valid, msg = InputValidator.validate_proposal_content(None)
        self.assertFalse(valid)
        
        valid, msg = InputValidator.validate_proposal_content('x' * 200000)
        self.assertFalse(valid)

    def test_node_id_validation(self):
        """节点ID验证测试"""
        valid, msg = InputValidator.validate_node_id('valid_node_123')
        self.assertTrue(valid)
        
        valid, msg = InputValidator.validate_node_id('')
        self.assertFalse(valid)
        
        valid, msg = InputValidator.validate_node_id('invalid node!')
        self.assertFalse(valid)

    def test_input_sanitization(self):
        """输入清理测试"""
        sanitized = InputValidator.sanitize_input('<script>alert(1)</script>')
        self.assertNotIn('<script>', sanitized)
        
        sanitized = InputValidator.sanitize_input('  normal text  ')
        self.assertEqual(sanitized, 'normal text')


class TestJGPWithBlockchainIntegration(unittest.TestCase):
    """JGP与区块链集成模拟测试"""

    def test_proposal_as_transaction(self):
        """提案作为交易测试"""
        proposal = Proposal(
            title='Blockchain Proposal',
            content='This proposal will be recorded on blockchain'
        )
        
        tx_data = {
            'tx_type': 'governance_proposal',
            'proposal_id': proposal.id,
            'title': proposal.title,
            'content': proposal.content,
            'timestamp': proposal.timestamp
        }
        
        tx_hash = hash(json.dumps(tx_data, sort_keys=True))
        
        self.assertIsNotNone(tx_hash)
        self.assertEqual(tx_data['tx_type'], 'governance_proposal')

    def test_vote_as_transaction(self):
        """投票作为交易测试"""
        proposal = Proposal(title='test', content='test')
        voter = Node(id='v1', name='Voter', role=NodeRole.REGIONAL)
        vote = Vote(proposal.id, voter, VoteDecision.APPROVE)
        
        tx_data = {
            'tx_type': 'governance_vote',
            'proposal_id': proposal.id,
            'voter_id': voter.id,
            'decision': vote.decision.value,
            'weight': voter.weight,
            'timestamp': vote.timestamp
        }
        
        self.assertEqual(tx_data['tx_type'], 'governance_vote')
        self.assertEqual(tx_data['weight'], 10)

    def test_state_transition_as_transaction(self):
        """状态转换作为交易测试"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title='test', content='test')
        sm.initialize(proposal)
        
        transitions = []
        sm.submit()
        transitions.append(('submit', ProposalStatus.REGIONAL_REVIEW))
        
        sm.pass_regional()
        transitions.append(('pass', ProposalStatus.CENTRAL_REVIEW))
        
        sm.ratify()
        transitions.append(('ratify', ProposalStatus.PASSED))
        
        self.assertEqual(len(transitions), 3)
        self.assertEqual(transitions[-1][1], ProposalStatus.PASSED)


class TestJGPWithAccessControl(unittest.TestCase):
    """JGP与访问控制集成测试"""

    def test_role_based_permissions(self):
        """基于角色的权限测试"""
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        regional = Node(id='r1', name='Regional', role=NodeRole.REGIONAL)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        self.assertEqual(central.weight, 100)
        self.assertEqual(regional.weight, 10)
        self.assertEqual(grassroots.weight, 1)

    def test_message_type_permissions(self):
        """消息类型权限测试"""
        bus = MessageBus()
        
        central = Node(id='c1', name='Central', role=NodeRole.CENTRAL)
        grassroots = Node(id='g1', name='Grassroots', role=NodeRole.GRASSROOTS)
        
        bus.register_node(central)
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


class TestJGPWithMonitoring(unittest.TestCase):
    """JGP与监控系统集成测试"""

    def test_security_monitor_status(self):
        """安全监控状态测试"""
        audit_logger = SecurityAuditLogger()
        rate_limiter = RateLimiter()
        monitor = SecurityMonitor(audit_logger, rate_limiter)
        
        status = monitor.get_security_status()
        
        self.assertIn('audit_statistics', status)
        self.assertIn('rate_violations', status)
        self.assertIn('alert_count', status)

    def test_operation_check(self):
        """操作检查测试"""
        monitor = SecurityMonitor()
        
        result = monitor.check_operation(
            'proposal_create',
            'test_node',
            validate_func=lambda: (True, 'Valid')
        )
        
        self.assertTrue(result['allowed'])
        self.assertFalse(result['rate_limited'])
        self.assertFalse(result['validation_failed'])


class TestProtocolComparison(unittest.TestCase):
    """协议比较测试"""

    def test_protocol_comparison(self):
        """协议比较测试"""
        comparison = ProtocolComparator.compare_protocols()
        
        self.assertIn('characteristics', comparison)
        self.assertIn('security_features', comparison)
        self.assertIn('scores', comparison)

    def test_jgp_advantages(self):
        """JGP优势测试"""
        advantages = ProtocolComparator.get_jgp_advantages()
        
        self.assertGreater(len(advantages), 0)
        
        for adv in advantages:
            self.assertIn('feature', adv)
            self.assertIn('advantage', adv)

    def test_jgp_limitations(self):
        """JGP局限性测试"""
        limitations = ProtocolComparator.get_jgp_limitations()
        
        self.assertGreater(len(limitations), 0)
        
        for lim in limitations:
            self.assertIn('limitation', lim)
            self.assertIn('description', lim)
            self.assertIn('mitigation', lim)

    def test_use_case_recommendation(self):
        """应用场景推荐测试"""
        recommendation = ProtocolComparator.get_recommended_protocol('DAO Governance')
        
        self.assertEqual(recommendation['use_case'], 'DAO Governance')
        self.assertIn('JGP', recommendation['recommended'])

    def test_comparison_report(self):
        """比较报告测试"""
        report = ProtocolComparator.generate_comparison_report()
        
        self.assertIn('JGP Protocol', report)
        self.assertIn('Protocol Characteristics', report)
        self.assertIn('Security Features', report)


class TestEndToEndIntegration(unittest.TestCase):
    """端到端集成测试"""

    def test_full_governance_workflow_with_security(self):
        """完整治理工作流与安全测试"""
        audit_logger = SecurityAuditLogger()
        rate_limiter = RateLimiter()
        monitor = SecurityMonitor(audit_logger, rate_limiter)
        
        system = GovernanceSystem()
        central = system.create_node('c1', NodeRole.CENTRAL, 'Beijing')
        regional = system.create_node('r1', NodeRole.REGIONAL, 'Shanghai')
        grassroots = system.create_node('g1', NodeRole.GRASSROOTS, 'Area1')
        
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)
        
        system.start_all()
        time.sleep(0.2)
        
        proposals = []
        for i in range(5):
            valid, msg = InputValidator.validate_proposal_title(f'Secure Proposal {i}')
            self.assertTrue(valid)
            
            proposal = system.submit_proposal(f'Secure Proposal {i}', f'Content {i}')
            if proposal:
                proposals.append(proposal)
                
                audit_logger.log(
                    AuditEventType.PROPOSAL_SUBMIT,
                    AuditSeverity.INFO,
                    'g1',
                    f'Proposal {i} submitted',
                    {'proposal_id': proposal.id}
                )
        
        time.sleep(0.3)
        system.stop_all()
        
        events = audit_logger.get_events(event_type=AuditEventType.PROPOSAL_SUBMIT)
        self.assertEqual(len(events), len(proposals))
        
        stats = monitor.get_security_status()
        self.assertGreater(stats['audit_statistics']['total_events'], 0)


def run_cross_protocol_tests():
    """运行跨协议集成测试"""
    print("=" * 70)
    print("JGP Protocol - Cross-Protocol Integration Tests")
    print("=" * 70)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestJGPWithAuditSystem,
        TestJGPWithRateLimiting,
        TestJGPWithInputValidation,
        TestJGPWithBlockchainIntegration,
        TestJGPWithAccessControl,
        TestJGPWithMonitoring,
        TestProtocolComparison,
        TestEndToEndIntegration,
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
    print("=" * 70)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_cross_protocol_tests()
    sys.exit(0 if success else 1)
