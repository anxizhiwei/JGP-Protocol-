"""
JGP Protocol - 测试套件
"""
import sys
import os
import unittest

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType
)
from src.state_machine import (
    GovernanceStateMachine, InvalidTransitionError
)
from src.consensus import ConsensusEngine
from src.bus import MessageBus


class TestModels(unittest.TestCase):
    """模型测试"""

    def test_node_creation(self):
        """测试节点创建"""
        node = Node(
            id="test-node-1",
            name="Test Node",
            role=NodeRole.REGIONAL,
            region="Beijing"
        )
        self.assertEqual(node.id, "test-node-1")
        self.assertEqual(node.name, "Test Node")
        self.assertEqual(node.role, NodeRole.REGIONAL)

    def test_node_weight(self):
        """测试节点权重"""
        central = Node(id="c1", name="Central", role=NodeRole.CENTRAL)
        regional = Node(id="r1", name="Regional", role=NodeRole.REGIONAL)
        grassroots = Node(id="g1", name="Grassroots", role=NodeRole.GRASSROOTS)

        self.assertEqual(central.weight, 100)
        self.assertEqual(regional.weight, 10)
        self.assertEqual(grassroots.weight, 1)

    def test_proposal_creation(self):
        """测试提案创建"""
        proposer = Node(id="g1", name="Grassroots", role=NodeRole.GRASSROOTS)
        proposal = Proposal(
            title="Test Proposal",
            content="Test content",
            proposer=proposer
        )
        self.assertEqual(proposal.title, "Test Proposal")
        self.assertEqual(proposal.status, ProposalStatus.DRAFT)

    def test_vote(self):
        """测试投票"""
        voter = Node(id="r1", name="Regional", role=NodeRole.REGIONAL)
        vote = Vote(
            proposal_id="proposal-1",
            voter=voter,
            decision=VoteDecision.APPROVE,
            reason="Good proposal"
        )
        self.assertEqual(vote.decision, VoteDecision.APPROVE)
        self.assertEqual(vote.voter.weight, 10)  # regional weight


class TestStateMachine(unittest.TestCase):
    """状态机测试"""

    def test_valid_transitions(self):
        """测试有效状态转换"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")
        sm.initialize(proposal)

        # DRAFT -> REGIONAL_REVIEW
        self.assertEqual(sm.submit(), ProposalStatus.REGIONAL_REVIEW)

        # REGIONAL_REVIEW -> CENTRAL_REVIEW
        self.assertEqual(sm.pass_regional(), ProposalStatus.CENTRAL_REVIEW)

        # CENTRAL_REVIEW -> PASSED
        self.assertEqual(sm.ratify(), ProposalStatus.PASSED)

    def test_invalid_transition(self):
        """测试无效状态转换"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")
        sm.initialize(proposal)

        # 尝试非法转换：DRAFT -> PASSED
        with self.assertRaises(InvalidTransitionError):
            sm.ratify()

    def test_reject_transitions(self):
        """测试拒绝转换"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")
        sm.initialize(proposal)

        # 提交
        sm.submit()

        # 区域否决
        self.assertEqual(sm.reject_regional(), ProposalStatus.REJECTED)

    def test_veto_transition(self):
        """测试否决转换"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")
        sm.initialize(proposal)

        # 提交 -> 区域通过 -> 中央否决
        sm.submit()
        sm.pass_regional()
        self.assertEqual(sm.veto(), ProposalStatus.VETOED)

    def test_terminal_state(self):
        """测试终态"""
        sm = GovernanceStateMachine()
        proposal = Proposal(title="Test", content="Test")
        sm.initialize(proposal)

        # 完整流程到终态
        sm.submit()
        sm.pass_regional()
        sm.ratify()

        self.assertTrue(sm.is_terminal())
        self.assertEqual(sm.get_status(), ProposalStatus.PASSED)


class TestConsensus(unittest.TestCase):
    """共识引擎测试"""

    def setUp(self):
        """设置测试"""
        self.engine = ConsensusEngine()

    def test_weighted_vote_calculation(self):
        """测试加权投票计算"""
        votes = [
            Vote("p1", Node(id="c1", name="C1", role=NodeRole.CENTRAL), VoteDecision.APPROVE),
            Vote("p1", Node(id="r1", name="R1", role=NodeRole.REGIONAL), VoteDecision.APPROVE),
            Vote("p1", Node(id="r2", name="R2", role=NodeRole.REGIONAL), VoteDecision.REJECT),
            Vote("p1", Node(id="g1", name="G1", role=NodeRole.GRASSROOTS), VoteDecision.APPROVE),
        ]

        result = self.engine.calculate_weight(votes)
        # 100 (central) + 10 (regional approve) - 10 (regional reject) + 1 (grassroots) = 101
        self.assertEqual(result['approve'], 111)  # 100 + 10 + 1
        self.assertEqual(result['reject'], 10)  # 10

    def test_regional_consensus(self):
        """测试区域共识"""
        proposal = Proposal(title="Test", content="Test")

        regional_nodes = [
            Node(id="r1", name="R1", role=NodeRole.REGIONAL),
            Node(id="r2", name="R2", role=NodeRole.REGIONAL),
            Node(id="r3", name="R3", role=NodeRole.REGIONAL),
        ]

        # 添加赞成票
        for node in regional_nodes[:2]:  # 2/3 赞成
            vote = Vote(proposal.id, node, VoteDecision.APPROVE)
            proposal.add_vote(vote)

        result = self.engine.check_regional_consensus(proposal, regional_nodes)

        self.assertTrue(result.reached)
        self.assertEqual(result.tier, "regional")

    def test_regional_rejection(self):
        """测试区域拒绝"""
        proposal = Proposal(title="Test", content="Test")

        regional_nodes = [
            Node(id="r1", name="R1", role=NodeRole.REGIONAL),
            Node(id="r2", name="R2", role=NodeRole.REGIONAL),
            Node(id="r3", name="R3", role=NodeRole.REGIONAL),
        ]

        # 1/3 赞成，不足50%
        vote = Vote(proposal.id, regional_nodes[0], VoteDecision.APPROVE)
        proposal.add_vote(vote)

        result = self.engine.check_regional_consensus(proposal, regional_nodes)

        self.assertFalse(result.reached)


class TestMessageBus(unittest.TestCase):
    """消息总线测试"""

    def setUp(self):
        """设置测试"""
        self.bus = MessageBus()

    def test_register_node(self):
        """测试节点注册"""
        node = Node(id="test-1", name="Test", role=NodeRole.GRASSROOTS)
        self.bus.register_node(node)

    def test_publish_subscribe(self):
        """测试发布订阅"""
        node = Node(id="test-1", name="Test", role=NodeRole.GRASSROOTS)
        self.bus.register_node(node)

        received = []

        def callback(msg):
            received.append(msg)

        self.bus.subscribe(MessageType.PROPOSE, callback)

        proposal = Proposal(title="Test", content="Test")
        message = Message(
            msg_type=MessageType.PROPOSE,
            sender=node,
            proposal=proposal
        )
        self.bus.publish(message)

        self.assertEqual(len(received), 1)


def run_tests():
    """运行所有测试"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestModels))
    suite.addTests(loader.loadTestsFromTestCase(TestStateMachine))
    suite.addTests(loader.loadTestsFromTestCase(TestConsensus))
    suite.addTests(loader.loadTestsFromTestCase(TestMessageBus))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
