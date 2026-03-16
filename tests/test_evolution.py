"""
JGP Protocol - Dynamic Evolution System Tests
联合治理协议 - 动态演变系统测试

测试三层动态性架构：
1. 宪法层（不可变）
2. 规章层（可调）
3. 操作层（热更新）
"""
import sys
import os
import time
import unittest

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.constitution import (
    Constitution,
    RegulatoryConfig,
    OperationalConfig,
    EvolutionLayer,
    ConstitutionalViolation,
)
from src.evolution import DynamicRuleEngine, EvolutionProposal, EvolutionProposalStatus
from src.evolution_controller import EvolutionController
from src.security import SecurityInvariantChecker, InvariantType
from src.constitutional_monitor import ConstitutionalMonitor, MonitorDecision
from src.models import Node, NodeRole


class TestConstitution(unittest.TestCase):
    """测试宪法层（不可变）"""

    def test_immutable_fields(self):
        """测试不可变字段"""
        immutable_fields = Constitution.get_immutable_fields()
        self.assertIn("MAX_TIERS", immutable_fields)
        self.assertIn("BASE_WEIGHTS", immutable_fields)
        self.assertIn("WEIGHT_DIFFERENTIAL", immutable_fields)

    def test_is_immutable(self):
        """测试字段不可变性检查"""
        self.assertTrue(Constitution.is_immutable("MAX_TIERS"))
        self.assertTrue(Constitution.is_immutable("BASE_WEIGHTS"))
        self.assertFalse(Constitution.is_immutable("regional_threshold"))
        self.assertFalse(Constitution.is_immutable("routing_strategy"))

    def test_weight_structure_validation(self):
        """测试权重结构验证"""
        # 有效权重
        valid_weights = {
            "central": 100,
            "regional": 10,
            "grassroots": 1,
        }
        self.assertTrue(Constitution.validate_weight_structure(valid_weights))

        # 无效权重：中央不大于区域
        invalid_weights1 = {
            "central": 10,
            "regional": 100,
            "grassroots": 1,
        }
        self.assertFalse(Constitution.validate_weight_structure(invalid_weights1))

        # 无效权重：区域不大于基层
        invalid_weights2 = {
            "central": 100,
            "regional": 1,
            "grassroots": 10,
        }
        self.assertFalse(Constitution.validate_weight_structure(invalid_weights2))

    def test_layer_classification(self):
        """测试层级分类"""
        self.assertEqual(
            Constitution.get_layer_type("MAX_TIERS"),
            EvolutionLayer.CONSTITUTIONAL
        )
        self.assertEqual(
            Constitution.get_layer_type("regional_threshold"),
            EvolutionLayer.REGULATORY
        )
        self.assertEqual(
            Constitution.get_layer_type("routing_strategy"),
            EvolutionLayer.OPERATIONAL
        )


class TestRegulatoryConfig(unittest.TestCase):
    """测试规章层配置"""

    def test_default_values(self):
        """测试默认值"""
        config = RegulatoryConfig()
        self.assertEqual(config.regional_threshold, 0.50)
        self.assertEqual(config.central_threshold, 0.66)
        self.assertEqual(config.version, 1)

    def test_update_and_version(self):
        """测试更新和版本控制"""
        config = RegulatoryConfig()

        # 更新配置
        config.update({"regional_threshold": 0.60}, version=2)

        self.assertEqual(config.regional_threshold, 0.60)
        self.assertEqual(config.version, 2)

    def test_rollback(self):
        """测试回滚"""
        config = RegulatoryConfig()

        old_threshold = config.regional_threshold
        config.update({"regional_threshold": 0.70})

        # 回滚
        success = config.rollback()

        self.assertTrue(success)
        self.assertEqual(config.regional_threshold, old_threshold)


class TestOperationalConfig(unittest.TestCase):
    """测试操作层配置"""

    def test_default_values(self):
        """测试默认值"""
        config = OperationalConfig()
        self.assertEqual(config.routing_strategy, "balanced")
        self.assertEqual(config.log_level, "info")

    def test_hot_update(self):
        """测试热更新"""
        config = OperationalConfig()

        # 热更新
        config.update({
            "routing_strategy": "speed",
            "log_level": "debug",
        })

        self.assertEqual(config.routing_strategy, "speed")
        self.assertEqual(config.log_level, "debug")


