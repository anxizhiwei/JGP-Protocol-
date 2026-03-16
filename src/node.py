"""
JGP Protocol - Node Simulation
联合治理协议 - 节点模拟

模拟网络中的治理节点
"""
import threading
import time
import random
from typing import Optional, List, Dict, Callable
from enum import Enum

from .models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType,
    GovernanceRecord
)
from .bus import MessageBus
from .consensus import ConsensusEngine
from .state_machine import GovernanceStateMachine


class NodeState(Enum):
    """节点状态"""
    IDLE = "idle"
    RUNNING = "running"
    PROCESSING = "processing"
    SHUTDOWN = "shutdown"


class JGPNode:
    """
    治理节点基类
    """

    def __init__(
        self,
        node: Node,
        bus: MessageBus,
        consensus_engine: ConsensusEngine
    ):
        self.node = node
        self.bus = bus
        self.consensus = consensus_engine

        # 状态
        self.state = NodeState.IDLE
        self.state_machine = GovernanceStateMachine()

        # 本地存储
        self.proposals: Dict[str, Proposal] = {}
        self.ledger: List[GovernanceRecord] = []

        # 运行时
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.lock = threading.RLock()

        # 回调
        self.on_proposal_update: Optional[Callable] = None
        self.on_state_change: Optional[Callable] = None

        # 注册到总线
        self.bus.register_node(self.node)

        # 订阅消息
        self._setup_subscriptions()

    def _setup_subscriptions(self):
        """设置消息订阅"""
        # 订阅所有类型的消息（用于处理）
        self.bus.subscribe(MessageType.PROPOSE, self._handle_proposal_msg)
        self.bus.subscribe(MessageType.VOTE, self._handle_vote_msg)
        self.bus.subscribe(MessageType.RATIFY, self._handle_ratify_msg)
        self.bus.subscribe(MessageType.VETO, self._handle_veto_msg)
        self.bus.subscribe(MessageType.STATE_CHANGE, self._handle_state_change_msg)

    def start(self):
        """启动节点"""
        if self.running:
            return

        self.running = True
        self.state = NodeState.RUNNING

        # 启动消息处理线程
        self.thread = threading.Thread(target=self._message_loop, daemon=True)
        self.thread.start()

        print(f"  [Node] {self.node.name} ({self.node.role.value}) started")

    def stop(self):
        """停止节点"""
        self.running = False
        self.state = NodeState.SHUTDOWN

        if self.thread:
            self.thread.join(timeout=2.0)

        print(f"  [Node] {self.node.name} stopped")

    def _message_loop(self):
        """消息处理循环"""
        while self.running:
            # 接收消息
            message = self.bus.receive(self.node.id, timeout=0.1)
            if message:
                self._process_message(message)

    def _process_message(self, message: Message):
        """处理消息"""
        with self.lock:
            self.state = NodeState.PROCESSING

            try:
                if message.msg_type == MessageType.PROPOSE:
                    self._handle_proposal_msg(message)
                elif message.msg_type == MessageType.VOTE:
                    self._handle_vote_msg(message)
                elif message.msg_type == MessageType.RATIFY:
                    self._handle_ratify_msg(message)
                elif message.msg_type == MessageType.VETO:
                    self._handle_veto_msg(message)
                elif message.msg_type == MessageType.STATE_CHANGE:
                    self._handle_state_change_msg(message)
            except Exception as e:
                print(f"  [Node] Error processing message: {e}")
            finally:
                self.state = NodeState.RUNNING

    def submit_proposal(self, title: str, content: str) -> Proposal:
        """
        发起提案

        Args:
            title: 提案标题
            content: 提案内容

        Returns:
            创建的提案
        """
        proposal = Proposal(
            title=title,
            content=content,
            proposer=self.node,
            status=ProposalStatus.DRAFT
        )

        # 签名
        proposal.sign(self.node)

        # 本地存储
        self.proposals[proposal.id] = proposal
        self.state_machine.initialize(proposal)

        # 不直接广播，让协调器处理流程
        # 协调器会检测到DRAFT状态的提案并开始治理流程

        print(f"  [Proposal] {self.node.name} submitted: {title}")

        return proposal

    def vote(self, proposal_id: str, decision: VoteDecision, reason: str = "") -> Vote:
        """
        投票

        Args:
            proposal_id: 提案ID
            decision: 投票决定
            reason: 理由

        Returns:
            投票
        """
        proposal = self.proposals.get(proposal_id)
        if not proposal:
            raise ValueError(f"Proposal {proposal_id} not found")

        vote = Vote(
            proposal_id=proposal_id,
            voter=self.node,
            decision=decision,
            reason=reason
        )
        vote.sign()

        # 添加到提案
        proposal.add_vote(vote)

        # 广播投票
        message = Message(
            msg_type=MessageType.VOTE,
            sender=self.node,
            vote=vote
        )
        self.bus.publish(message)

        return vote

    # 消息处理方法（子类可重写）

    def _handle_proposal_msg(self, message: Message):
        """处理提案消息"""
        proposal = message.proposal
        if not proposal:
            return

        # 本地存储
        self.proposals[proposal.id] = proposal

        print(f"  [Receive] {self.node.name} received proposal: {proposal.title}")

    def _handle_vote_msg(self, message: Message):
        """处理投票消息"""
        vote = message.vote
        if not vote:
            return

        proposal = self.proposals.get(vote.proposal_id)
        if not proposal:
            return

        # 添加投票
        proposal.add_vote(vote)

        print(f"  [Vote] {self.node.name} recorded vote: {vote.decision.value}")

    def _handle_ratify_msg(self, message: Message):
        """处理批准消息"""
        print(f"  [Ratify] {self.node.name} received ratification")

    def _handle_veto_msg(self, message: Message):
        """处理否决消息"""
        print(f"  [Veto] {self.node.name} received veto")

    def _handle_state_change_msg(self, message: Message):
        """处理状态变更消息"""
        if message.proposal:
            proposal = message.proposal
            # 更新本地存储的提案
            self.proposals[proposal.id] = proposal

    def get_proposal(self, proposal_id: str) -> Optional[Proposal]:
        """获取提案"""
        return self.proposals.get(proposal_id)

    def get_ledger(self) -> List[GovernanceRecord]:
        """获取账本"""
        return self.ledger.copy()


