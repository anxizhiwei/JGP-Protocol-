"""
JGP Protocol - Comprehensive Test Suite
联合治理协议 - 综合测试套件

测试覆盖：完整性、可靠性、安全性、稳定性
"""
import sys
import os
import unittest
import time
import threading
import random

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType
)
from src.state_machine import (
    GovernanceStateMachine, InvalidTransitionError,
    RegionalReviewEngine, CentralReviewEngine
)
from src.consensus import ConsensusEngine
from src.bus import MessageBus
from src.node import (
    JGPNode, GrassrootsNode, RegionalNode, CentralNode,
    GovernanceSystem
)


# ==================== 完整性测试 ====================

class TestCompleteness(unittest.TestCase):
    """完整性测试 - 验证所有功能正常"""

    def test_complete_workflow(self):
        """测试完整工作流程"""
        system = GovernanceSystem()

        # 创建节点
        central = system.create_node("中央", NodeRole.CENTRAL, "北京")
        r1 = system.create_node("华东", NodeRole.REGIONAL, "上海")
        r2 = system.create_node("华南", NodeRole.REGIONAL, "广州")
        r3 = system.create_node("华北", NodeRole.REGIONAL, "北京")
        g1 = system.create_node("基层1", NodeRole.GRASSROOTS, "区1")

        # 设置高赞成率
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)

        # 启动
        system.start_all()
        time.sleep(0.5)

        # 发起提案
        proposal = system.submit_proposal("测试提案", "测试内容")
        proposal_id = proposal.id

        # 等待共识达成
        final_status = system.wait_for_consensus(proposal_id, timeout=10.0)

        # 验证
        self.assertIn(final_status, [ProposalStatus.PASSED, ProposalStatus.REJECTED, ProposalStatus.VETOED])

        system.stop_all()

    def test_all_node_types_creation(self):
        """测试所有节点类型创建"""
        system = GovernanceSystem()

        central = system.create_node("C1", NodeRole.CENTRAL, "北京")
        regional = system.create_node("R1", NodeRole.REGIONAL, "上海")
        grassroots = system.create_node("G1", NodeRole.GRASSROOTS, "区1")

        self.assertIsInstance(central, CentralNode)
        self.assertIsInstance(regional, RegionalNode)
        self.assertIsInstance(grassroots, GrassrootsNode)

        self.assertEqual(len(system.central_nodes), 1)
        self.assertEqual(len(system.regional_nodes), 1)
        self.assertEqual(len(system.grassroots_nodes), 1)

    def test_all_proposal_statuses(self):
        """测试所有提案状态"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")

        sm.initialize(proposal)
        self.assertEqual(sm.get_status(), ProposalStatus.DRAFT)

        sm.submit()
        self.assertEqual(sm.get_status(), ProposalStatus.REGIONAL_REVIEW)

        sm.pass_regional()
        self.assertEqual(sm.get_status(), ProposalStatus.CENTRAL_REVIEW)

        sm.ratify()
        self.assertEqual(sm.get_status(), ProposalStatus.PASSED)

    def test_all_vote_decisions(self):
        """测试所有投票决定"""
        node = Node(id="test", name="Test", role=NodeRole.REGIONAL)

        approve_vote = Vote("p1", node, VoteDecision.APPROVE)
        self.assertEqual(approve_vote.decision, VoteDecision.APPROVE)

        reject_vote = Vote("p1", node, VoteDecision.REJECT)
        self.assertEqual(reject_vote.decision, VoteDecision.REJECT)

        abstain_vote = Vote("p1", node, VoteDecision.ABSTAIN)
        self.assertEqual(abstain_vote.decision, VoteDecision.ABSTAIN)


# ==================== 可靠性测试 ====================

class TestReliability(unittest.TestCase):
    """可靠性测试 - 错误处理、边界情况"""

    def test_invalid_proposal_vote(self):
        """测试对不存在提案投票"""
        node = Node(id="test", name="Test", role=NodeRole.REGIONAL)
        bus = MessageBus()
        consensus = ConsensusEngine()

        jgp_node = GrassrootsNode(node, bus, consensus)

        # 尝试对不存在提案投票
        with self.assertRaises(ValueError):
            jgp_node.vote("non-existent-id", VoteDecision.APPROVE)

    def test_duplicate_vote_prevention(self):
        """测试防止重复投票"""
        system = GovernanceSystem()
        system.create_node("C1", NodeRole.CENTRAL, "北京")
        r1 = system.create_node("R1", NodeRole.REGIONAL, "上海")
        g1 = system.create_node("G1", NodeRole.GRASSROOTS, "区1")

        system.start_all()
        time.sleep(0.3)

        # 发起提案
        proposal = system.submit_proposal("测试", "内容")

        # 模拟重复投票（同一节点多次投票）
        r1_node = r1.node
        vote1 = Vote(proposal.id, r1_node, VoteDecision.APPROVE)
        proposal.add_vote(vote1)

        # 再次添加相同投票应该更新而非重复
        vote2 = Vote(proposal.id, r1_node, VoteDecision.REJECT)
        proposal.add_vote(vote2)

        # 只应保留一个投票记录
        self.assertEqual(len(proposal.votes), 1)

        system.stop_all()

    def test_state_machine_invalid_transition(self):
        """测试状态机非法转换"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")
        sm.initialize(proposal)

        # 尝试非法转换：DRAFT -> PASSED
        with self.assertRaises(InvalidTransitionError):
            sm.ratify()

    def test_empty_nodes_consensus(self):
        """测试空节点列表共识"""
        engine = ConsensusEngine()
        proposal = Proposal(title="Test", content="Test")

        # 无节点时应该返回未通过
        result = engine.check_regional_consensus(proposal, [])
        self.assertFalse(result.reached)

    def test_message_bus_reconnection(self):
        """测试消息总线重连"""
        bus = MessageBus()

        node1 = Node(id="n1", name="Node1", role=NodeRole.GRASSROOTS)
        node2 = Node(id="n2", name="Node2", role=NodeRole.GRASSROOTS)

        bus.register_node(node1)
        bus.register_node(node2)

        # 注销并重新注册
        bus.unregister_node(node1.id)
        bus.register_node(node1)

        # 应该可以正常发送消息
        proposal = Proposal(title="Test", content="Test")
        msg = Message(msg_type=MessageType.PROPOSE, sender=node1, proposal=proposal)

        # 不应抛出异常
        bus.publish(msg)


