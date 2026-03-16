"""
JGP Protocol - Evolution Controller
联合治理协议 - 演化控制器

负责管理演化提案的生命周期：
DRAFT → ACTIVE → LOCKED → (CHALLENGE) → APPLIED/REJECTED
"""
import time
import threading
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from .constitution import Constitution, EvolutionLayer
from .evolution import EvolutionProposal, EvolutionProposalStatus, DynamicRuleEngine
from .models import Node, NodeRole


class EvolutionError(Exception):
    """演化异常"""
    pass


class EvolutionController:
    """
    演化控制器

    管理规则演化提案的完整生命周期
    """

    def __init__(self, rule_engine: DynamicRuleEngine):
        self.rule_engine = rule_engine

        # 冷却期检查线程
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.lock = threading.RLock()

        # 回调函数
        self.on_status_change: Optional[Callable] = None

    def start(self):
        """启动控制器"""
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        print("[EvolutionController] Started")

    def stop(self):
        """停止控制器"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
        print("[EvolutionController] Stopped")

    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            self._check_locked_proposals()
            time.sleep(1)

    def _check_locked_proposals(self):
        """检查处于冷却期的提案"""
        with self.lock:
            current_time = time.time()

            for proposal in self.rule_engine.evolution_proposals.values():
                if proposal.status == EvolutionProposalStatus.LOCKED:
                    # 检查冷却期是否结束
                    if current_time >= proposal.cooling_end_time:
                        # 应用提案
                        self._apply_proposal(proposal)

    def _apply_proposal(self, proposal: EvolutionProposal):
        """应用提案"""
        success = self.rule_engine.apply_proposal(proposal)

        if success:
            print(f"[EvolutionController] Proposal {proposal.id} applied successfully")
            self._trigger_callback(proposal, EvolutionProposalStatus.APPLIED)
        else:
            proposal.status = EvolutionProposalStatus.REJECTED
            print(f"[EvolutionController] Proposal {proposal.id} failed to apply")
            self._trigger_callback(proposal, EvolutionProposalStatus.REJECTED)

    def _trigger_callback(self, proposal: EvolutionProposal, new_status: EvolutionProposalStatus):
        """触发回调"""
        if self.on_status_change:
            self.on_status_change(proposal, new_status)

    # ========== 生命周期管理 ==========

    def submit_proposal(
        self,
        title: str,
        description: str,
        target_layer: EvolutionLayer,
        changes: Dict,
        proposer: Node,
    ) -> EvolutionProposal:
        """
        提交演化提案

        Args:
            title: 标题
            description: 描述
            target_layer: 目标层级
            changes: 变更内容
            proposer: 提案人

        Returns:
            演化提案
        """
        # 验证变更
        is_valid, error = self.rule_engine.validate_changes(changes, target_layer)
        if not is_valid:
            raise EvolutionError(f"Invalid proposal: {error}")

        # 创建提案
        proposal = self.rule_engine.create_evolution_proposal(
            title=title,
            description=description,
            target_layer=target_layer,
            changes=changes,
            proposer=proposer,
        )

        # 规章层提案自动进入投票阶段
        if target_layer == EvolutionLayer.REGULATORY:
            proposal.status = EvolutionProposalStatus.ACTIVE

        # 操作层提案可以直接生效
        elif target_layer == EvolutionLayer.OPERATIONAL:
            # 操作层提案可以快速生效（设置为LOCKED然后应用）
            proposal.status = EvolutionProposalStatus.LOCKED
            self.rule_engine.apply_proposal(proposal)

        print(f"[EvolutionController] Proposal {proposal.id} submitted: {title}")
        return proposal

    def vote(
        self,
        proposal_id: str,
        voter: Node,
        decision: bool,
    ) -> bool:
        """
        投票

        Args:
            proposal_id: 提案ID
            voter: 投票节点
            decision: True=赞成, False=反对

        Returns:
            是否成功
        """
        proposal = self.rule_engine.evolution_proposals.get(proposal_id)
        if not proposal:
            return False

        if proposal.status != EvolutionProposalStatus.ACTIVE:
            return False

        # 检查是否已投票
        if voter.id in proposal.votes:
            return False

        # 添加投票
        proposal.add_vote(voter, decision, voter.weight)

        print(f"[EvolutionController] Vote recorded: {voter.name} -> {'approve' if decision else 'reject'}")

        # 检查是否达到通过条件
        self._check_voting_result(proposal)

        return True

    def _check_voting_result(self, proposal: EvolutionProposal):
        """检查投票结果"""
        total_weight = proposal.approve_weight + proposal.reject_weight

        # 计算所需权重
        if proposal.target_layer == EvolutionLayer.REGULATORY:
            required_majority = Constitution.REGULATORY_MAJORITY
        else:
            required_majority = 0.5

        # 计算当前赞成比例
        if total_weight > 0:
            approve_ratio = proposal.approve_weight / total_weight
        else:
            approve_ratio = 0

        # 检查是否通过
        if approve_ratio >= required_majority:
            # 进入冷却期
            self._enter_cooling_period(proposal)

    def _enter_cooling_period(self, proposal: EvolutionProposal):
        """进入冷却期"""
        # 获取冷却期长度
        if proposal.target_layer == EvolutionLayer.REGULATORY:
            cooling_period = Constitution.REGULATORY_COOLDOWN_DAYS * 24 * 3600
        else:
            cooling_period = 60  # 操作层冷却期较短

        proposal.status = EvolutionProposalStatus.LOCKED
        proposal.cooling_end_time = time.time() + cooling_period

        print(f"[EvolutionController] Proposal {proposal.id} entered cooling period")
        print(f"[EvolutionController] Cooling ends at: {time.ctime(proposal.cooling_end_time)}")

    def initiate_challenge(self, proposal_id: str, challenger: Node, reason: str) -> bool:
        """
        发起挑战/否决

        Args:
            proposal_id: 提案ID
            challenger: 挑战者
            reason: 理由

        Returns:
            是否成功
        """
        proposal = self.rule_engine.evolution_proposals.get(proposal_id)
        if not proposal:
            return False

        # 只有在LOCKED状态下可以挑战
        if proposal.status != EvolutionProposalStatus.LOCKED:
            return False

        # 只有中央节点可以挑战
        if challenger.role != NodeRole.CENTRAL:
            return False

        # 进入挑战期
        proposal.status = EvolutionProposalStatus.CHALLENGE

        # 记录挑战
        proposal.votes[challenger.id] = {
            "voter": challenger,
            "decision": False,
            "weight": challenger.weight,
            "reason": reason,
            "timestamp": time.time(),
        }

        # 拒绝提案
        proposal.status = EvolutionProposalStatus.REJECTED

        print(f"[EvolutionController] Proposal {proposal.id} challenged by {challenger.name}")
        print(f"[EvolutionController] Proposal {proposal.id} REJECTED")

        self._trigger_callback(proposal, EvolutionProposalStatus.REJECTED)

        return True

    def force_apply(self, proposal_id: str):
        """
        强制应用提案（用于紧急情况）

        Args:
            proposal_id: 提案ID

        Returns:
            是否成功
        """
        proposal = self.rule_engine.evolution_proposals.get(proposal_id)
        if not proposal:
            return False

        # 强制应用
        success = self.rule_engine.apply_proposal(proposal)
        return success

    def get_proposal(self, proposal_id: str) -> Optional[EvolutionProposal]:
        """获取提案"""
        return self.rule_engine.evolution_proposals.get(proposal_id)

    def get_all_proposals(self, status: EvolutionProposalStatus = None) -> List[EvolutionProposal]:
        """获取所有提案"""
        proposals = list(self.rule_engine.evolution_proposals.values())

        if status:
            proposals = [p for p in proposals if p.status == status]

        return proposals

    def get_pending_proposals(self) -> List[EvolutionProposal]:
        """获取待处理的提案"""
        return [
            p for p in self.rule_engine.evolution_proposals.values()
            if p.status in [
                EvolutionProposalStatus.DRAFT,
                EvolutionProposalStatus.ACTIVE,
                EvolutionProposalStatus.LOCKED,
            ]
        ]
