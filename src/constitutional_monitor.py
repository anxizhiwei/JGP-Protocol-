"""
JGP Protocol - Constitutional Monitor
联合治理协议 - 宪法监督器

"最高法院"角色：
- 验证任何变更是否违反根本法律
- 拒绝尝试修改不可变字段的提案
- 强制执行权重级差原则
"""
import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from .constitution import Constitution, EvolutionLayer
from .models import Node, NodeRole


class ConstitutionalError(Exception):
    """宪法错误异常"""
    pass


class ConstitutionalViolation(ConstitutionalError):
    """宪法违反异常"""
    pass


class MonitorDecision(Enum):
    """监督决定"""
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


@dataclass
class ConstitutionalCheck:
    """宪法检查结果"""
    decision: MonitorDecision
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class ConstitutionalMonitor:
    """
    宪法监督器

    充当治理系统的"最高法院"角色
    确保任何规则变更都不违反宪法
    """

    def __init__(self):
        # 检查历史
        self.check_history: List[ConstitutionalCheck] = []

        # 回调函数
        self.on_violation: Optional[Callable] = None

    def validate_proposal(
        self,
        changes: Dict[str, Any],
        target_layer: EvolutionLayer,
        proposer: Node = None,
    ) -> ConstitutionalCheck:
        """
        验证提案是否符合宪法

        Args:
            changes: 变更内容
            target_layer: 目标层级
            proposer: 提案人

        Returns:
            宪法检查结果
        """
        # 1. 检查目标层级
        if target_layer == EvolutionLayer.CONSTITUTIONAL:
            result = ConstitutionalCheck(
                decision=MonitorDecision.REJECTED,
                message="Constitutional layer cannot be modified via proposals",
                details={"target_layer": target_layer.value}
            )
            self._record_check(result)
            return result

        # 2. 检查是否包含不可变字段
        for field_name in changes.keys():
            if Constitution.is_immutable(field_name):
                result = ConstitutionalCheck(
                    decision=MonitorDecision.REJECTED,
                    message=f"Cannot modify immutable constitutional field: {field_name}",
                    details={
                        "field_name": field_name,
                        "immutable_fields": list(Constitution.get_immutable_fields()),
                    }
                )
                self._record_check(result)

                if self.on_violation:
                    self.on_violation(result)

                return result

        # 3. 特定字段验证
        if target_layer == EvolutionLayer.REGULATORY:
            result = self._validate_regulatory_changes(changes)
        else:
            result = ConstitutionalCheck(
                decision=MonitorDecision.APPROVED,
                message="Operational layer changes approved",
                details={"changes": list(changes.keys())}
            )

        self._record_check(result)
        return result

    def _validate_regulatory_changes(self, changes: Dict[str, Any]) -> ConstitutionalCheck:
        """
        验证规章层变更

        Args:
            changes: 变更内容

        Returns:
            宪法检查结果
        """
        violations = []

        # 检查区域阈值
        if "regional_threshold" in changes:
            threshold = changes["regional_threshold"]
            if threshold < Constitution.MIN_THRESHOLD:
                violations.append(
                    f"regional_threshold {threshold} below minimum {Constitution.MIN_THRESHOLD}"
                )
            if threshold > Constitution.MAX_THRESHOLD:
                violations.append(
                    f"regional_threshold {threshold} above maximum {Constitution.MAX_THRESHOLD}"
                )

        # 检查冷却期
        if "cooling_period_seconds" in changes:
            cooling = changes["cooling_period_seconds"]
            if cooling < Constitution.MIN_COOLING_PERIOD:
                violations.append(
                    f"cooling_period {cooling}s below minimum {Constitution.MIN_COOLING_PERIOD}s"
                )

        # 检查区域节点数量限制
        if "max_regional_nodes" in changes:
            max_nodes = changes["max_regional_nodes"]
            if max_nodes < 2:
                violations.append("max_regional_nodes must be at least 2")

        if "min_regional_nodes" in changes:
            min_nodes = changes["min_regional_nodes"]
            if min_nodes < 1:
                violations.append("min_regional_nodes must be at least 1")

        # 检查权重结构变更
        if any(k.endswith("_weight") for k in changes.keys()):
            # 检查权重是否符合宪法要求
            new_weights = {}
            for key in changes.keys():
                if key.endswith("_weight"):
                    tier = key.replace("_weight", "")
                    new_weights[tier] = changes[key]

            if not Constitution.validate_weight_structure(new_weights):
                violations.append("Proposed weight structure violates constitutional requirements")

        if violations:
            result = ConstitutionalCheck(
                decision=MonitorDecision.REJECTED,
                message=f"Constitutional violations: {'; '.join(violations)}",
                details={"violations": violations}
            )

            if self.on_violation:
                self.on_violation(result)

            return result

        return ConstitutionalCheck(
            decision=MonitorDecision.APPROVED,
            message="Regulatory changes comply with constitution",
            details={"changes": list(changes.keys())}
        )

    def validate_weight_change(
        self,
        old_weights: Dict[str, int],
        new_weights: Dict[str, int],
    ) -> ConstitutionalCheck:
        """
        验证权重变更

        Args:
            old_weights: 旧权重
            new_weights: 新权重

        Returns:
            宪法检查结果
        """
        # 检查是否改变了基本权重比例
        if not Constitution.validate_weight_structure(new_weights):
            return ConstitutionalCheck(
                decision=MonitorDecision.REJECTED,
                message="Weight structure violates constitutional requirements",
                details={
                    "old_weights": old_weights,
                    "new_weights": new_weights,
                }
            )

        return ConstitutionalCheck(
            decision=MonitorDecision.APPROVED,
            message="Weight change approved",
            details={"weights": new_weights}
        )

    def validate_threshold_change(
        self,
        old_threshold: float,
        new_threshold: float,
    ) -> ConstitutionalCheck:
        """
        验证阈值变更

        Args:
            old_threshold: 旧阈值
            new_threshold: 新阈值

        Returns:
            宪法检查结果
        """
        if new_threshold < Constitution.MIN_THRESHOLD:
            return ConstitutionalCheck(
                decision=MonitorDecision.REJECTED,
                message=f"Threshold {new_threshold} below constitutional minimum {Constitution.MIN_THRESHOLD}",
                details={
                    "old_threshold": old_threshold,
                    "new_threshold": new_threshold,
                }
            )

        if new_threshold > Constitution.MAX_THRESHOLD:
            return ConstitutionalCheck(
                decision=MonitorDecision.REJECTED,
                message=f"Threshold {new_threshold} above constitutional maximum {Constitution.MAX_THRESHOLD}",
                details={
                    "old_threshold": old_threshold,
                    "new_threshold": new_threshold,
                }
            )

        return ConstitutionalCheck(
            decision=MonitorDecision.APPROVED,
            message="Threshold change approved",
            details={"threshold": new_threshold}
        )

    def validate_cooldown_change(
        self,
        old_cooldown: int,
        new_cooldown: int,
    ) -> ConstitutionalCheck:
        """
        验证冷却期变更

        Args:
            old_cooldown: 旧冷却期
            new_cooldown: 新冷却期

        Returns:
            宪法检查结果
        """
        if new_cooldown < Constitution.MIN_COOLING_PERIOD:
            return ConstitutionalCheck(
                decision=MonitorDecision.REJECTED,
                message=f"Cooling period {new_cooldown}s below constitutional minimum {Constitution.MIN_COOLING_PERIOD}s",
                details={
                    "old_cooldown": old_cooldown,
                    "new_cooldown": new_cooldown,
                }
            )

        return ConstitutionalCheck(
            decision=MonitorDecision.APPROVED,
            message="Cooling period change approved",
            details={"cooldown": new_cooldown}
        )

    def check_constitutional_rights(
        self,
        node: Node,
        required_right: str,
    ) -> bool:
        """
        检查节点是否拥有宪法赋予的权利

        Args:
            node: 节点
            required_right: 所需权利

        Returns:
            是否拥有该权利
        """
        # 基本权利
        if required_right not in Constitution.FUNDAMENTAL_RIGHTS:
            return False

        # 根据角色检查具体权利
        if required_right == "proposal_right":
            # 提案权：所有节点都有
            return True
        elif required_right == "vote_right":
            # 投票权：区域和中央节点
            return node.role in [NodeRole.REGIONAL, NodeRole.CENTRAL]
        elif required_right == "information_right":
            # 知情权：所有节点都有
            return True
        elif required_right == "scrutiny_right":
            # 监督权：所有节点都有
            return True

        return False

    def get_constitutional_status(self) -> Dict[str, Any]:
        """
        获取宪法状态

        Returns:
            宪法状态字典
        """
        return {
            "immutable_fields": list(Constitution.get_immutable_fields()),
            "fundamental_rights": list(Constitution.FUNDAMENTAL_RIGHTS),
            "weight_structure": {
                "central": Constitution.BASE_WEIGHTS[0],
                "regional": Constitution.BASE_WEIGHTS[1],
                "grassroots": Constitution.BASE_WEIGHTS[2],
            },
            "thresholds": {
                "min": Constitution.MIN_THRESHOLD,
                "max": Constitution.MAX_THRESHOLD,
            },
            "cooling_period": {
                "min": Constitution.MIN_COOLING_PERIOD,
                "regulatory": Constitution.REGULATORY_COOLDOWN_DAYS * 24 * 3600,
                "constitutional": Constitution.CONSTITUTIONAL_COOLDOWN_DAYS * 24 * 3600,
            },
            "majorities": {
                "regulatory": Constitution.REGULATORY_MAJORITY,
                "constitutional": Constitution.CONSTITUTIONAL_SUPER_MAJORITY,
            },
        }

    def _record_check(self, check: ConstitutionalCheck):
        """记录检查结果"""
        self.check_history.append(check)

    def get_check_history(self, limit: int = 100) -> List[ConstitutionalCheck]:
        """获取检查历史"""
        return self.check_history[-limit:]