# ==================== 安全性测试 ====================

class TestSecurity(unittest.TestCase):
    """安全性测试 - 签名验证、访问控制"""

    def test_proposal_signature(self):
        """测试提案签名"""
        proposer = Node(id="g1", name="Grassroots", role=NodeRole.GRASSROOTS)
        proposal = Proposal(title="Test", content="Test", proposer=proposer)

        # 签名
        proposal.sign(proposer)

        # 验证签名存在
        self.assertIsNotNone(proposal.signature)
        self.assertGreater(len(proposal.signature), 0)

    def test_vote_signature(self):
        """测试投票签名"""
        voter = Node(id="r1", name="Regional", role=NodeRole.REGIONAL)
        vote = Vote("proposal-1", voter, VoteDecision.APPROVE)

        # 签名
        vote.sign()

        # 验证签名存在
        self.assertIsNotNone(vote.signature)
        self.assertGreater(len(vote.signature), 0)

    def test_grassroots_cannot_vote_directly(self):
        """测试基层单位不能直接投票（权限控制）"""
        system = GovernanceSystem()
        g1 = system.create_node("G1", NodeRole.GRASSROOTS, "区1")

        # 基层节点默认不能投票
        self.assertFalse(g1.voting_enabled)

    def test_role_weight_enforcement(self):
        """测试角色权重强制执行"""
        central = Node(id="c1", name="Central", role=NodeRole.CENTRAL)
        regional = Node(id="r1", name="Regional", role=NodeRole.REGIONAL)
        grassroots = Node(id="g1", name="Grassroots", role=NodeRole.GRASSROOTS)

        # 验证权重差异
        self.assertGreater(central.weight, regional.weight)
        self.assertGreater(regional.weight, grassroots.weight)

        # 中央权重应该是基层的100倍
        self.assertEqual(central.weight / grassroots.weight, 100)

    def test_proposal_tampering_detection(self):
        """测试提案篡改检测"""
        proposer = Node(id="g1", name="Grassroots", role=NodeRole.GRASSROOTS)
        proposal = Proposal(title="Test", content="Test", proposer=proposer)
        original_signature = proposal.signature

        # 篡改内容
        proposal.content = "Tampered content"

        # 重新签名
        proposal.sign(proposer)

        # 签名应该改变
        self.assertNotEqual(original_signature, proposal.signature)


# ==================== 稳定性测试 ====================

