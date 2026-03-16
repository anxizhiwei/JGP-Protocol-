"""
Simple-JGP: 简易联合治理协议核心

一个用于验证分层治理逻辑的轻量级协议模拟器
"""

from .models import (
    Node, NodeRole, Proposal, ProposalStatus,
    Vote, VoteDecision, Message, MessageType,
    GovernanceRecord, TierThreshold
)

from .state_machine import (
    GovernanceStateMachine, RegionalReviewEngine,
    CentralReviewEngine, StateMachineError
)

from .consensus import (
    ConsensusEngine, ConsensusResult, WeightedVotingCalculator
)

from .bus import MessageBus, InMemoryBus, BusStats

from .node import (
    JGPNode, GrassrootsNode, RegionalNode, CentralNode,
    GovernanceSystem, NodeState
)

__version__ = "0.1.0"

__all__ = [
    # Models
    'Node', 'NodeRole', 'Proposal', 'ProposalStatus',
    'Vote', 'VoteDecision', 'Message', 'MessageType',
    'GovernanceRecord', 'TierThreshold',

    # State Machine
    'GovernanceStateMachine', 'RegionalReviewEngine',
    'CentralReviewEngine', 'StateMachineError',

    # Consensus
    'ConsensusEngine', 'ConsensusResult', 'WeightedVotingCalculator',

    # Bus
    'MessageBus', 'InMemoryBus', 'BusStats',

    # Node
    'JGPNode', 'GrassrootsNode', 'RegionalNode', 'CentralNode',
    'GovernanceSystem', 'NodeState',
]