class GrassrootsNode(JGPNode):
    """
    基层单位节点

    权限：发起提案、查看状态
    """

    def __init__(self, node: Node, bus: MessageBus, consensus_engine: ConsensusEngine):
        super().__init__(node, bus, consensus_engine)
        self.voting_enabled = False  # 基层默认不能投票


class RegionalNode(JGPNode):
    """
    区域委员会节点

    权限：投票、聚合意见
    """

    def __init__(self, node: Node, bus: MessageBus, consensus_engine: ConsensusEngine):
        super().__init__(node, bus, consensus_engine)
        self.voting_enabled = True
        self.auto_vote = True  # 自动投票
        self.approval_rate = 0.7  # 默认赞成率

    def set_approval_rate(self, rate: float):
        """设置赞成率"""
        self.approval_rate = max(0, min(1, rate))

    def _handle_proposal_msg(self, message: Message):
        """处理提案消息 - 只对区域审议状态的提案投票"""
        super()._handle_proposal_msg(message)

        # 只对区域审议状态的提案进行投票
        if self.auto_vote and message.proposal:
            proposal = message.proposal
            print(f"  [Regional] {self.node.name} received proposal: status={proposal.status.value}")

            # 只有在REGIONAL_REVIEW状态才投票
            if proposal.status == ProposalStatus.REGIONAL_REVIEW:
                # 检查是否已经投票
                if self.node.id not in proposal.votes:
                    # 模拟投票决策
                    if random.random() < self.approval_rate:
                        print(f"  [Regional] {self.node.name} voting APPROVE")
                        self.vote(proposal.id, VoteDecision.APPROVE, "Regional approval")
                    else:
                        print(f"  [Regional] {self.node.name} voting REJECT")
                        self.vote(proposal.id, VoteDecision.REJECT, "Regional rejection")
                else:
                    print(f"  [Regional] {self.node.name} already voted")


