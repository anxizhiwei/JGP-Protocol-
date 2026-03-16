"""
JGP Protocol - Consensus Engine
联合治理协议 - 共识引擎

负责计票、权重计算和共识达成判断
"""
from typing import List, Dict, Optional
from dataclasses import dataclass

from .models import (
    Proposal, Vote, VoteDecision, Node, NodeRole,
    TierThreshold, ProposalStatus
)
from .state_machine import RegionalReviewEngine, CentralReviewEngine


@dataclass
class ConsensusResult:
    """共识结果"""
    proposal_id: str
    reached: bool
    tier: str  # "regional" or "central"
    approve_weight: int
    reject_weight: int
    total_weight: int
    threshold: float
    approve_ratio: float
    reason: str


class ConsensusEngine:
    """
    共识引擎

    负责计算加权投票并判断是否达成共识
    """

    def __init__(self):
        self.regional_engine = RegionalReviewEngine()
        self.central_engine = CentralReviewEngine()

        # 统计
        self.stats = {
            'proposals_processed': 0,
            'regional_passed': 0,
            'regional_rejected': 0,
            'central_passed': 0,
            'central_rejected': 0,
        }

    def calculate_weight(self, votes: List[Vote]) -> Dict[str, int]:
        """
        计算加权票数

        Args:
            votes: 投票列表

        Returns:
            包含赞成权重和反对权重的字典
        """
        approve_weight = 0
        reject_weight = 0
        abstain_weight = 0

        for vote in votes:
            if vote.decision == VoteDecision.APPROVE:
                approve_weight += vote.voter.weight
            elif vote.decision == VoteDecision.REJECT:
                reject_weight += vote.voter.weight
            else:
                abstain_weight += vote.voter.weight

        return {
            'approve': approve_weight,
            'reject': reject_weight,
            'abstain': abstain_weight,
            'total': approve_weight + reject_weight + abstain_weight
        }

    def check_regional_consensus(
        self,
        proposal: Proposal,
        regional_nodes: List[Node]
    ) -> ConsensusResult:
        """
        检查区域层级共识

        Args:
            proposal: 提案
            regional_nodes: 区域节点列表

        Returns:
            共识结果
        """
        # 计算区域总权重
        total_regional_weight = sum(n.weight for n in regional_nodes)

        # 使用区域审议引擎计算结果
        result = self.regional_engine.calculate_vote_result(
            proposal, total_regional_weight
        )

        # 更新统计
        self.stats['proposals_processed'] += 1
        if result['passed']:
            self.stats['regional_passed'] += 1
        else:
            self.stats['regional_rejected'] += 1

        return ConsensusResult(
            proposal_id=proposal.id,
            reached=result['passed'],
            tier='regional',
            approve_weight=result['approve_weight'],
            reject_weight=result['reject_weight'],
            total_weight=result['total_weight'],
            threshold=TierThreshold.REGIONAL_THRESHOLD,
            approve_ratio=result['approve_ratio'],
            reason=result['reason']
        )

    def check_central_consensus(
        self,
        proposal: Proposal,
        central_nodes: List[Node]
    ) -> ConsensusResult:
        """
        检查中央层级共识

        Args:
            proposal: 提案
            central_nodes: 中央节点列表

        Returns:
            共识结果
        """
        # 检查是否被否决
        if self.central_engine.should_veto(proposal):
            self.stats['central_rejected'] += 1
            return ConsensusResult(
                proposal_id=proposal.id,
                reached=False,
                tier='central',
                approve_weight=proposal.approve_weight,
                reject_weight=proposal.reject_weight,
                total_weight=sum(n.weight for n in central_nodes),
                threshold=0,  # 一票否决
                approve_ratio=0,
                reason='Vetoed by central committee'
            )

        # 检查是否可以批准
        check_result = self.central_engine.check_ratify(proposal, central_nodes[0] if central_nodes else None)

        if check_result['can_ratify']:
            self.stats['central_passed'] += 1
            return ConsensusResult(
                proposal_id=proposal.id,
                reached=True,
                tier='central',
                approve_weight=proposal.approve_weight,
                reject_weight=proposal.reject_weight,
                total_weight=sum(n.weight for n in central_nodes),
                threshold=0,
                approve_ratio=1.0,
                reason='Ratified by central committee'
            )

        return ConsensusResult(
            proposal_id=proposal.id,
            reached=False,
            tier='central',
            approve_weight=proposal.approve_weight,
            reject_weight=proposal.reject_weight,
            total_weight=sum(n.weight for n in central_nodes),
            threshold=0,
            approve_ratio=0,
            reason=check_result['reason']
        )

    def is_quorum_reached(
        self,
        votes: List[Vote],
        total_weight: int,
        threshold: float = TierThreshold.REGIONAL_THRESHOLD
    ) -> bool:
        """
        判断是否达到法定人数

        Args:
            votes: 投票列表
            total_weight: 总权重
            threshold: 阈值

        Returns:
            是否达到法定人数
        """
        if total_weight == 0:
            return False

        weights = self.calculate_weight(votes)
        approve_ratio = weights['approve'] / total_weight

        return approve_ratio >= threshold

    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.stats.copy()

    def reset_stats(self):
        """重置统计"""
        self.stats = {
            'proposals_processed': 0,
            'regional_passed': 0,
            'regional_rejected': 0,
            'central_passed': 0,
            'central_rejected': 0,
        }


class WeightedVotingCalculator:
    """
    加权投票计算器

    提供细粒度的投票权重计算
    """

    # 基础权重
    BASE_WEIGHTS = {
        NodeRole.CENTRAL: 100,
        NodeRole.REGIONAL: 10,
        NodeRole.GRASSROOTS: 1,
    }

    # 调整因子
    PERFORMANCE_BONUS = 1.1  # 性能奖励
    MALUS = 0.9  # 惩罚因子

    @classmethod
    def calculate_vote_weight(
        cls,
        node: Node,
        performance_score: float = 1.0,
        is_expert: bool = False
    ) -> float:
        """
        计算节点投票权重

        Args:
            node: 节点
            performance_score: 性能评分 (0-1)
            is_expert: 是否为专家

        Returns:
            投票权重
        """
        # 获取基础权重
        weight = cls.BASE_WEIGHTS.get(node.role, 1)

        # 应用性能调整
        if performance_score >= 0.9:
            weight *= cls.PERFORMANCE_BONUS
        elif performance_score < 0.5:
            weight *= cls.MALUS

        # 专家加成
        if is_expert:
            weight *= 1.2

        return weight

    @classmethod
    def calculate_approval_threshold(
        cls,
        tier: str,
        node_count: int
    ) -> float:
        """
        计算批准阈值

        Args:
            tier: 层级 ("regional" or "central")
            node_count: 节点数量

        Returns:
            阈值
        """
        if tier == 'regional':
            # 区域层级使用简单多数
            return TierThreshold.REGIONAL_THRESHOLD
        elif tier == 'central':
            # 中央层级需要绝对多数
            return 0.6
        else:
            return 0.5