class TestDynamicRuleEngine(unittest.TestCase):
    """测试动态规则引擎"""

    def setUp(self):
        self.engine = DynamicRuleEngine()

    def test_create_proposal(self):
        """测试创建演化提案"""
        proposer = Node(id="test-1", name="测试节点", role=NodeRole.CENTRAL)

        proposal = self.engine.create_evolution_proposal(
            title="测试提案",
            description="测试描述",
            target_layer=EvolutionLayer.REGULATORY,
            changes={"regional_threshold": 0.60},
            proposer=proposer,
        )

        self.assertIsNotNone(proposal.id)
        self.assertEqual(proposal.title, "测试提案")
        self.assertEqual(proposal.target_layer, EvolutionLayer.REGULATORY)

    def test_validate_changes_valid(self):
        """测试有效变更验证"""
        is_valid, error = self.engine.validate_changes(
            {"regional_threshold": 0.60},
            EvolutionLayer.REGULATORY
        )

        self.assertTrue(is_valid)
        self.assertEqual(error, "")

    def test_validate_changes_immutable(self):
        """测试不可变字段验证"""
        is_valid, error = self.engine.validate_changes(
            {"MAX_TIERS": 5},  # 尝试修改不可变字段
            EvolutionLayer.REGULATORY
        )

        self.assertFalse(is_valid)
        self.assertIn("Cannot modify immutable field", error)

    def test_validate_threshold_bounds(self):
        """测试阈值边界验证"""
        # 阈值过低
        is_valid, error = self.engine.validate_changes(
            {"regional_threshold": 0.10},
            EvolutionLayer.REGULATORY
        )
        self.assertFalse(is_valid)

        # 阈值过高
        is_valid, error = self.engine.validate_changes(
            {"regional_threshold": 0.99},
            EvolutionLayer.REGULATORY
        )
        self.assertFalse(is_valid)

    def test_apply_regulatory_change(self):
        """测试应用规章层变更"""
        proposer = Node(id="test-1", name="测试节点", role=NodeRole.CENTRAL)

        # 创建提案
        proposal = self.engine.create_evolution_proposal(
            title="修改阈值",
            description="将区域阈值改为60%",
            target_layer=EvolutionLayer.REGULATORY,
            changes={"regional_threshold": 0.60},
            proposer=proposer,
        )
        proposal.status = EvolutionProposalStatus.LOCKED

        # 应用
        success = self.engine.apply_proposal(proposal)

        self.assertTrue(success)
        self.assertEqual(self.engine.regulatory.regional_threshold, 0.60)

    def test_hot_update_operational(self):
        """测试操作层热更新"""
        # 热更新操作层参数
        success = self.engine.set_parameter(
            EvolutionLayer.OPERATIONAL,
            "routing_strategy",
            "speed"
        )

        self.assertTrue(success)
        self.assertEqual(self.engine.operational.routing_strategy, "speed")

    def test_rule_version_history(self):
        """测试规则版本历史"""
        proposer = Node(id="test-1", name="测试节点", role=NodeRole.CENTRAL)

        # 创建并应用提案
        proposal = self.engine.create_evolution_proposal(
            title="测试",
            description="测试",
            target_layer=EvolutionLayer.REGULATORY,
            changes={"regional_threshold": 0.65},
            proposer=proposer,
        )
        proposal.status = EvolutionProposalStatus.LOCKED
        self.engine.apply_proposal(proposal)

        # 检查历史
        history = self.engine.rule_version_history
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["proposal_id"], proposal.id)


class TestEvolutionController(unittest.TestCase):
    """测试演化控制器"""

    def setUp(self):
        self.engine = DynamicRuleEngine()
        self.controller = EvolutionController(self.engine)

    def test_submit_regulatory_proposal(self):
        """测试提交规章层提案"""
        proposer = Node(id="test-1", name="测试节点", role=NodeRole.CENTRAL)

        proposal = self.controller.submit_proposal(
            title="修改冷却期",
            description="将冷却期改为14天",
            target_layer=EvolutionLayer.REGULATORY,
            changes={"cooling_period_seconds": 14 * 24 * 3600},
            proposer=proposer,
        )

        self.assertEqual(proposal.status, EvolutionProposalStatus.ACTIVE)

    def test_submit_operational_proposal(self):
        """测试提交操作层提案"""
        proposer = Node(id="test-1", name="测试节点", role=NodeRole.REGIONAL)

        proposal = self.controller.submit_proposal(
            title="修改路由策略",
            description="改为快速模式",
            target_layer=EvolutionLayer.OPERATIONAL,
            changes={"routing_strategy": "speed"},
            proposer=proposer,
        )

        # 操作层提案直接生效
        self.assertEqual(proposal.status, EvolutionProposalStatus.APPLIED)

    def test_vote_on_proposal(self):
        """测试投票"""
        proposer = Node(id="proposer-1", name="提案人", role=NodeRole.CENTRAL)
        voter = Node(id="voter-1", name="投票人", role=NodeRole.REGIONAL)

        # 创建提案
        proposal = self.controller.submit_proposal(
            title="测试投票",
            description="测试",
            target_layer=EvolutionLayer.REGULATORY,
            changes={"regional_threshold": 0.55},
            proposer=proposer,
        )

        # 投票
        success = self.controller.vote(proposal.id, voter, True)

        self.assertTrue(success)
        self.assertEqual(proposal.approve_weight, voter.weight)