class CentralNode(JGPNode):
    """
    中央委员会节点

    权限：最终批准、一票否决
    """

    def __init__(self, node: Node, bus: MessageBus, consensus_engine: ConsensusEngine):
        super().__init__(node, bus, consensus_engine)
        self.voting_enabled = True
        self.auto_ratify = True  # 自动批准
        self.can_veto = True  # 可以否决
        self.veto_rate = 0.1  # 默认否决率

    def set_veto_rate(self, rate: float):
        """设置否决率"""
        self.veto_rate = max(0, min(1, rate))

    def _handle_proposal_msg(self, message: Message):
        """处理提案消息"""
        super()._handle_proposal_msg(message)

        proposal = message.proposal
        if not proposal:
            return

        # 检查是否进入中央审议阶段
        if proposal.status == ProposalStatus.CENTRAL_REVIEW:
            self._process_central_review(proposal)

    def _process_central_review(self, proposal: Proposal):
        """处理中央审议"""
        print(f"  [Central] {self.node.name} reviewing proposal: {proposal.title}")

        # 投票
        if self.can_veto and random.random() < self.veto_rate:
            # 否决
            self.vote(proposal.id, VoteDecision.REJECT, "Central veto")
            self._broadcast_veto(proposal)
        elif self.auto_ratify:
            # 批准
            self.vote(proposal.id, VoteDecision.APPROVE, "Central approval")
            self._broadcast_ratify(proposal)

    def _broadcast_ratify(self, proposal: Proposal):
        """广播批准"""
        message = Message(
            msg_type=MessageType.RATIFY,
            sender=self.node,
            proposal=proposal
        )
        self.bus.publish(message)

    def _broadcast_veto(self, proposal: Proposal):
        """广播否决"""
        message = Message(
            msg_type=MessageType.VETO,
            sender=self.node,
            proposal=proposal
        )
        self.bus.publish(message)


class GovernanceCoordinator:
    """
    治理流程协调器

    负责管理提案的状态转换流程
    """

    def __init__(self, system: 'GovernanceSystem'):
        self.system = system
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.lock = threading.RLock()

    def start(self):
        """启动协调器"""
        self.running = True
        self.thread = threading.Thread(target=self._coordinator_loop, daemon=True)
        self.thread.start()
        print("  [Coordinator] Governance coordinator started")

    def stop(self):
        """停止协调器"""
        self.running = False

    def _coordinator_loop(self):
        """协调器主循环"""
        while self.running:
            self._check_pending_proposals()
            time.sleep(0.5)  # 等待节点投票

    def _check_pending_proposals(self):
        """检查待处理的提案"""
        with self.lock:
            for node in self.system.all_nodes:
                for proposal in node.proposals.values():
                    self._process_proposal(proposal)

    def _process_proposal(self, proposal: Proposal):
        """处理提案状态转换"""
        # DRAFT -> REGIONAL_REVIEW
        if proposal.status == ProposalStatus.DRAFT:
            # 接收到提案后，自动进入区域审议
            proposal.status = ProposalStatus.REGIONAL_REVIEW
            # 广播提案给区域节点进行投票
            msg = Message(
                msg_type=MessageType.PROPOSE,
                proposal=proposal,
            )
            self.system.bus.publish(msg)
            print(f"  [Coordinator] Proposal {proposal.id} -> REGIONAL_REVIEW (broadcasting)")

        # REGIONAL_REVIEW -> CENTRAL_REVIEW
        elif proposal.status == ProposalStatus.REGIONAL_REVIEW:
            # 检查是否达到区域阈值
            regional_nodes_list = [n.node for n in self.system.regional_nodes]
            result = self.system.consensus.check_regional_consensus(
                proposal, regional_nodes_list
            )

            print(f"  [Coordinator] Regional check: {result.reached}, weight={proposal.approve_weight}/{result.total_weight}")

            if result.reached:
                proposal.status = ProposalStatus.CENTRAL_REVIEW
                # 广播给中央节点
                msg = Message(
                    msg_type=MessageType.PROPOSE,
                    proposal=proposal,
                )
                self.system.bus.publish(msg)
                print(f"  [Coordinator] Proposal {proposal.id} -> CENTRAL_REVIEW (broadcasting)")

        # CENTRAL_REVIEW -> PASSED/VETOED
        elif proposal.status == ProposalStatus.CENTRAL_REVIEW:
            # 检查中央决策
            central_nodes_list = [n.node for n in self.system.central_nodes]
            result = self.system.consensus.check_central_consensus(
                proposal, central_nodes_list
            )

            if result.reached:
                proposal.status = ProposalStatus.PASSED
                print(f"  [Coordinator] Proposal {proposal.id} -> PASSED")
            elif self.system.consensus.central_engine.should_veto(proposal):
                proposal.status = ProposalStatus.VETOED
                print(f"  [Coordinator] Proposal {proposal.id} -> VETOED")
            else:
                # 检查是否有足够的赞成票
                if proposal.approve_weight >= 100:  # 中央权重
                    proposal.status = ProposalStatus.PASSED
                    print(f"  [Coordinator] Proposal {proposal.id} -> PASSED (by weight)")


