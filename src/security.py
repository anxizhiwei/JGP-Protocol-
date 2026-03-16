"""
JGP Protocol - Security Invariant Checker
联合治理协议 - 安全不变性检查器

持续验证系统安全不变性：
- 逻辑维度的安全机制
- 权重守恒
- 活跃节点数量
- 冷却期检查
"""
import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from .constitution import Constitution, RegulatoryConfig, OperationalConfig
from .models import Node, NodeRole, Proposal, ProposalStatus


class InvariantType(Enum):
    """不变性类型"""
    WEIGHT_CONSERVATION = "weight_conservation"    # 权重守恒
    LIVENESS = "liveness"                         # 活跃性
    THRESHOLD_BOUND = "threshold_bound"           # 阈值边界
    COOLING_PERIOD = "cooling_period"             # 冷却期
    TIER_STRUCTURE = "tier_structure"             # 层级结构
    QUORUM = "quorum"                             # 法定人数


@dataclass
class InvariantCheck:
    """不变性检查结果"""
    invariant_type: InvariantType
    passed: bool
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class SecurityInvariantChecker:
    """
    安全不变性检查器

    持续监控系统状态，确保安全不变性不被破坏
    """

    def __init__(self):
        # 检查历史
        self.check_history: List[InvariantCheck] = []

        # 回调函数
        self.on_invariant_violation: Optional[Callable] = None

    # ========== 核心检查方法 ==========

    def check_all_invariants(
        self,
        regulatory_config: RegulatoryConfig,
        operational_config: OperationalConfig,
        nodes: List[Node],
        active_proposals: List[Proposal] = None,
    ) -> List[InvariantCheck]:
        """
        执行所有不变性检查

        Args:
            regulatory_config: 规章层配置
            operational_config: 操作层配置
            nodes: 节点列表
            active_proposals: 活跃提案列表

        Returns:
            检查结果列表
        """
        results = []

        # 1. 权重守恒检查
        results.append(self.check_weight_conservation(nodes))

        # 2. 活跃性检查
        results.append(self.check_liveness(nodes))

        # 3. 阈值边界检查
        results.append(self.check_threshold_bound(regulatory_config))

        # 4. 冷却期检查
        results.append(self.check_cooling_period(regulatory_config))

        # 5. 层级结构检查
        results.append(self.check_tier_structure(nodes))

        # 6. 法定人数检查
        results.append(self.check_quorum(nodes))

        # 记录检查历史
        self.check_history.extend(results)

        # 触发违规回调
        for result in results:
            if not result.passed and self.on_invariant_violation:
                self.on_invariant_violation(result)

        return results

    def check_weight_conservation(self, nodes: List[Node]) -> InvariantCheck:
        """
        检查权重守恒

        系统总影响力应保持100%或等效
        """
        # 按角色分组
        central_weight = sum(n.weight for n in nodes if n.role == NodeRole.CENTRAL)
        regional_weight = sum(n.weight for n in nodes if n.role == NodeRole.REGIONAL)
        grassroots_weight = sum(n.weight for n in nodes if n.role == NodeRole.GRASSROOTS)

        total_weight = central_weight + regional_weight + grassroots_weight

        # 检查是否有节点
        if total_weight == 0:
            return InvariantCheck(
                invariant_type=InvariantType.WEIGHT_CONSERVATION,
                passed=False,
                message="No active nodes in system",
                details={"total_weight": 0}
            )

        # 检查各层级权重比例
        expected_ratios = {
            NodeRole.CENTRAL: 100,
            NodeRole.REGIONAL: 10,
            NodeRole.GRASSROOTS: 1,
        }

        # 验证权重结构
        if central_weight <= regional_weight:
            return InvariantCheck(
                invariant_type=InvariantType.WEIGHT_CONSERVATION,
                passed=False,
                message="Central weight must be greater than regional weight",
                details={
                    "central_weight": central_weight,
                    "regional_weight": regional_weight,
                }
            )

        if regional_weight <= grassroots_weight:
            return InvariantCheck(
                invariant_type=InvariantType.WEIGHT_CONSERVATION,
                passed=False,
                message="Regional weight must be greater than grassroots weight",
                details={
                    "regional_weight": regional_weight,
                    "grassroots_weight": grassroots_weight,
                }
            )

        return InvariantCheck(
            invariant_type=InvariantType.WEIGHT_CONSERVATION,
            passed=True,
            message="Weight conservation maintained",
            details={
                "central_weight": central_weight,
                "regional_weight": regional_weight,
                "grassroots_weight": grassroots_weight,
                "total_weight": total_weight,
            }
        )

    def check_liveness(self, nodes: List[Node]) -> InvariantCheck:
        """
        检查活跃性

        系统必须有足够的活跃节点
        """
        if len(nodes) < 3:
            return InvariantCheck(
                invariant_type=InvariantType.LIVENESS,
                passed=False,
                message="Insufficient active nodes",
                details={"node_count": len(nodes)}
            )

        # 检查各层级至少有一个节点
        has_central = any(n.role == NodeRole.CENTRAL for n in nodes)
        has_regional = any(n.role == NodeRole.REGIONAL for n in nodes)
        has_grassroots = any(n.role == NodeRole.GRASSROOTS for n in nodes)

        if not (has_central and has_regional and has_grassroots):
            return InvariantCheck(
                invariant_type=InvariantType.LIVENESS,
                passed=False,
                message="Missing required tier nodes",
                details={
                    "has_central": has_central,
                    "has_regional": has_regional,
                    "has_grassroots": has_grassroots,
                }
            )

        return InvariantCheck(
            invariant_type=InvariantType.LIVENESS,
            passed=True,
            message="System is alive",
            details={"node_count": len(nodes)}
        )

    def check_threshold_bound(self, config: RegulatoryConfig) -> InvariantCheck:
        """
        检查阈值边界

        阈值必须在安全范围内
        """
        if config.regional_threshold < Constitution.MIN_THRESHOLD:
            return InvariantCheck(
                invariant_type=InvariantType.THRESHOLD_BOUND,
                passed=False,
                message=f"Regional threshold too low: {config.regional_threshold}",
                details={
                    "regional_threshold": config.regional_threshold,
                    "min_allowed": Constitution.MIN_THRESHOLD,
                }
            )

        if config.regional_threshold > Constitution.MAX_THRESHOLD:
            return InvariantCheck(
                invariant_type=InvariantType.THRESHOLD_BOUND,
                passed=False,
                message=f"Regional threshold too high: {config.regional_threshold}",
                details={
                    "regional_threshold": config.regional_threshold,
                    "max_allowed": Constitution.MAX_THRESHOLD,
                }
            )

        return InvariantCheck(
            invariant_type=InvariantType.THRESHOLD_BOUND,
            passed=True,
            message="Thresholds within bounds",
            details={
                "regional_threshold": config.regional_threshold,
                "central_threshold": config.central_threshold,
            }
        )

    def check_cooling_period(self, config: RegulatoryConfig) -> InvariantCheck:
        """
        检查冷却期

        冷却期必须满足最低要求
        """
        if config.cooling_period_seconds < Constitution.MIN_COOLING_PERIOD:
            return InvariantCheck(
                invariant_type=InvariantType.COOLING_PERIOD,
                passed=False,
                message="Cooling period too short",
                details={
                    "cooling_period": config.cooling_period_seconds,
                    "min_required": Constitution.MIN_COOLING_PERIOD,
                }
            )

        return InvariantCheck(
            invariant_type=InvariantType.COOLING_PERIOD,
            passed=True,
            message="Cooling period adequate",
            details={"cooling_period": config.cooling_period_seconds}
        )

    def check_tier_structure(self, nodes: List[Node]) -> InvariantCheck:
        """
        检查层级结构

        确保三层治理架构完整
        """
        # 统计各层级节点数
        central_count = sum(1 for n in nodes if n.role == NodeRole.CENTRAL)
        regional_count = sum(1 for n in nodes if n.role == NodeRole.REGIONAL)
        grassroots_count = sum(1 for n in nodes if n.role == NodeRole.GRASSROOTS)

        # 检查层级数量
        if central_count == 0:
            return InvariantCheck(
                invariant_type=InvariantType.TIER_STRUCTURE,
                passed=False,
                message="No central nodes",
                details={"central_count": 0}
            )

        if regional_count == 0:
            return InvariantCheck(
                invariant_type=InvariantType.TIER_STRUCTURE,
                passed=False,
                message="No regional nodes",
                details={"regional_count": 0}
            )

        if grassroots_count == 0:
            return InvariantCheck(
                invariant_type=InvariantType.TIER_STRUCTURE,
                passed=False,
                message="No grassroots nodes",
                details={"grassroots_count": 0}
            )

        return InvariantCheck(
            invariant_type=InvariantType.TIER_STRUCTURE,
            passed=True,
            message="Tier structure intact",
            details={
                "central_count": central_count,
                "regional_count": regional_count,
                "grassroots_count": grassroots_count,
            }
        )

    def check_quorum(self, nodes: List[Node]) -> InvariantCheck:
        """
        检查法定人数

        确保决策有足够节点参与
        """
        total_nodes = len(nodes)

        if total_nodes < 3:
            return InvariantCheck(
                invariant_type=InvariantType.QUORUM,
                passed=False,
                message="Insufficient nodes for quorum",
                details={"total_nodes": total_nodes}
            )

        # 计算理想权重
        expected_weights = {
            NodeRole.CENTRAL: 100,
            NodeRole.REGIONAL: 10,
            NodeRole.GRASSROOTS: 1,
        }

        return InvariantCheck(
            invariant_type=InvariantType.QUORUM,
            passed=True,
            message="Quorum achievable",
            details={"total_nodes": total_nodes}
        )

    # ========== 干运行检查 ==========

    def dry_run_changes(
        self,
        regulatory_config: RegulatoryConfig,
        operational_config: OperationalConfig,
        nodes: List[Node],
        proposed_changes: Dict[str, Any],
    ) -> InvariantCheck:
        """
        干运行检查

        在应用变更前模拟检查不变性

        Args:
            regulatory_config: 当前规章配置
            operational_config: 当前操作配置
            nodes: 节点列表
            proposed_changes: 提议的变更

        Returns:
            检查结果
        """
        # 创建配置副本
        test_regulatory = RegulatoryConfig()
        test_regulatory.regional_threshold = regulatory_config.regional_threshold
        test_regulatory.central_threshold = regulatory_config.central_threshold
        test_regulatory.cooling_period_seconds = regulatory_config.cooling_period_seconds
        test_regulatory.max_regional_nodes = regulatory_config.max_regional_nodes
        test_regulatory.min_regional_nodes = regulatory_config.min_regional_nodes

        # 应用变更
        for key, value in proposed_changes.items():
            if hasattr(test_regulatory, key):
                setattr(test_regulatory, key, value)

        # 执行检查
        results = self.check_all_invariants(
            test_regulatory,
            operational_config,
            nodes,
        )

        # 汇总结果
        failed_checks = [r for r in results if not r.passed]

        if failed_checks:
            messages = [f"{c.invariant_type.value}: {c.message}" for c in failed_checks]
            return InvariantCheck(
                invariant_type=InvariantType.WEIGHT_CONSERVATION,  # 通用类型
                passed=False,
                message=f"Invariant violation: {'; '.join(messages)}",
                details={"failed_checks": [c.invariant_type.value for c in failed_checks]}
            )

        return InvariantCheck(
            invariant_type=InvariantType.WEIGHT_CONSERVATION,
            passed=True,
            message="Dry run passed - changes are safe",
            details={}
        )

    # ========== 历史和统计 ==========

    def get_violation_history(self, limit: int = 100) -> List[InvariantCheck]:
        """获取违规历史"""
        return [c for c in self.check_history[-limit:] if not c.passed]

    def get_check_summary(self) -> Dict[str, Any]:
        """获取检查摘要"""
        total = len(self.check_history)
        passed = sum(1 for c in self.check_history if c.passed)
        failed = total - passed

        return {
            "total_checks": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": passed / total if total > 0 else 0,
        }
