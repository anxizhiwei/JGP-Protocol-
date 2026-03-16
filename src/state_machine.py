"""
JGP Protocol - Governance State Machine
联合治理协议 - 治理状态机

实现提案生命周期的确定性状态转换
"""
from typing import Optional, Callable, Dict
from enum import Enum

from .models import (
    Proposal, ProposalStatus, Vote, VoteDecision,
    NodeRole, TierThreshold
)


class StateMachineError(Exception):
    """状态机异常"""
    pass


class InvalidTransitionError(StateMachineError):
    """非法状态转换异常"""
    pass


class GovernanceStateMachine:
    """
    治理状态机

    管理提案从创建到生效的完整生命周期
    """

    # 状态转换规则
    TRANSITIONS = {
        ProposalStatus.DRAFT: {
            'submit': ProposalStatus.REGIONAL_REVIEW,
        },
        ProposalStatus.REGIONAL_REVIEW: {
            'pass': ProposalStatus.CENTRAL_REVIEW,
            'reject': ProposalStatus.REJECTED,
            'expire': ProposalStatus.REJECTED,
        },
        ProposalStatus.CENTRAL_REVIEW: {
            'ratify': ProposalStatus.PASSED,
            'veto': ProposalStatus.VETOED,
            'reject': ProposalStatus.REJECTED,
            'expire': ProposalStatus.REJECTED,
        },
        ProposalStatus.PASSED: {
            # 终态，无转换
        },
        ProposalStatus.REJECTED: {
            # 终态，无转换
        },
        ProposalStatus.VETOED: {
            # 终态，无转换
        },
    }

    def __init__(self):
        self.current_state = ProposalStatus.DRAFT
        self.proposal: Optional[Proposal] = None
        self.history: list = []  # 状态转换历史

        # 回调函数
        self.on_state_change: Optional[Callable] = None

    def initialize(self, proposal: Proposal):
        """初始化状态机"""
        self.proposal = proposal
        self.current_state = ProposalStatus.DRAFT
        self.history = []

    def can_transition(self, action: str) -> bool:
        """检查是否可以执行指定动作"""
        if self.current_state not in self.TRANSITIONS:
            return False
        return action in self.TRANSITIONS[self.current_state]

    def transition(self, action: str, **kwargs) -> ProposalStatus:
        """
        执行状态转换

        Args:
            action: 动作名称
            **kwargs: 附加参数

        Returns:
            新状态

        Raises:
            InvalidTransitionError: 非法转换
        """
        if not self.can_transition(action):
            raise InvalidTransitionError(
                f"Cannot perform action '{action}' in state '{self.current_state.value}'"
            )

        # 记录旧状态
        old_state = self.current_state

        # 执行转换
        new_state = self.TRANSITIONS[self.current_state][action]
        self.current_state = new_state

        # 更新提案状态
        if self.proposal:
            self.proposal.status = new_state

        # 记录历史
        self.history.append({
            'from': old_state.value,
            'to': new_state.value,
            'action': action,
            'kwargs': kwargs,
        })

        # 触发回调
        if self.on_state_change:
            self.on_state_change(old_state, new_state, kwargs)

        return new_state

    def submit(self) -> ProposalStatus:
        """提交提案（进入区域审议）"""
        return self.transition('submit')

    def pass_regional(self) -> ProposalStatus:
        """区域审议通过（进入中央确权）"""
        return self.transition('pass')

    def reject_regional(self) -> ProposalStatus:
        """区域审议否决"""
        return self.transition('reject')

    def ratify(self) -> ProposalStatus:
        """中央批准（生效）"""
        return self.transition('ratify')

    def veto(self) -> ProposalStatus:
        """中央否决"""
        return self.transition('veto')

    def reject_central(self) -> ProposalStatus:
        """中央审议否决"""
        return self.transition('reject')

    def expire(self) -> ProposalStatus:
        """超时否决"""
        return self.transition('expire')

    def is_terminal(self) -> bool:
        """是否处于终态"""
        return self.current_state in [
            ProposalStatus.PASSED,
            ProposalStatus.REJECTED,
            ProposalStatus.VETOED,
        ]

    def get_status(self) -> ProposalStatus:
        """获取当前状态"""
        return self.current_state

    def get_history(self) -> list:
        """获取状态转换历史"""
        return self.history.copy()