class GovernanceSystem:
    """
    治理系统

    管理所有节点和治理流程
    """

    def __init__(self):
        self.bus = MessageBus()
        self.consensus = ConsensusEngine()

        # 节点
        self.central_nodes: List[CentralNode] = []
        self.regional_nodes: List[RegionalNode] = []
        self.grassroots_nodes: List[GrassrootsNode] = []

        # 所有节点
        self.all_nodes: List[JGPNode] = []

        # 协调器
        self.coordinator: Optional[GovernanceCoordinator] = None

    def create_node(
        self,
        name: str,
        role: NodeRole,
        region: str = ""
    ) -> JGPNode:
        """
        创建节点

        Args:
            name: 节点名称
            role: 节点角色
            region: 区域

        Returns:
            创建的节点
        """
        node = Node(
            id=f"{role.value}-{name}-{random.randint(1000, 9999)}",
            name=name,
            role=role,
            region=region
        )

        if role == NodeRole.CENTRAL:
            central = CentralNode(node, self.bus, self.consensus)
            self.central_nodes.append(central)
            self.all_nodes.append(central)
        elif role == NodeRole.REGIONAL:
            regional = RegionalNode(node, self.bus, self.consensus)
            self.regional_nodes.append(regional)
            self.all_nodes.append(regional)
        else:
            grassroots = GrassrootsNode(node, self.bus, self.consensus)
            self.grassroots_nodes.append(grassroots)
            self.all_nodes.append(grassroots)

        return self.all_nodes[-1]

    def setup_default_topology(self):
        """设置默认拓扑"""
        # 1个中央节点
        self.create_node("中央委员会", NodeRole.CENTRAL, "北京")

        # 3个区域节点
        self.create_node("华东区域", NodeRole.REGIONAL, "上海")
        self.create_node("华南区域", NodeRole.REGIONAL, "广州")
        self.create_node("华北区域", NodeRole.REGIONAL, "北京")

        # 5个基层节点
        for i in range(5):
            self.create_node(f"基层单位{i+1}", NodeRole.GRASSROOTS, f"区{i+1}")

    def start_all(self):
        """启动所有节点"""
        for node in self.all_nodes:
            node.start()

        # 启动协调器
        self.coordinator = GovernanceCoordinator(self)
        self.coordinator.start()

        print(f"\n[System] All {len(self.all_nodes)} nodes started\n")

    def stop_all(self):
        """停止所有节点"""
        # 停止协调器
        if self.coordinator:
            self.coordinator.stop()

        for node in self.all_nodes:
            node.stop()

    def get_nodes_by_role(self, role: NodeRole) -> List[JGPNode]:
        """按角色获取节点"""
        if role == NodeRole.CENTRAL:
            return self.central_nodes
        elif role == NodeRole.REGIONAL:
            return self.regional_nodes
        else:
            return self.grassroots_nodes

    def submit_proposal(self, title: str, content: str, from_node: Optional[GrassrootsNode] = None) -> Proposal:
        """
        提交提案

        Args:
            title: 标题
            content: 内容
            from_node: 发起节点（默认为第一个基层节点）

        Returns:
            提案
        """
        if from_node is None:
            from_node = self.grassroots_nodes[0]

        return from_node.submit_proposal(title, content)

    def wait_for_consensus(self, proposal_id: str, timeout: float = 10.0) -> ProposalStatus:
        """
        等待共识达成

        Args:
            proposal_id: 提案ID
            timeout: 超时时间

        Returns:
            最终状态
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            # 检查所有节点的提案状态
            for node in self.all_nodes:
                proposal = node.get_proposal(proposal_id)
                if proposal and proposal.status in [
                    ProposalStatus.PASSED,
                    ProposalStatus.REJECTED,
                    ProposalStatus.VETOED
                ]:
                    return proposal.status

            time.sleep(0.1)

        return ProposalStatus.REJECTED  # 超时

    def print_status(self):
        """打印系统状态"""
        print("\n" + "="*60)
        print("治理系统状态")
        print("="*60)
        print(f"中央节点: {len(self.central_nodes)}")
        print(f"区域节点: {len(self.regional_nodes)}")
        print(f"基层节点: {len(self.grassroots_nodes)}")
        print(f"消息统计: {self.bus.get_stats()}")
        print(f"共识统计: {self.consensus.get_stats()}")
        print("="*60 + "\n")
