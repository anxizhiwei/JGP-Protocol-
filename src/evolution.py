"""
JGP Protocol - Dynamic Rule Engine
联合治理协议 - 动态规则引擎

负责应用规则变更到规章层和操作层
"""
import time
import uuid
import hashlib
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum

from .constitution import (
    Constitution,
    RegulatoryConfig,
    OperationalConfig,
    EvolutionLayer,
    ConstitutionalViolation,
)
from .models import Node, NodeRole


class EvolutionProposalStatus(Enum):
    """演化提案状态"""
    DRAFT = "draft"              # 起草中
    ACTIVE = "active"            # 投票中
    LOCKED = "locked"           # 冷却期
    CHALLENGE = "challenge"     # 挑战/否决期
    APPLIED = "applied"         # 已生效
    REJECTED = "rejected"       # 被拒绝
    EXPIRED = "expired"         # 已过期


@dataclass
class EvolutionProposal:
    """
    演化提案

    用于修改系统规则的提案
    """

    # 基本信息
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    title: str = ""
    description: str = ""

    # 目标层级
    target_layer: EvolutionLayer = EvolutionLayer.REGULATORY

    # 变更内容
    changes: Dict[str, Any] = field(default_factory=dict)

    # 提案人
    proposer: Optional[Node] = None
    timestamp: float = field(default_factory=time.time)

    # 状态
    status: EvolutionProposalStatus = EvolutionProposalStatus.DRAFT

    # 投票
    approve_weight: int = 0
    reject_weight: int = 0
    votes: Dict[str, Any] = field(default_factory=dict)

    # 冷却期
    cooling_end_time: float = 0

    # 生效时间
    applied_at: float = 0

    # 签名
    signature: str = ""

    def sign(self, node: Node):
        """签名"""
        data = f"{self.id}:{self.title}:{node.id}"
        self.signature = hashlib.sha256(data.encode()).hexdigest()[:16]

    def add_vote(self, voter: Node, decision: bool, weight: int):
        """
        添加投票

        Args:
            voter: 投票节点
            decision: True=赞成, False=反对
            weight: 投票权重
        """
        self.votes[voter.id] = {
            "voter": voter,
            "decision": decision,
            "weight": weight,
            "timestamp": time.time(),
        }

        if decision:
            self.approve_weight += weight
        else:
            self.reject_weight += weight