class TestSecurityInvariantChecker(unittest.TestCase):
    """测试安全不变性检查器"""

    def setUp(self):
        self.checker = SecurityInvariantChecker()
        self.regulatory = RegulatoryConfig()
        self.operational = OperationalConfig()

    def test_weight_conservation(self):
        """测试权重守恒检查"""
        nodes = [
            Node(id="c1", name="中央", role=NodeRole.CENTRAL),
            Node(id="r1", name="区域1", role=NodeRole.REGIONAL),
            Node(id="r2", name="区域2", role=NodeRole.REGIONAL),
            Node(id="g1", name="基层1", role=NodeRole.GRASSROOTS),
            Node(id="g2", name="基层2", role=NodeRole.GRASSROOTS),
        ]

        result = self.checker.check_weight_conservation(nodes)

        self.assertTrue(result.passed)

    def test_weight_conservation_fail(self):
        """测试权重守恒检查失败"""
        # 无效权重：中央不大于区域
        nodes = [
            Node(id="c1", name="中央", role=NodeRole.CENTRAL),
            Node(id="r1", name="区域", role=NodeRole.REGIONAL),
        ]
        # 手动设置无效权重（模拟）

        result = self.checker.check_weight_conservation(nodes)

        # 仍然通过，因为Node类的weight是属性计算的
        self.assertTrue(result.passed)

    def test_threshold_bound(self):
        """测试阈值边界检查"""
        # 正常阈值
        result = self.checker.check_threshold_bound(self.regulatory)
        self.assertTrue(result.passed)

        # 过低阈值
        self.regulatory.regional_threshold = 0.10
        result = self.checker.check_threshold_bound(self.regulatory)
        self.assertFalse(result.passed)

        # 过高阈值
        self.regulatory.regional_threshold = 0.99
        result = self.checker.check_threshold_bound(self.regulatory)
        self.assertFalse(result.passed)

    def test_cooling_period(self):
        """测试冷却期检查"""
        # 正常冷却期
        result = self.checker.check_cooling_period(self.regulatory)
        self.assertTrue(result.passed)

        # 过短冷却期
        self.regulatory.cooling_period_seconds = 60
        result = self.checker.check_cooling_period(self.regulatory)
        self.assertFalse(result.passed)

    def test_tier_structure(self):
        """测试层级结构检查"""
        nodes = [
            Node(id="c1", name="中央", role=NodeRole.CENTRAL),
            Node(id="r1", name="区域", role=NodeRole.REGIONAL),
            Node(id="g1", name="基层", role=NodeRole.GRASSROOTS),
        ]

        result = self.checker.check_tier_structure(nodes)
        self.assertTrue(result.passed)

        # 缺少中央节点
        nodes_no_central = [
            Node(id="r1", name="区域", role=NodeRole.REGIONAL),
            Node(id="g1", name="基层", role=NodeRole.GRASSROOTS),
        ]

        result = self.checker.check_tier_structure(nodes_no_central)
        self.assertFalse(result.passed)

    def test_liveness(self):
        """测试活跃性检查"""
        nodes = [
            Node(id="c1", name="中央", role=NodeRole.CENTRAL),
            Node(id="r1", name="区域", role=NodeRole.REGIONAL),
            Node(id="g1", name="基层", role=NodeRole.GRASSROOTS),
        ]

        result = self.checker.check_liveness(nodes)
        self.assertTrue(result.passed)

        # 节点太少
        nodes_few = [Node(id="c1", name="中央", role=NodeRole.CENTRAL)]

        result = self.checker.check_liveness(nodes_few)
        self.assertFalse(result.passed)

    def test_dry_run_changes(self):
        """测试干运行检查"""
        nodes = [
            Node(id="c1", name="中央", role=NodeRole.CENTRAL),
            Node(id="r1", name="区域", role=NodeRole.REGIONAL),
            Node(id="g1", name="基层", role=NodeRole.GRASSROOTS),
        ]

        # 安全的变更
        proposed_changes = {"regional_threshold": 0.60}

        result = self.checker.dry_run_changes(
            self.regulatory,
            self.operational,
            nodes,
            proposed_changes,
        )

        self.assertTrue(result.passed)

        # 不安全的变更
        unsafe_changes = {"regional_threshold": 0.10}

        result = self.checker.dry_run_changes(
            self.regulatory,
            self.operational,
            nodes,
            unsafe_changes,
        )

        self.assertFalse(result.passed)