class RegionalReviewEngine:
    """
    区域审议引擎

    负责计算区域层级的投票是否达到阈值
    """

    def __init__(self, threshold: float = TierThreshold.REGIONAL_THRESHOLD):
        self.threshold = threshold

    def calculate_vote_result(self, proposal: Proposal, total_regional_weight: int) -> Dict:
        """
        计算区域投票结果

        Args:
            proposal: 提案
            total_regional_weight: 区域节点总权重

        Returns:
            包含结果的字典
        """
        if total_regional_weight == 0:
            return {
                'passed': False,
                'approve_weight': proposal.approve_weight,
                'reject_weight': proposal.reject_weight,
                'total_weight': 0,
                'approve_ratio': 0,
                'reason': 'No regional votes'
            }

        # 计算赞成比例
        total_voted = proposal.approve_weight + proposal.reject_weight
        if total_voted == 0:
            return {
                'passed': False,
                'approve_weight': 0,
                'reject_weight': 0,
                'total_weight': total_regional_weight,
                'approve_ratio': 0,
                'reason': 'No votes cast'
            }

        approve_ratio = proposal.approve_weight / total_regional_weight

        passed = approve_ratio >= self.threshold

        return {
            'passed': passed,
            'approve_weight': proposal.approve_weight,
            'reject_weight': proposal.reject_weight,
            'total_weight': total_regional_weight,
            'approve_ratio': approve_ratio,
            'reason': f"Approve ratio {approve_ratio:.1%} >= {self.threshold:.1%}" if passed
                     else f"Approve ratio {approve_ratio:.1%} < {self.threshold:.1%}"
        }

    def check_approval(self, proposal: Proposal, total_regional_weight: int) -> bool:
        """检查是否通过区域审议"""
        result = self.calculate_vote_result(proposal, total_regional_weight)
        return result['passed']


class CentralReviewEngine:
    """
    中央审议引擎

    负责中央层级的最终决策
    """

    def __init__(self):
        pass

    def check_ratify(self, proposal: Proposal, central_node) -> Dict:
        """
        检查是否可以批准

        Args:
            proposal: 提案
            central_node: 中央节点

        Returns:
            包含结果的字典
        """
        # 检查是否有中央投票
        central_votes = [
            v for v in proposal.votes.values()
            if v.voter.role == NodeRole.CENTRAL
        ]

        if not central_votes:
            # 没有中央投票，默认审查中
            return {
                'can_ratify': False,
                'reason': 'Waiting for central review'
            }

        # 检查是否有否决
        has_veto = any(v.decision == VoteDecision.REJECT for v in central_votes)
        if has_veto:
            return {
                'can_ratify': False,
                'vetoed': True,
                'reason': 'Central committee vetoed'
            }

        # 检查是否有赞成
        has_approve = any(v.decision == VoteDecision.APPROVE for v in central_votes)
        if has_approve:
            return {
                'can_ratify': True,
                'vetoed': False,
                'reason': 'Central committee approved'
            }

        return {
            'can_ratify': False,
            'reason': 'Waiting for central decision'
        }

    def should_veto(self, proposal: Proposal) -> bool:
        """检查是否应该否决"""
        # 检查是否有中央节点的反对票
        central_votes = [
            v for v in proposal.votes.values()
            if v.voter.role == NodeRole.CENTRAL
        ]

        # 中央一票否决
        for v in central_votes:
            if v.decision == VoteDecision.REJECT:
                return True

        return False
