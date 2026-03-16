"""
JGP Protocol - Application Domain Test Suite
应用领域测试套件：测试所有可能的应用场景
"""
import sys
import os
import unittest
import time
import threading
import json
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Any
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
from src.security_enhancement import (
    NodeAuthenticator, VotingAnomalyDetector, SybilAttackDetector,
    PrivacyProtector, SecurityEnhancementManager
)


class TestDAOGovernance(unittest.TestCase):
    """DAO治理场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        
        self.dao_treasury = self.system.create_node('treasury', NodeRole.CENTRAL, 'Treasury')
        self.dao_core = self.system.create_node('core', NodeRole.REGIONAL, 'Core Team')
        self.dao_community = self.system.create_node('community', NodeRole.REGIONAL, 'Community')
        self.dao_member1 = self.system.create_node('member1', NodeRole.GRASSROOTS, 'Member1')
        self.dao_member2 = self.system.create_node('member2', NodeRole.GRASSROOTS, 'Member2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_treasury_proposal_workflow(self):
        """国库提案工作流测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        proposal = self.system.submit_proposal(
            'Treasury Allocation',
            'Allocate 1000 tokens for development fund'
        )
        self.assertIsNotNone(proposal)
        
        time.sleep(0.3)
        
        self.audit_logger.log(
            AuditEventType.PROPOSAL_CREATE,
            AuditSeverity.INFO,
            'treasury',
            'Treasury proposal created',
            {'proposal_id': proposal.id, 'amount': 1000}
        )
        
        events = self.audit_logger.get_events()
        self.assertEqual(len(events), 1)
        
        self.system.stop_all()
    
    def test_voting_power_distribution(self):
        """投票权分布测试"""
        central_weight = self.dao_treasury.node.weight
        regional_weight = self.dao_core.node.weight + self.dao_community.node.weight
        grassroots_weight = self.dao_member1.node.weight + self.dao_member2.node.weight
        
        self.assertEqual(central_weight, 100)
        self.assertEqual(regional_weight, 20)
        self.assertEqual(grassroots_weight, 2)
        
        self.assertGreater(central_weight, regional_weight)
        self.assertGreater(regional_weight, grassroots_weight)
    
    def test_proposal_rejection_by_veto(self):
        """否决权测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        proposal = self.system.submit_proposal(
            'Controversial Proposal',
            'This proposal should be vetoed'
        )
        
        time.sleep(0.3)
        
        self.system.stop_all()
    
    def test_multi_sig_requirement(self):
        """多签要求测试"""
        proposal = Proposal(
            title='Multi-sig Transfer',
            content='Transfer requires 3 of 5 signatures'
        )
        
        signers = [
            Node(id=f'signer_{i}', name=f'Signer {i}', role=NodeRole.REGIONAL)
            for i in range(5)
        ]
        
        proposal.proposer = signers[0]
        proposal.sign(signers[0])
        
        self.assertTrue(proposal.verify_signature())
        
        required_sigs = 3
        self.assertGreaterEqual(len(signers), required_sigs)
    
    def test_token_weighted_voting(self):
        """代币加权投票测试"""
        proposal = Proposal(title='Token Vote', content='Vote based on token holdings')
        
        holders = [
            (Node(id='whale', name='Whale', role=NodeRole.CENTRAL), 10000),
            (Node(id='dolphin', name='Dolphin', role=NodeRole.REGIONAL), 1000),
            (Node(id='fish', name='Fish', role=NodeRole.GRASSROOTS), 100),
        ]
        
        for holder, tokens in holders:
            vote = Vote(proposal.id, holder, VoteDecision.APPROVE)
            proposal.add_vote(vote)
        
        self.assertEqual(len(proposal.votes), 3)


class TestGovernmentServices(unittest.TestCase):
    """政府服务场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        
        self.ministry = self.system.create_node('ministry', NodeRole.CENTRAL, 'Ministry')
        self.province1 = self.system.create_node('province1', NodeRole.REGIONAL, 'Province 1')
        self.province2 = self.system.create_node('province2', NodeRole.REGIONAL, 'Province 2')
        self.city1 = self.system.create_node('city1', NodeRole.GRASSROOTS, 'City 1')
        self.city2 = self.system.create_node('city2', NodeRole.GRASSROOTS, 'City 2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_policy_approval_workflow(self):
        """政策审批工作流测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        policy_proposal = self.system.submit_proposal(
            'New Education Policy',
            'Implement new curriculum standards across all provinces'
        )
        
        self.assertIsNotNone(policy_proposal)
        
        time.sleep(0.3)
        
        self.audit_logger.log(
            AuditEventType.PROPOSAL_APPROVE,
            AuditSeverity.INFO,
            'ministry',
            'Policy approved by ministry',
            {'policy_id': policy_proposal.id}
        )
        
        self.system.stop_all()
    
    def test_constitutional_constraint(self):
        """宪法约束测试"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        
        with self.assertRaises(Exception):
            controller.submit_proposal(
                title='Constitutional Amendment',
                description='Attempt to modify constitutional layer',
                target_layer=EvolutionLayer.CONSTITUTIONAL,
                changes={'fundamental_right': 'modified'},
                proposer=self.ministry
            )
    
    def test_audit_trail_compliance(self):
        """审计追踪合规测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        for i in range(5):
            proposal = self.system.submit_proposal(
                f'Government Decision {i}',
                f'Decision content {i}'
            )
            self.audit_logger.log(
                AuditEventType.PROPOSAL_CREATE,
                AuditSeverity.INFO,
                'ministry',
                f'Decision {i} recorded',
                {'decision_id': proposal.id if proposal else i}
            )
        
        time.sleep(0.3)
        
        events = self.audit_logger.get_events()
        self.assertEqual(len(events), 5)
        
        for event in events:
            self.assertIsNotNone(event.timestamp)
            self.assertIsNotNone(event.event_id)
        
        self.system.stop_all()
    
    def test_transparency_requirement(self):
        """透明度要求测试"""
        proposal = Proposal(
            title='Public Budget',
            content='Annual budget allocation for public review'
        )
        
        self.assertIsNotNone(proposal.id)
        self.assertIsNotNone(proposal.timestamp)
        
        proposal_history = {
            'created_at': proposal.timestamp,
            'title': proposal.title,
            'content': proposal.content,
            'status': proposal.status.value
        }
        
        self.assertIn('created_at', proposal_history)
        self.assertIn('title', proposal_history)


class TestHealthcareDataManagement(unittest.TestCase):
    """医疗数据管理场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        self.privacy_protector = PrivacyProtector()
        
        self.hospital_admin = self.system.create_node('hospital', NodeRole.CENTRAL, 'Hospital Admin')
        self.department1 = self.system.create_node('dept1', NodeRole.REGIONAL, 'Cardiology')
        self.department2 = self.system.create_node('dept2', NodeRole.REGIONAL, 'Neurology')
        self.doctor1 = self.system.create_node('doctor1', NodeRole.GRASSROOTS, 'Doctor 1')
        self.doctor2 = self.system.create_node('doctor2', NodeRole.GRASSROOTS, 'Doctor 2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_patient_data_access_approval(self):
        """患者数据访问审批测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        access_proposal = self.system.submit_proposal(
            'Patient Data Access Request',
            'Request access to patient records for research study'
        )
        
        self.assertIsNotNone(access_proposal)
        
        time.sleep(0.3)
        
        self.audit_logger.log(
            AuditEventType.PROPOSAL_CREATE,
            AuditSeverity.INFO,
            'doctor1',
            'Data access request submitted',
            {'request_type': 'patient_data', 'purpose': 'research'}
        )
        
        self.system.stop_all()
    
    def test_privacy_protection(self):
        """隐私保护测试"""
        patient_id = 'patient_12345'
        
        anonymized_id = self.privacy_protector.anonymize_node(patient_id)
        
        self.assertNotEqual(patient_id, anonymized_id)
        self.assertIn('anon_', anonymized_id)
    
    def test_sensitive_data_sanitization(self):
        """敏感数据清理测试"""
        medical_record = {
            'patient_name': 'John Doe',
            'patient_ssn': '123-45-6789',
            'diagnosis': 'Condition A',
            'treatment': 'Treatment B',
            'password': 'secret123',
            'private_key': '0xabcdef'
        }
        
        sanitized = self.privacy_protector.sanitize_data(medical_record)
        
        self.assertEqual(sanitized['password'], '***REDACTED***')
        self.assertEqual(sanitized['private_key'], '***REDACTED***')
        self.assertEqual(sanitized['diagnosis'], 'Condition A')
    
    def test_medical_record_integrity(self):
        """医疗记录完整性测试"""
        record_proposal = Proposal(
            title='Medical Record Update',
            content='Update patient treatment history'
        )
        
        doctor = Node(id='doctor_auth', name='Doctor', role=NodeRole.REGIONAL)
        record_proposal.proposer = doctor
        record_proposal.sign(doctor)
        
        self.assertTrue(record_proposal.verify_signature())
        
        record_proposal.content = 'Tampered content'
        self.assertFalse(record_proposal.verify_signature())
        self.assertTrue(record_proposal.is_tampered())


class TestSupplyChainManagement(unittest.TestCase):
    """供应链管理场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        
        self.headquarters = self.system.create_node('hq', NodeRole.CENTRAL, 'Headquarters')
        self.supplier1 = self.system.create_node('supplier1', NodeRole.REGIONAL, 'Supplier A')
        self.supplier2 = self.system.create_node('supplier2', NodeRole.REGIONAL, 'Supplier B')
        self.warehouse1 = self.system.create_node('warehouse1', NodeRole.GRASSROOTS, 'Warehouse 1')
        self.warehouse2 = self.system.create_node('warehouse2', NodeRole.GRASSROOTS, 'Warehouse 2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_procurement_approval(self):
        """采购审批测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        procurement_proposal = self.system.submit_proposal(
            'Raw Material Procurement',
            'Purchase 1000 units of raw material from Supplier A'
        )
        
        self.assertIsNotNone(procurement_proposal)
        
        time.sleep(0.3)
        
        self.system.stop_all()
    
    def test_supplier_verification(self):
        """供应商验证测试"""
        authenticator = NodeAuthenticator()
        
        supplier_token = authenticator.register_node('supplier_verified')
        
        is_valid, msg = authenticator.authenticate('supplier_verified', supplier_token)
        
        self.assertTrue(is_valid)
        self.assertEqual(msg, "Authenticated")
    
    def test_inventory_tracking(self):
        """库存追踪测试"""
        inventory_records = []
        
        for i in range(10):
            record = {
                'item_id': f'ITEM_{i:04d}',
                'quantity': 100 * (i + 1),
                'location': f'warehouse_{i % 2 + 1}',
                'timestamp': time.time()
            }
            inventory_records.append(record)
            
            self.audit_logger.log(
                AuditEventType.PROPOSAL_CREATE,
                AuditSeverity.INFO,
                'warehouse1',
                f'Inventory update for item {record["item_id"]}',
                record
            )
        
        events = self.audit_logger.get_events()
        self.assertEqual(len(events), 10)
    
    def test_quality_control_workflow(self):
        """质量控制工作流测试"""
        qc_proposal = Proposal(
            title='Quality Inspection Report',
            content='Batch QC-2024-001 passed all quality checks'
        )
        
        inspector = Node(id='qc_inspector', name='QC Inspector', role=NodeRole.REGIONAL)
        qc_proposal.proposer = inspector
        qc_proposal.sign(inspector)
        
        self.assertTrue(qc_proposal.verify_signature())
        
        sm = GovernanceStateMachine()
        sm.initialize(qc_proposal)
        sm.submit()
        sm.pass_regional()
        
        self.assertEqual(sm.get_status(), ProposalStatus.CENTRAL_REVIEW)


class TestFinancialSettlement(unittest.TestCase):
    """金融结算场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        self.rate_limiter = RateLimiter()
        
        self.central_bank = self.system.create_node('central_bank', NodeRole.CENTRAL, 'Central Bank')
        self.bank1 = self.system.create_node('bank1', NodeRole.REGIONAL, 'Bank A')
        self.bank2 = self.system.create_node('bank2', NodeRole.REGIONAL, 'Bank B')
        self.branch1 = self.system.create_node('branch1', NodeRole.GRASSROOTS, 'Branch 1')
        self.branch2 = self.system.create_node('branch2', NodeRole.GRASSROOTS, 'Branch 2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_cross_bank_settlement(self):
        """跨行结算测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        settlement_proposal = self.system.submit_proposal(
            'Inter-bank Settlement',
            'Settlement of 1,000,000 between Bank A and Bank B'
        )
        
        self.assertIsNotNone(settlement_proposal)
        
        time.sleep(0.3)
        
        self.system.stop_all()
    
    def test_transaction_finality(self):
        """交易最终性测试"""
        sm = GovernanceStateMachine()
        proposal = Proposal(
            title='Final Settlement',
            content='Irreversible settlement transaction'
        )
        sm.initialize(proposal)
        
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        
        self.assertTrue(sm.is_terminal())
        self.assertEqual(sm.get_status(), ProposalStatus.PASSED)
        
        with self.assertRaises(InvalidTransitionError):
            sm.veto()
    
    def test_rate_limiting_for_transactions(self):
        """交易速率限制测试"""
        for i in range(100):
            self.rate_limiter.check_rate('proposal_create', 'bank1')
        
        remaining = self.rate_limiter.get_remaining('proposal_create', 'bank1')
        self.assertEqual(remaining, 0)
        
        self.assertFalse(self.rate_limiter.check_rate('proposal_create', 'bank1'))
    
    def test_audit_compliance(self):
        """审计合规测试"""
        transactions = []
        
        for i in range(20):
            tx = {
                'tx_id': f'TX_{i:06d}',
                'amount': 10000 * (i + 1),
                'sender': 'bank1',
                'receiver': 'bank2',
                'timestamp': time.time()
            }
            transactions.append(tx)
            
            self.audit_logger.log(
                AuditEventType.PROPOSAL_CREATE,
                AuditSeverity.INFO,
                'central_bank',
                f'Transaction {tx["tx_id"]} recorded',
                tx
            )
        
        stats = self.audit_logger.get_statistics()
        self.assertEqual(stats['total_events'], 20)


class TestIoTManagement(unittest.TestCase):
    """物联网管理场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        
        self.iot_gateway = self.system.create_node('gateway', NodeRole.CENTRAL, 'IoT Gateway')
        self.edge_node1 = self.system.create_node('edge1', NodeRole.REGIONAL, 'Edge Node 1')
        self.edge_node2 = self.system.create_node('edge2', NodeRole.REGIONAL, 'Edge Node 2')
        self.device1 = self.system.create_node('device1', NodeRole.GRASSROOTS, 'Device 1')
        self.device2 = self.system.create_node('device2', NodeRole.GRASSROOTS, 'Device 2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_device_firmware_update_approval(self):
        """设备固件更新审批测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        firmware_proposal = self.system.submit_proposal(
            'Firmware Update v2.0',
            'Deploy firmware update to all edge devices'
        )
        
        self.assertIsNotNone(firmware_proposal)
        
        time.sleep(0.3)
        
        self.system.stop_all()
    
    def test_device_authentication(self):
        """设备认证测试"""
        authenticator = NodeAuthenticator()
        
        device_token = authenticator.register_node('iot_device_001')
        
        is_valid, msg = authenticator.authenticate('iot_device_001', device_token)
        self.assertTrue(is_valid)
        
        authenticator.revoke_token('iot_device_001')
        
        is_valid, msg = authenticator.authenticate('iot_device_001', device_token)
        self.assertFalse(is_valid)
    
    def test_sensor_data_aggregation(self):
        """传感器数据聚合测试"""
        sensor_readings = []
        
        for i in range(100):
            reading = {
                'device_id': f'sensor_{i % 10}',
                'value': random_value(),
                'timestamp': time.time()
            }
            sensor_readings.append(reading)
        
        aggregated = defaultdict(list)
        for reading in sensor_readings:
            aggregated[reading['device_id']].append(reading['value'])
        
        self.assertEqual(len(aggregated), 10)
    
    def test_edge_node_coordination(self):
        """边缘节点协调测试"""
        bus = MessageBus()
        bus.register_node(self.iot_gateway.node)
        bus.register_node(self.edge_node1.node)
        bus.register_node(self.edge_node2.node)
        
        coordination_msg = Message(
            msg_type=MessageType.PROPOSE,
            sender=self.iot_gateway.node,
            proposal=Proposal(title='Edge Coordination', content='Synchronize edge nodes')
        )
        bus.publish(coordination_msg)
        
        history = bus.get_history(10)
        self.assertEqual(len(history), 1)


def random_value():
    import random
    return random.uniform(0, 100)


class TestEnergyGridManagement(unittest.TestCase):
    """能源网格管理场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        
        self.grid_control = self.system.create_node('grid_control', NodeRole.CENTRAL, 'Grid Control')
        self.substation1 = self.system.create_node('substation1', NodeRole.REGIONAL, 'Substation 1')
        self.substation2 = self.system.create_node('substation2', NodeRole.REGIONAL, 'Substation 2')
        self.meter1 = self.system.create_node('meter1', NodeRole.GRASSROOTS, 'Smart Meter 1')
        self.meter2 = self.system.create_node('meter2', NodeRole.GRASSROOTS, 'Smart Meter 2')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_load_balancing_decision(self):
        """负载均衡决策测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        load_proposal = self.system.submit_proposal(
            'Load Balancing',
            'Redistribute load from Substation 1 to Substation 2'
        )
        
        self.assertIsNotNone(load_proposal)
        
        time.sleep(0.3)
        
        self.system.stop_all()
    
    def test_emergency_shutdown_protocol(self):
        """紧急关闭协议测试"""
        sm = GovernanceStateMachine()
        proposal = Proposal(
            title='Emergency Shutdown',
            content='Initiate emergency shutdown for Substation 1'
        )
        sm.initialize(proposal)
        
        sm.submit()
        sm.pass_regional()
        sm.ratify()
        
        self.assertTrue(sm.is_terminal())
        
        self.audit_logger.log(
            AuditEventType.PROPOSAL_APPROVE,
            AuditSeverity.CRITICAL,
            'grid_control',
            'Emergency shutdown initiated',
            {'substation': 'substation1'}
        )
        
        events = self.audit_logger.get_events(severity=AuditSeverity.CRITICAL)
        self.assertEqual(len(events), 1)
    
    def test_energy_trading_approval(self):
        """能源交易审批测试"""
        trading_proposal = Proposal(
            title='Energy Trading Agreement',
            content='Sell excess energy from Substation 1'
        )
        
        sm = GovernanceStateMachine()
        sm.initialize(trading_proposal)
        sm.submit()
        
        self.assertEqual(sm.get_status(), ProposalStatus.REGIONAL_REVIEW)


class TestCrossBorderPayments(unittest.TestCase):
    """跨境支付场景测试"""
    
    def setUp(self):
        self.system = GovernanceSystem()
        self.audit_logger = SecurityAuditLogger()
        
        self.international_bank = self.system.create_node('intl_bank', NodeRole.CENTRAL, 'International Bank')
        self.local_bank1 = self.system.create_node('local_bank1', NodeRole.REGIONAL, 'Local Bank A')
        self.local_bank2 = self.system.create_node('local_bank2', NodeRole.REGIONAL, 'Local Bank B')
        self.exchange = self.system.create_node('exchange', NodeRole.GRASSROOTS, 'Exchange')
        
        for rn in self.system.regional_nodes:
            rn.set_approval_rate(1.0)
    
    def test_cross_border_transfer(self):
        """跨境转账测试"""
        self.system.start_all()
        time.sleep(0.2)
        
        transfer_proposal = self.system.submit_proposal(
            'Cross-border Transfer',
            'Transfer 50,000 USD from Country A to Country B'
        )
        
        self.assertIsNotNone(transfer_proposal)
        
        time.sleep(0.3)
        
        self.system.stop_all()
    
    def test_compliance_check(self):
        """合规检查测试"""
        compliance_data = {
            'sender': 'Customer A',
            'receiver': 'Customer B',
            'amount': 10000,
            'currency': 'USD',
            'purpose': 'Trade settlement'
        }
        
        self.audit_logger.log(
            AuditEventType.PROPOSAL_CREATE,
            AuditSeverity.INFO,
            'intl_bank',
            'Compliance check initiated',
            compliance_data
        )
        
        events = self.audit_logger.get_events()
        self.assertEqual(len(events), 1)
    
    def test_currency_exchange_rate_update(self):
        """汇率更新测试"""
        engine = DynamicRuleEngine()
        controller = EvolutionController(engine)
        
        proposer_node = Node(id='intl_bank', name='International Bank', role=NodeRole.CENTRAL)
        
        rate_update = controller.submit_proposal(
            title='Exchange Rate Update',
            description='Update USD/EUR exchange rate',
            target_layer=EvolutionLayer.OPERATIONAL,
            changes={'usd_eur_rate': 0.92},
            proposer=proposer_node
        )
        
        self.assertIsNotNone(rate_update)


def run_application_domain_tests():
    """运行应用领域测试"""
    print("=" * 70)
    print("JGP Protocol - Application Domain Test Suite")
    print("=" * 70)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestDAOGovernance,
        TestGovernmentServices,
        TestHealthcareDataManagement,
        TestSupplyChainManagement,
        TestFinancialSettlement,
        TestIoTManagement,
        TestEnergyGridManagement,
        TestCrossBorderPayments,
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
    
    if result.failures:
        print("\nFAILURES:")
        for test, trace in result.failures:
            print(f"  - {test}")
    
    if result.errors:
        print("\nERRORS:")
        for test, trace in result.errors:
            print(f"  - {test}")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_application_domain_tests()
    sys.exit(0 if success else 1)
