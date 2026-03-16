"""
JGP Protocol - Data Models
联合治理协议 - 数据模型定义

定义协议中使用的核心数据结构
"""
import uuid
import hashlib
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any


class NodeRole(Enum):
    """节点角色 - 对应治理层级"""
    CENTRAL = "central"        # 中央委员会 - 最终决策权
    REGIONAL = "regional"       # 区域委员会 - 协调与初审
    GRASSROOTS = "grassroots"   # 基层单位 - 提案发起


class ProposalStatus(Enum):
    """提案状态"""
    DRAFT = "draft"                     # 草案阶段
    REGIONAL_REVIEW = "regional_review" # 区域审议中
    CENTRAL_REVIEW = "central_review"   # 中央确权中
    PASSED = "passed"                   # 通过生效
    REJECTED = "rejected"              # 被否决
    VETOED = "vetoed"                  # 被否决（中央）


class VoteDecision(Enum):
    """投票决定"""
    APPROVE = "approve"   # 赞成
    REJECT = "reject"     # 反对
    ABSTAIN = "abstain"   # 弃权


class MessageType(Enum):
    """消息类型"""
    PROPOSE = "propose"           # 发起提案
    VOTE = "vote"                 # 投票
    RATIFY = "ratify"             # 批准
    VETO = "veto"                 # 否决
    STATE_CHANGE = "state_change" # 状态变更
    ACK = "ack"                   # 确认


@dataclass
class Node:
    """治理节点"""
    id: str
    name: str
    role: NodeRole
    region: str = ""

    # 权重（根据角色自动分配）
    @property
    def weight(self) -> int:
        weights = {
            NodeRole.CENTRAL: 100,
            NodeRole.REGIONAL: 10,
            NodeRole.GRASSROOTS: 1
        }
        return weights.get(self.role, 1)

    def __hash__(self):
        return hash(self.id)

    def __eq__(self, other):
        if not isinstance(other, Node):
            return False
        return self.id == other.id


@dataclass
class Proposal:
    """治理提案"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    title: str = ""
    content: str = ""
    proposer: Optional[Node] = None
    timestamp: float = field(default_factory=time.time)
    status: ProposalStatus = ProposalStatus.DRAFT

    signature: str = ""
    _original_content: str = ""
    _original_signer_id: str = ""

    votes: Dict[str, 'Vote'] = field(default_factory=dict)

    approve_weight: int = 0
    reject_weight: int = 0

    def add_vote(self, vote: 'Vote'):
        """添加投票"""
        old_vote = self.votes.get(vote.voter.id)
        if old_vote:
            if old_vote.decision == VoteDecision.APPROVE:
                self.approve_weight -= old_vote.voter.weight
            elif old_vote.decision == VoteDecision.REJECT:
                self.reject_weight -= old_vote.voter.weight

        self.votes[vote.voter.id] = vote

        if vote.decision == VoteDecision.APPROVE:
            self.approve_weight += vote.voter.weight
        elif vote.decision == VoteDecision.REJECT:
            self.reject_weight += vote.voter.weight

    def get_approve_votes(self) -> List['Vote']:
        """获取赞成票"""
        return [v for v in self.votes.values() if v.decision == VoteDecision.APPROVE]

    def get_reject_votes(self) -> List['Vote']:
        """获取反对票"""
        return [v for v in self.votes.values() if v.decision == VoteDecision.REJECT]

    def sign(self, node: Node):
        """模拟签名 - 包含提案人ID绑定"""
        if self.proposer and node.id != self.proposer.id:
            raise ValueError(f"Only the original proposer can sign this proposal")
        data = f"{self.id}:{self.title}:{self.content}:{node.id}:{self.timestamp}"
        self.signature = hashlib.sha256(data.encode()).hexdigest()[:32]
        self._original_content = self.content
        self._original_signer_id = node.id

    def verify_signature(self) -> bool:
        """验证签名是否有效"""
        if not self.signature:
            return False
        if not self._original_content or not self._original_signer_id:
            return False
        if self.content != self._original_content:
            return False
        data = f"{self.id}:{self.title}:{self._original_content}:{self._original_signer_id}:{self.timestamp}"
        expected = hashlib.sha256(data.encode()).hexdigest()[:32]
        return self.signature == expected

    def is_tampered(self) -> bool:
        """检查内容是否被篡改"""
        return self.content != self._original_content


@dataclass
class Vote:
    """投票"""
    proposal_id: str
    voter: Node
    decision: VoteDecision
    timestamp: float = field(default_factory=time.time)
    reason: str = ""
    signature: str = ""

    def sign(self):
        """模拟签名"""
        data = f"{self.proposal_id}:{self.voter.id}:{self.decision.value}"
        self.signature = hashlib.sha256(data.encode()).hexdigest()[:16]


@dataclass
class Message:
    """节点间消息"""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    msg_type: MessageType = MessageType.PROPOSE
    sender: Optional[Node] = None
    receiver: Optional[Node] = None
    proposal: Optional[Proposal] = None
    vote: Optional[Vote] = None
    timestamp: float = field(default_factory=time.time)
    payload: Dict[str, Any] = field(default_factory=dict)

    def __str__(self):
        sender_name = self.sender.name if self.sender else "System"
        if self.msg_type == MessageType.PROPOSE:
            return f"[{self.msg_type.value}] {sender_name} -> 广播提案: {self.proposal.title}"
        elif self.msg_type == MessageType.VOTE:
            return f"[{self.msg_type.value}] {sender_name} -> 投票: {self.vote.decision.value}"
        elif self.msg_type == MessageType.RATIFY:
            return f"[{self.msg_type.value}] {sender_name} -> 批准提案"
        elif self.msg_type == MessageType.VETO:
            return f"[{self.msg_type.value}] {sender_name} -> 否决提案"
        else:
            return f"[{self.msg_type.value}] {sender_name}"


@dataclass
class GovernanceRecord:
    """治理记录（账本条目）"""
    proposal: Proposal
    executed_at: float = field(default_factory=time.time)
    executed_by: Optional[Node] = None
    result: str = ""

    def __str__(self):
        return f"[{self.proposal.status.value}] {self.proposal.title} - {self.result}"


class TierThreshold:
    """层级阈值配置"""

    # 区域审议阈值（超过此权重比例即通过）
    REGIONAL_THRESHOLD = 0.5  # 50%

    # 中央确权需要的区域通过率
    CENTRAL_REQUIRED_APPROVAL = 0.5  # 需要50%以上区域赞成

    # 中央一票否决权重
    CENTRAL_VETO_WEIGHT = 100  # 中央权重等于否决