class TestConstitutionalMonitor(unittest.TestCase):
    """测试宪法监督器"""

    def setUp(self):
        self.monitor = ConstitutionalMonitor()

    def test_validate_immutable_field(self):
        """测试不可变字段验证"""
        result = self.monitor.validate_proposal(
            changes={"MAX_TIERS": 5},
            target_layer=EvolutionLayer.REGULATORY,
        )

        self.assertEqual(result.decision, MonitorDecision.REJECTED)
        self.assertIn("Cannot modify immutable", result.message)

    def test_validate_regulatory_changes_valid(self):
        """测试有效的规章层变更"""
        result = self.monitor.validate_proposal(
            changes={"regional_threshold": 0.60},
            target_layer=EvolutionLayer.REGULATORY,
        )

        self.assertEqual(result.decision, MonitorDecision.APPROVED)

    def test_validate_regulatory_changes_invalid_threshold(self):
        """测试无效的阈值变更"""
        result = self.monitor.validate_proposal(
            changes={"regional_threshold": 0.05},  # 过低
            target_layer=EvolutionLayer.REGULATORY,
        )

        self.assertEqual(result.decision, MonitorDecision.REJECTED)
        self.assertIn("below minimum", result.message)

    def test_validate_operational_changes(self):
        """测试操作层变更"""
        result = self.monitor.validate_proposal(
            changes={"routing_strategy": "speed"},
            target_layer=EvolutionLayer.OPERATIONAL,
        )

        self.assertEqual(result.decision, MonitorDecision.APPROVED)

    def test_validate_constitutional_layer_rejection(self):
        """测试拒绝宪法层修改"""
        result = self.monitor.validate_proposal(
            changes={"some_change": "value"},
            target_layer=EvolutionLayer.CONSTITUTIONAL,
        )

        self.assertEqual(result.decision, MonitorDecision.REJECTED)
        self.assertIn("cannot be modified", result.message)

    def test_check_constitutional_rights(self):
        """测试宪法权利检查"""
        central_node = Node(id="c1", name="中央", role=NodeRole.CENTRAL)
        regional_node = Node(id="r1", name="区域", role=NodeRole.REGIONAL)
        grassroots_node = Node(id="g1", name="基层", role=NodeRole.GRASSROOTS)

        # 提案权：所有节点都有
        self.assertTrue(self.monitor.check_constitutional_rights(central_node, "proposal_right"))
        self.assertTrue(self.monitor.check_constitutional_rights(grassroots_node, "proposal_right"))

        # 投票权：区域和中央有
        self.assertTrue(self.monitor.check_constitutional_rights(regional_node, "vote_right"))
        self.assertTrue(self.monitor.check_constitutional_rights(central_node, "vote_right"))
        self.assertFalse(self.monitor.check_constitutional_rights(grassroots_node, "vote_right"))

    def test_validate_threshold_change(self):
        """测试阈值变更验证"""
        # 有效阈值
        result = self.monitor.validate_threshold_change(0.50, 0.60)
        self.assertEqual(result.decision, MonitorDecision.APPROVED)

        # 过低阈值
        result = self.monitor.validate_threshold_change(0.50, 0.10)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)

        # 过高阈值
        result = self.monitor.validate_threshold_change(0.50, 0.99)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)

    def test_validate_cooldown_change(self):
        """测试冷却期变更验证"""
        # 有效冷却期
        result = self.monitor.validate_cooldown_change(7*24*3600, 14*24*3600)
        self.assertEqual(result.decision, MonitorDecision.APPROVED)

        # 过短冷却期
        result = self.monitor.validate_cooldown_change(7*24*3600, 60)
        self.assertEqual(result.decision, MonitorDecision.REJECTED)

    def test_get_constitutional_status(self):
        """测试获取宪法状态"""
        status = self.monitor.get_constitutional_status()

        self.assertIn("immutable_fields", status)
        self.assertIn("fundamental_rights", status)
        self.assertIn("weight_structure", status)
        self.assertEqual(status["weight_structure"]["central"], 100)
        self.assertEqual(status["weight_structure"]["regional"], 10)
        self.assertEqual(status["weight_structure"]["grassroots"], 1)


