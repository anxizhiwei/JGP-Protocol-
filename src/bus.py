"""
JGP Protocol - Message Bus
联合治理协议 - 消息总线

模拟节点间的消息传递
"""
import queue
import threading
from typing import Dict, List, Callable, Optional, Any
from dataclasses import dataclass, field
from collections import defaultdict

from .models import Message, MessageType, Node, NodeRole, Proposal, Vote


@dataclass
class BusStats:
    """消息总线统计"""
    messages_sent: int = 0
    messages_received: int = 0
    broadcasts: int = 0
    direct_messages: int = 0


class MessageBus:
    """
    消息总线

    提供发布-订阅模式的消息传递
    """

    def __init__(self):
        self.queues: Dict[str, queue.Queue] = {}
        self.subscribers: Dict[MessageType, List[Callable]] = defaultdict(list)
        self.global_subscribers: List[Callable] = []
        self.message_history: List[Message] = []
        self.stats = BusStats()
        self.lock = threading.RLock()
        self._node_roles: Dict[str, NodeRole] = {}

    def register_node(self, node: Node):
        """注册节点"""
        with self.lock:
            if node.id not in self.queues:
                self.queues[node.id] = queue.Queue()
                self._node_roles[node.id] = node.role
                print(f"  [Bus] Registered node: {node.name} ({node.role.value})")

    def unregister_node(self, node_id: str):
        """注销节点"""
        with self.lock:
            if node_id in self.queues:
                del self.queues[node_id]
            if node_id in self._node_roles:
                del self._node_roles[node_id]

    def subscribe(self, msg_type: MessageType, callback: Callable):
        with self.lock:
            self.subscribers[msg_type].append(callback)

    def subscribe_all(self, callback: Callable):
        with self.lock:
            self.global_subscribers.append(callback)

    def _validate_message_permission(self, message: Message) -> bool:
        """验证消息发送者权限"""
        if message.msg_type in [MessageType.RATIFY, MessageType.VETO]:
            if not message.sender:
                return False
            if message.sender.role not in [NodeRole.CENTRAL, NodeRole.REGIONAL]:
                return False
        if message.sender and message.sender.id not in self.queues:
            return False
        return True

    def publish(self, message: Message):
        with self.lock:
            if not self._validate_message_permission(message):
                if message.sender:
                    print(f"  [Bus] Permission denied: {message.sender.name} cannot send {message.msg_type.value}")
                return
            
            self.stats.messages_sent += 1
            self.stats.broadcasts += 1
            self.message_history.append(message)

            for node_id, node_queue in self.queues.items():
                if message.sender and message.sender.id == node_id:
                    continue
                try:
                    node_queue.put_nowait(message)
                except queue.Full:
                    pass

            self._notify_subscribers(message)

    def send(self, message: Message, receiver_id: str):
        with self.lock:
            self.stats.messages_sent += 1
            self.stats.direct_messages += 1
            self.message_history.append(message)

            if receiver_id in self.queues:
                try:
                    self.queues[receiver_id].put_nowait(message)
                except queue.Full:
                    pass

            self._notify_subscribers(message)

    def receive(self, node_id: str, timeout: float = 1.0) -> Optional[Message]:
        with self.lock:
            if node_id not in self.queues:
                return None
            node_queue = self.queues[node_id]

        try:
            message = node_queue.get(timeout=timeout)
            self.stats.messages_received += 1
            return message
        except queue.Empty:
            return None

    def receive_all(self, node_id: str) -> List[Message]:
        messages = []
        while True:
            msg = self.receive(node_id, timeout=0.01)
            if msg is None:
                break
            messages.append(msg)
        return messages

    def _notify_subscribers(self, message: Message):
        if message.msg_type in self.subscribers:
            for callback in self.subscribers[message.msg_type]:
                try:
                    callback(message)
                except Exception as e:
                    print(f"  [Bus] Subscriber error: {e}")

        for callback in self.global_subscribers:
            try:
                callback(message)
            except Exception as e:
                print(f"  [Bus] Global subscriber error: {e}")

    def get_history(self, limit: int = 100) -> List[Message]:
        with self.lock:
            return self.message_history[-limit:]

    def get_stats(self) -> BusStats:
        with self.lock:
            return BusStats(
                messages_sent=self.stats.messages_sent,
                messages_received=self.stats.messages_received,
                broadcasts=self.stats.broadcasts,
                direct_messages=self.stats.direct_messages
            )

    def clear(self):
        with self.lock:
            for q in self.queues.values():
                while not q.empty():
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        break
            self.message_history.clear()


class InMemoryBus(MessageBus):
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            super().__init__()
            self._initialized = True

    @classmethod
    def get_instance(cls) -> 'InMemoryBus':
        return cls()

    @classmethod
    def reset(cls):
        with cls._lock:
            if cls._instance is not None:
                cls._instance.clear()
            cls._instance = None