class DynamicRuleEngine:
    """
    动态规则引擎

    负责：
    1. 管理规则参数注册表
    2. 应用规则变更
    3. 版本控制和回滚
    4. 热更新机制
    """

    def __init__(self):
        # 规章层配置
        self.regulatory = RegulatoryConfig()

        # 操作层配置
        self.operational = OperationalConfig()

        # 演化提案记录
        self.evolution_proposals: Dict[str, EvolutionProposal] = {}

        # 规则版本历史
        self.rule_version_history: List[Dict] = []

        # 变更日志
        self.change_log: List[Dict] = []

    def create_evolution_proposal(
        self,
        title: str,
        description: str,
        target_layer: EvolutionLayer,
        changes: Dict[str, Any],
        proposer: Node,
    ) -> EvolutionProposal:
        """
        创建演化提案

        Args:
            title: 标题
            description: 描述
            target_layer: 目标层级
            changes: 变更内容
            proposer: 提案人

        Returns:
            演化提案
        """
        proposal = EvolutionProposal(
            title=title,
            description=description,
            target_layer=target_layer,
            changes=changes,
            proposer=proposer,
        )

        proposal.sign(proposer)

        self.evolution_proposals[proposal.id] = proposal

        return proposal

    def apply_proposal(self, proposal: EvolutionProposal) -> bool:
        """
        应用演化提案

        Args:
            proposal: 演化提案

        Returns:
            是否成功
        """
        if proposal.status != EvolutionProposalStatus.LOCKED:
            return False

        try:
            if proposal.target_layer == EvolutionLayer.REGULATORY:
                self._apply_regulatory_change(proposal)
            elif proposal.target_layer == EvolutionLayer.OPERATIONAL:
                self._apply_operational_change(proposal)
            else:
                return False

            # 更新状态
            proposal.status = EvolutionProposalStatus.APPLIED
            proposal.applied_at = time.time()

            # 记录版本历史
            self.rule_version_history.append({
                "proposal_id": proposal.id,
                "timestamp": proposal.applied_at,
                "changes": proposal.changes,
                "layer": proposal.target_layer.value,
            })

            # 记录变更日志
            self.change_log.append({
                "proposal_id": proposal.id,
                "timestamp": time.time(),
                "action": "apply",
                "changes": proposal.changes,
            })

            return True

        except Exception as e:
            print(f"[RuleEngine] Failed to apply proposal: {e}")
            return False

    def _apply_regulatory_change(self, proposal: EvolutionProposal):
        """应用规章层变更"""
        # 检查变更是否合法
        for key in proposal.changes.keys():
            if Constitution.is_immutable(key):
                raise ConstitutionalViolation(
                    f"Cannot modify immutable field: {key}"
                )

        # 应用变更
        old_config = self.regulatory.to_dict()
        self.regulatory.update(proposal.changes)

        # 记录变更
        self.change_log.append({
            "proposal_id": proposal.id,
            "timestamp": time.time(),
            "action": "regulatory_update",
            "old_config": old_config,
            "new_config": self.regulatory.to_dict(),
        })

    def _apply_operational_change(self, proposal: EvolutionProposal):
        """应用操作层变更"""
        # 操作层可以任意变更
        old_config = self.operational.to_dict()
        self.operational.update(proposal.changes)

        # 记录变更
        self.change_log.append({
            "proposal_id": proposal.id,
            "timestamp": time.time(),
            "action": "operational_update",
            "old_config": old_config,
            "new_config": self.operational.to_dict(),
        })

    def rollback(self, proposal_id: str) -> bool:
        """
        回滚规则变更

        Args:
            proposal_id: 提案ID

        Returns:
            是否成功
        """
        if self.regulatory.rollback():
            self.change_log.append({
                "proposal_id": proposal_id,
                "timestamp": time.time(),
                "action": "rollback",
                "target": "regulatory",
            })
            return True

        return False

    def get_parameter(self, layer: EvolutionLayer, param_name: str) -> Any:
        """
        获取参数值

        Args:
            layer: 层级
            param_name: 参数名

        Returns:
            参数值
        """
        if layer == EvolutionLayer.REGULATORY:
            return getattr(self.regulatory, param_name, None)
        elif layer == EvolutionLayer.OPERATIONAL:
            return getattr(self.operational, param_name, None)
        else:
            return None

    def set_parameter(self, layer: EvolutionLayer, param_name: str, value: Any) -> bool:
        """
        设置参数值（热更新）

        Args:
            layer: 层级
            param_name: 参数名
            value: 参数值

        Returns:
            是否成功
        """
        if layer == EvolutionLayer.OPERATIONAL:
            # 操作层可以直接热更新
            setattr(self.operational, param_name, value)
            self.change_log.append({
                "timestamp": time.time(),
                "action": "hot_update",
                "layer": "operational",
                "param": param_name,
                "value": value,
            })
            return True
        else:
            # 规章层需要通过提案
            return False

    def get_rule_version(self) -> int:
        """获取当前规则版本"""
        return self.regulatory.version

    def get_all_rules(self, layer: EvolutionLayer = None) -> Dict[str, Any]:
        """
        获取所有规则

        Args:
            layer: 可选，指定层级

        Returns:
            规则字典
        """
        if layer == EvolutionLayer.REGULATORY:
            return self.regulatory.to_dict()
        elif layer == EvolutionLayer.OPERATIONAL:
            return self.operational.to_dict()
        else:
            return {
                "regulatory": self.regulatory.to_dict(),
                "operational": self.operational.to_dict(),
            }

    def get_change_history(self, limit: int = 100) -> List[Dict]:
        """获取变更历史"""
        return self.change_log[-limit:]

    def validate_changes(self, changes: Dict[str, Any], layer: EvolutionLayer) -> tuple:
        """
        验证变更是否合法

        Args:
            changes: 变更内容
            layer: 目标层级

        Returns:
            (是否有效, 错误信息)
        """
        if layer == EvolutionLayer.CONSTITUTIONAL:
            # 宪法层变更需要特殊处理
            return False, "Constitutional layer cannot be modified via proposals"

        if layer == EvolutionLayer.REGULATORY:
            # 检查是否包含不可变字段
            for key in changes.keys():
                if Constitution.is_immutable(key):
                    return False, f"Cannot modify immutable field: {key}"

            # 检查阈值范围
            if "regional_threshold" in changes:
                threshold = changes["regional_threshold"]
                if not (Constitution.MIN_THRESHOLD <= threshold <= Constitution.MAX_THRESHOLD):
                    return False, f"Threshold must be between {Constitution.MIN_THRESHOLD} and {Constitution.MAX_THRESHOLD}"

            # 检查冷却期
            if "cooling_period_seconds" in changes:
                cooling = changes["cooling_period_seconds"]
                if cooling < Constitution.MIN_COOLING_PERIOD:
                    return False, f"Cooling period must be at least {Constitution.MIN_COOLING_PERIOD} seconds"

        # 操作层可以任意变更
        return True, ""