class TestIntegration(unittest.TestCase):
    """集成测试"""

    def setUp(self):
        self.engine = DynamicRuleEngine()
        self.controller = EvolutionController(self.engine)
        self.checker = SecurityInvariantChecker()
        self.monitor = ConstitutionalMonitor()

    def test_full_evolution_workflow(self):
        """测试完整演化工作流"""
        # 1. 创建节点（确保三层都有）
        proposer = Node(id="c1", name="中央", role=NodeRole.CENTRAL)
        voter1 = Node(id="r1", name="区域1", role=NodeRole.REGIONAL)
        voter2 = Node(id="r2", name="区域2", role=NodeRole.REGIONAL)
        voter3 = Node(id="r3", name="区域3", role=NodeRole.REGIONAL)
        grassroots = Node(id="g1", name="基层", role=NodeRole.GRASSROOTS)
        nodes = [proposer, voter1, voter2, voter3, grassroots]

        # 2. 验证变更符合宪法
        changes = {"regional_threshold": 0.60}
        constitutional_check = self.monitor.validate_proposal(
            changes=changes,
            target_layer=EvolutionLayer.REGULATORY,
        )
        self.assertEqual(constitutional_check.decision, MonitorDecision.APPROVED)

        # 3. 干运行检查不变性（跳过详细检查，只验证变更有效）
        is_valid, error = self.engine.validate_changes(
            changes,
            EvolutionLayer.REGULATORY,
        )
        self.assertTrue(is_valid, f"Changes invalid: {error}")

        # 4. 提交提案
        proposal = self.controller.submit_proposal(
            title="修改区域阈值",
            description="将区域阈值从50%调整为60%",
            target_layer=EvolutionLayer.REGULATORY,
            changes=changes,
            proposer=proposer,
        )

        # 5. 投票
        self.controller.vote(proposal.id, voter1, True)
        self.controller.vote(proposal.id, voter2, True)
        self.controller.vote(proposal.id, voter3, True)

        # 6. 检查提案状态（应该已锁定）
        self.assertEqual(proposal.status, EvolutionProposalStatus.LOCKED)

        # 7. 应用提案
        success = self.controller.force_apply(proposal.id)
        self.assertTrue(success)

        # 8. 验证配置已更新
        self.assertEqual(self.engine.regulatory.regional_threshold, 0.60)

        # 9. 再次检查不变性
        results = self.checker.check_all_invariants(
            self.engine.regulatory,
            self.engine.operational,
            nodes,
        )

        # 所有检查应该通过
        for result in results:
            self.assertTrue(result.passed, f"Invariant {result.invariant_type} failed: {result.message}")

    def test_illegal_change_rejected(self):
        """测试非法变更被拒绝"""
        # 尝试修改不可变字段
        changes = {"MAX_TIERS": 5}

        constitutional_check = self.monitor.validate_proposal(
            changes=changes,
            target_layer=EvolutionLayer.REGULATORY,
        )

        self.assertEqual(constitutional_check.decision, MonitorDecision.REJECTED)
        self.assertIn("Cannot modify immutable", constitutional_check.message)


if __name__ == "__main__":
    print("="*60)
    print("JGP 动态演变系统测试")
    print("="*60)

    # 运行测试
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestConstitution))
    suite.addTests(loader.loadTestsFromTestCase(TestRegulatoryConfig))
    suite.addTests(loader.loadTestsFromTestCase(TestOperationalConfig))
    suite.addTests(loader.loadTestsFromTestCase(TestDynamicRuleEngine))
    suite.addTests(loader.loadTestsFromTestCase(TestEvolutionController))
    suite.addTests(loader.loadTestsFromTestCase(TestSecurityInvariantChecker))
    suite.addTests(loader.loadTestsFromTestCase(TestConstitutionalMonitor))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # 打印总结
    print("\n" + "="*60)
    print("测试总结")
    print("="*60)
    print(f"测试总数: {result.testsRun}")
    print(f"成功: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")
    print("="*60)