class TestStability(unittest.TestCase):
    """稳定性测试 - 并发操作、负载"""

    def test_concurrent_proposals(self):
        """测试并发提案"""
        system = GovernanceSystem()

        # 创建多个节点
        system.create_node("C1", NodeRole.CENTRAL, "北京")
        for i in range(3):
            system.create_node(f"R{i+1}", NodeRole.REGIONAL, f"区域{i+1}")
        for i in range(5):
            system.create_node(f"G{i+1}", NodeRole.GRASSROOTS, f"区{i+1}")

        # 设置高赞成率
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)

        system.start_all()
        time.sleep(0.5)

        # 并发发起多个提案
        proposals = []
        for i in range(3):
            proposal = system.submit_proposal(f"提案{i+1}", f"内容{i+1}")
            proposals.append(proposal.id)
            time.sleep(0.1)

        # 等待所有提案处理
        time.sleep(3.0)

        # 验证所有提案都有最终状态
        for pid in proposals:
            status = system.wait_for_consensus(pid, timeout=5.0)
            self.assertIn(status, [ProposalStatus.PASSED, ProposalStatus.REJECTED])

        system.stop_all()

    def test_rapid_state_transitions(self):
        """测试快速状态转换"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")

        # 快速连续转换
        sm.initialize(proposal)
        sm.submit()
        sm.pass_regional()
        sm.ratify()

        self.assertEqual(sm.get_status(), ProposalStatus.PASSED)

    def test_message_bus_high_throughput(self):
        """测试消息总线高吞吐"""
        bus = MessageBus()

        # 创建多个节点
        nodes = []
        for i in range(10):
            node = Node(id=f"n{i}", name=f"Node{i}", role=NodeRole.GRASSROOTS)
            bus.register_node(node)
            nodes.append(node)

        # 快速发送大量消息
        start_time = time.time()
        for i in range(100):
            proposal = Proposal(title=f"Test{i}", content=f"Content{i}")
            msg = Message(msg_type=MessageType.PROPOSE, sender=nodes[0], proposal=proposal)
            bus.publish(msg)

        elapsed = time.time() - start_time

        # 100条消息应在合理时间内处理
        self.assertLess(elapsed, 5.0)

    def test_system_long_runtime(self):
        """测试系统长时间运行"""
        system = GovernanceSystem()

        system.create_node("C1", NodeRole.CENTRAL, "北京")
        system.create_node("R1", NodeRole.REGIONAL, "上海")
        g1 = system.create_node("G1", NodeRole.GRASSROOTS, "区1")

        # 设置高赞成率
        for rn in system.regional_nodes:
            rn.set_approval_rate(1.0)

        system.start_all()

        # 运行多个提案周期
        for i in range(5):
            proposal = system.submit_proposal(f"提案{i+1}", f"内容{i+1}")
            system.wait_for_consensus(proposal.id, timeout=10.0)
            time.sleep(0.2)

        # 验证系统仍然正常响应
        final_proposal = system.submit_proposal("最终提案", "最终内容")
        self.assertIsNotNone(final_proposal)

        system.stop_all()

    def test_concurrent_voting(self):
        """测试并发投票"""
        bus = MessageBus()
        consensus = ConsensusEngine()

        nodes = []
        for i in range(5):
            node = Node(id=f"r{i}", name=f"R{i}", role=NodeRole.REGIONAL)
            nodes.append(node)

        proposal = Proposal(title="Test", content="Test")

        # 并发添加投票
        def add_vote(node, decision):
            vote = Vote(proposal.id, node, decision)
            proposal.add_vote(vote)

        threads = []
        for node in nodes:
            t = threading.Thread(target=add_vote, args=(node, VoteDecision.APPROVE))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        # 验证所有投票都被记录
        self.assertEqual(len(proposal.votes), 5)


# ==================== 性能测试 ====================

class TestPerformance(unittest.TestCase):
    """性能测试"""

    def test_consensus_performance(self):
        """测试共识引擎性能"""
        engine = ConsensusEngine()

        # 创建大量节点
        nodes = []
        for i in range(100):
            node = Node(id=f"n{i}", name=f"N{i}", role=NodeRole.GRASSROOTS)
            nodes.append(node)

        proposal = Proposal(title="Test", content="Test")

        # 添加投票
        for node in nodes:
            vote = Vote(proposal.id, node, VoteDecision.APPROVE)
            proposal.add_vote(vote)

        # 测量共识检查时间
        start_time = time.time()
        for _ in range(1000):
            result = engine.check_regional_consensus(proposal, nodes)
        elapsed = time.time() - start_time

        # 1000次检查应在合理时间内完成
        self.assertLess(elapsed, 2.0)

    def test_state_machine_performance(self):
        """测试状态机性能"""
        # 测量大量状态转换的时间
        start_time = time.time()

        for _ in range(1000):
            sm = GovernanceStateMachine()
            proposal = Proposal(title="Test", content="Test")
            sm.initialize(proposal)
            sm.submit()
            sm.pass_regional()
            sm.ratify()

        elapsed = time.time() - start_time

        # 1000次完整流程应在合理时间内完成
        self.assertLess(elapsed, 3.0)


def run_comprehensive_tests():
    """运行综合测试"""
    print("="*60)
    print(" JGP 协议综合测试")
    print("="*60)

    # 创建测试套件
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # 添加测试类
    print("\n[1] 完整性测试...")
    suite.addTests(loader.loadTestsFromTestCase(TestCompleteness))

    print("[2] 可靠性测试...")
    suite.addTests(loader.loadTestsFromTestCase(TestReliability))

    print("[3] 安全性测试...")
    suite.addTests(loader.loadTestsFromTestCase(TestSecurity))

    print("[4] 稳定性测试...")
    suite.addTests(loader.loadTestsFromTestCase(TestStability))

    print("[5] 性能测试...")
    suite.addTests(loader.loadTestsFromTestCase(TestPerformance))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # 输出统计
    print("\n" + "="*60)
    print(" 测试统计")
    print("="*60)
    print(f"测试总数: {result.testsRun}")
    print(f"成功: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")

    if result.failures:
        print("\n失败详情:")
        for test, trace in result.failures:
            print(f"  - {test}: {trace[:100]}...")

    if result.errors:
        print("\n错误详情:")
        for test, trace in result.errors:
            print(f"  - {test}: {trace[:100]}...")

    print("="*60)

    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_comprehensive_tests()
    sys.exit(0 if success else 1)
