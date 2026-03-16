"""
JGP Protocol - Security Enhancement Module
安全增强模块：实现报告中的安全建议
"""
import time
import threading
import hashlib
import secrets
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict, deque


class AuthenticationMethod(Enum):
    """认证方法"""
    PASSWORD = "password"
    PUBLIC_KEY = "public_key"
    CERTIFICATE = "certificate"
    MULTI_FACTOR = "multi_factor"


@dataclass
class NodeCredential:
    """节点凭证"""
    node_id: str
    auth_token: str
    public_key: Optional[str] = None
    certificate: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None
    last_authenticated: float = field(default_factory=time.time)
    failed_attempts: int = 0
    locked: bool = False


@dataclass
class AuthenticationRecord:
    """认证记录"""
    node_id: str
    timestamp: float
    success: bool
    ip_address: Optional[str] = None
    method: AuthenticationMethod = AuthenticationMethod.PUBLIC_KEY


class NodeAuthenticator:
    """节点身份认证器"""
    
    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_DURATION = 3600  # 1 hour
    TOKEN_VALIDITY = 86400  # 24 hours
    
    def __init__(self):
        self._credentials: Dict[str, NodeCredential] = {}
        self._auth_records: deque = deque(maxlen=10000)
        self._active_sessions: Dict[str, float] = {}
        self._lock = threading.RLock()
        self._revoked_tokens: Set[str] = set()
    
    def register_node(self, node_id: str, public_key: str = None,
                      certificate: str = None) -> str:
        """注册节点"""
        with self._lock:
            auth_token = secrets.token_urlsafe(32)
            
            credential = NodeCredential(
                node_id=node_id,
                auth_token=auth_token,
                public_key=public_key,
                certificate=certificate,
                expires_at=time.time() + self.TOKEN_VALIDITY
            )
            
            self._credentials[node_id] = credential
            return auth_token
    
    def authenticate(self, node_id: str, token: str,
                     ip_address: str = None) -> Tuple[bool, str]:
        """认证节点"""
        with self._lock:
            if node_id not in self._credentials:
                self._record_auth(node_id, False, ip_address)
                return False, "Node not registered"
            
            credential = self._credentials[node_id]
            
            if credential.locked:
                if time.time() - credential.last_authenticated < self.LOCKOUT_DURATION:
                    self._record_auth(node_id, False, ip_address)
                    return False, "Account locked"
                else:
                    credential.locked = False
                    credential.failed_attempts = 0
            
            if token in self._revoked_tokens:
                self._record_auth(node_id, False, ip_address)
                return False, "Token revoked"
            
            if credential.auth_token != token:
                credential.failed_attempts += 1
                if credential.failed_attempts >= self.MAX_FAILED_ATTEMPTS:
                    credential.locked = True
                self._record_auth(node_id, False, ip_address)
                return False, "Invalid token"
            
            if credential.expires_at and time.time() > credential.expires_at:
                self._record_auth(node_id, False, ip_address)
                return False, "Token expired"
            
            credential.last_authenticated = time.time()
            credential.failed_attempts = 0
            self._active_sessions[node_id] = time.time()
            
            self._record_auth(node_id, True, ip_address)
            return True, "Authenticated"
    
    def revoke_token(self, node_id: str):
        """撤销令牌"""
        with self._lock:
            if node_id in self._credentials:
                self._revoked_tokens.add(self._credentials[node_id].auth_token)
                del self._credentials[node_id]
            if node_id in self._active_sessions:
                del self._active_sessions[node_id]
    
    def _record_auth(self, node_id: str, success: bool, ip_address: str):
        """记录认证"""
        record = AuthenticationRecord(
            node_id=node_id,
            timestamp=time.time(),
            success=success,
            ip_address=ip_address
        )
        self._auth_records.append(record)
    
    def get_active_sessions(self) -> Dict[str, float]:
        """获取活跃会话"""
        with self._lock:
            return dict(self._active_sessions)
    
    def get_auth_statistics(self) -> Dict[str, Any]:
        """获取认证统计"""
        with self._lock:
            records = list(self._auth_records)
            
            success_count = sum(1 for r in records if r.success)
            fail_count = len(records) - success_count
            
            return {
                'total_attempts': len(records),
                'successful': success_count,
                'failed': fail_count,
                'active_sessions': len(self._active_sessions),
                'registered_nodes': len(self._credentials)
            }


class AnomalyType(Enum):
    """异常类型"""
    RAPID_VOTING = "rapid_voting"
    PATTERN_VOTING = "pattern_voting"
    COORDINATED_VOTING = "coordinated_voting"
    UNUSUAL_WEIGHT = "unusual_weight"
    SUSPICIOUS_TIMING = "suspicious_timing"


@dataclass
class AnomalyAlert:
    """异常警报"""
    anomaly_type: AnomalyType
    node_ids: List[str]
    timestamp: float
    severity: str
    description: str
    details: Dict[str, Any] = field(default_factory=dict)


class VotingAnomalyDetector:
    """投票异常检测器"""
    
    RAPID_VOTE_THRESHOLD = 10  # 10 votes per second
    PATTERN_WINDOW = 100
    COORDINATION_THRESHOLD = 0.8
    
    def __init__(self):
        self._vote_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self._global_vote_times: deque = deque(maxlen=10000)
        self._alerts: List[AnomalyAlert] = []
        self._lock = threading.RLock()
        self._node_fingerprints: Dict[str, List[float]] = defaultdict(list)
    
    def record_vote(self, node_id: str, proposal_id: str, decision: str, weight: float):
        """记录投票"""
        with self._lock:
            timestamp = time.time()
            
            self._vote_history[node_id].append({
                'timestamp': timestamp,
                'proposal_id': proposal_id,
                'decision': decision,
                'weight': weight
            })
            
            self._global_vote_times.append({
                'node_id': node_id,
                'timestamp': timestamp
            })
            
            self._check_anomalies(node_id)
    
    def _check_anomalies(self, node_id: str):
        """检查异常"""
        votes = list(self._vote_history[node_id])
        
        if len(votes) < 2:
            return
        
        recent_votes = [v for v in votes if time.time() - v['timestamp'] < 1.0]
        if len(recent_votes) > self.RAPID_VOTE_THRESHOLD:
            self._add_alert(AnomalyType.RAPID_VOTING, [node_id], 'high',
                           f'Node {node_id} voted {len(recent_votes)} times in 1 second')
        
        if len(votes) >= self.PATTERN_WINDOW:
            decisions = [v['decision'] for v in votes[-self.PATTERN_WINDOW:]]
            if len(set(decisions)) == 1:
                self._add_alert(AnomalyType.PATTERN_VOTING, [node_id], 'medium',
                               f'Node {node_id} has identical votes for {self.PATTERN_WINDOW} proposals')
        
        self._check_coordination()
    
    def _check_coordination(self):
        """检查协同投票"""
        recent_global = [v for v in self._global_vote_times 
                        if time.time() - v['timestamp'] < 5.0]
        
        if len(recent_global) < 10:
            return
        
        node_vote_times = defaultdict(list)
        for v in recent_global:
            node_vote_times[v['node_id']].append(v['timestamp'])
        
        if len(node_vote_times) < 3:
            return
        
        nodes = list(node_vote_times.keys())
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                times1 = node_vote_times[nodes[i]]
                times2 = node_vote_times[nodes[j]]
                
                correlation = self._calculate_correlation(times1, times2)
                if correlation > self.COORDINATION_THRESHOLD:
                    self._add_alert(AnomalyType.COORDINATED_VOTING,
                                   [nodes[i], nodes[j]], 'high',
                                   f'Suspected coordinated voting between {nodes[i]} and {nodes[j]}',
                                   {'correlation': correlation})
    
    def _calculate_correlation(self, times1: List[float], times2: List[float]) -> float:
        """计算时间相关性"""
        if not times1 or not times2:
            return 0.0
        
        window = 1.0
        matches = 0
        for t1 in times1:
            for t2 in times2:
                if abs(t1 - t2) < window:
                    matches += 1
                    break
        
        return matches / min(len(times1), len(times2))
    
    def _add_alert(self, anomaly_type: AnomalyType, node_ids: List[str],
                   severity: str, description: str, details: dict = None):
        """添加警报"""
        alert = AnomalyAlert(
            anomaly_type=anomaly_type,
            node_ids=node_ids,
            timestamp=time.time(),
            severity=severity,
            description=description,
            details=details or {}
        )
        self._alerts.append(alert)
        print(f"  [Anomaly] {severity.upper()}: {description}")
    
    def get_alerts(self, limit: int = 100) -> List[AnomalyAlert]:
        """获取警报"""
        with self._lock:
            return self._alerts[-limit:]
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计"""
        with self._lock:
            return {
                'total_votes_tracked': sum(len(v) for v in self._vote_history.values()),
                'nodes_tracked': len(self._vote_history),
                'alert_count': len(self._alerts),
                'alerts_by_type': dict(Counter(a.anomaly_type.value for a in self._alerts))
            }


from collections import Counter


class SybilAttackDetector:
    """女巫攻击检测器"""
    
    def __init__(self):
        self._node_fingerprints: Dict[str, Dict[str, Any]] = {}
        self._ip_to_nodes: Dict[str, Set[str]] = defaultdict(set)
        self._behavior_clusters: Dict[str, Set[str]] = defaultdict(set)
        self._alerts: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
    
    def register_node(self, node_id: str, ip_address: str = None,
                      metadata: dict = None):
        """注册节点"""
        with self._lock:
            fingerprint = self._generate_fingerprint(node_id, metadata)
            
            self._node_fingerprints[node_id] = {
                'fingerprint': fingerprint,
                'ip_address': ip_address,
                'registration_time': time.time(),
                'metadata': metadata or {}
            }
            
            if ip_address:
                self._ip_to_nodes[ip_address].add(node_id)
                self._check_ip_clustering(ip_address)
    
    def _generate_fingerprint(self, node_id: str, metadata: dict) -> str:
        """生成指纹"""
        data = json.dumps({
            'node_id': node_id,
            'metadata': metadata or {}
        }, sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()[:16]
    
    def _check_ip_clustering(self, ip_address: str):
        """检查IP聚集"""
        nodes = self._ip_to_nodes[ip_address]
        
        if len(nodes) > 5:
            self._alerts.append({
                'type': 'ip_clustering',
                'ip_address': ip_address,
                'node_count': len(nodes),
                'nodes': list(nodes),
                'timestamp': time.time()
            })
            print(f"  [Sybil] Warning: {len(nodes)} nodes from IP {ip_address}")
    
    def analyze_behavior(self, node_id: str, actions: List[Dict]):
        """分析行为"""
        with self._lock:
            if node_id not in self._node_fingerprints:
                return
            
            behavior_hash = self._hash_behavior(actions)
            
            for other_id, fp in self._node_fingerprints.items():
                if other_id == node_id:
                    continue
                
                other_behavior = fp.get('last_behavior_hash')
                if other_behavior == behavior_hash:
                    self._behavior_clusters[behavior_hash].add(node_id)
                    self._behavior_clusters[behavior_hash].add(other_id)
                    
                    cluster_size = len(self._behavior_clusters[behavior_hash])
                    if cluster_size > 3:
                        self._alerts.append({
                            'type': 'behavior_similarity',
                            'nodes': list(self._behavior_clusters[behavior_hash]),
                            'timestamp': time.time()
                        })
            
            self._node_fingerprints[node_id]['last_behavior_hash'] = behavior_hash
    
    def _hash_behavior(self, actions: List[Dict]) -> str:
        """哈希行为"""
        data = json.dumps(actions, sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()[:16]
    
    def get_sybil_risk(self, node_id: str) -> float:
        """获取女巫风险"""
        with self._lock:
            if node_id not in self._node_fingerprints:
                return 0.0
            
            fp = self._node_fingerprints[node_id]
            risk = 0.0
            
            ip = fp.get('ip_address')
            if ip and len(self._ip_to_nodes.get(ip, set())) > 3:
                risk += 0.3
            
            behavior_hash = fp.get('last_behavior_hash')
            if behavior_hash:
                cluster_size = len(self._behavior_clusters.get(behavior_hash, set()))
                if cluster_size > 2:
                    risk += 0.4 * (cluster_size / 10)
            
            return min(1.0, risk)
    
    def get_alerts(self) -> List[Dict]:
        """获取警报"""
        with self._lock:
            return list(self._alerts)


class ZeroKnowledgeVerifier:
    """零知识证明验证器（简化实现）"""
    
    def __init__(self):
        self._commitments: Dict[str, Dict] = {}
        self._lock = threading.RLock()
    
    def create_commitment(self, prover_id: str, secret: str) -> Tuple[str, str]:
        """创建承诺"""
        nonce = secrets.token_hex(16)
        commitment = hashlib.sha256(f"{secret}:{nonce}".encode()).hexdigest()
        
        with self._lock:
            self._commitments[prover_id] = {
                'commitment': commitment,
                'nonce': nonce,
                'created_at': time.time()
            }
        
        return commitment, nonce
    
    def verify_knowledge(self, prover_id: str, proof: str, challenge: str) -> bool:
        """验证知识证明"""
        with self._lock:
            if prover_id not in self._commitments:
                return False
            
            stored = self._commitments[prover_id]
            expected = hashlib.sha256(f"{stored['commitment']}:{challenge}".encode()).hexdigest()
            
            return proof == expected
    
    def generate_challenge(self) -> str:
        """生成挑战"""
        return secrets.token_hex(32)


class PrivacyProtector:
    """隐私保护器"""
    
    def __init__(self):
        self._sensitive_fields = {'password', 'private_key', 'secret', 'token'}
        self._pseudonyms: Dict[str, str] = {}
        self._lock = threading.RLock()
    
    def anonymize_node(self, node_id: str) -> str:
        """匿名化节点"""
        with self._lock:
            if node_id in self._pseudonyms:
                return self._pseudonyms[node_id]
            
            pseudonym = f"anon_{hashlib.sha256(node_id.encode()).hexdigest()[:8]}"
            self._pseudonyms[node_id] = pseudonym
            return pseudonym
    
    def sanitize_data(self, data: Dict) -> Dict:
        """清理敏感数据"""
        sanitized = {}
        for key, value in data.items():
            if key.lower() in self._sensitive_fields:
                sanitized[key] = '***REDACTED***'
            elif isinstance(value, dict):
                sanitized[key] = self.sanitize_data(value)
            else:
                sanitized[key] = value
        return sanitized
    
    def create_proof_of_membership(self, node_id: str, group: Set[str]) -> str:
        """创建成员证明（简化）"""
        if node_id not in group:
            return None
        
        proof_data = f"membership:{node_id}:{len(group)}:{time.time()}"
        return hashlib.sha256(proof_data.encode()).hexdigest()[:32]


class SecurityEnhancementManager:
    """安全增强管理器"""
    
    def __init__(self):
        self.authenticator = NodeAuthenticator()
        self.anomaly_detector = VotingAnomalyDetector()
        self.sybil_detector = SybilAttackDetector()
        self.zk_verifier = ZeroKnowledgeVerifier()
        self.privacy_protector = PrivacyProtector()
    
    def get_security_status(self) -> Dict[str, Any]:
        """获取安全状态"""
        return {
            'authentication': self.authenticator.get_auth_statistics(),
            'anomaly_detection': self.anomaly_detector.get_statistics(),
            'sybil_alerts': len(self.sybil_detector.get_alerts()),
            'active_sessions': len(self.authenticator.get_active_sessions())
        }
    
    def perform_security_check(self, node_id: str) -> Dict[str, Any]:
        """执行安全检查"""
        return {
            'sybil_risk': self.sybil_detector.get_sybil_risk(node_id),
            'is_authenticated': node_id in self.authenticator.get_active_sessions(),
            'anomaly_alerts': len([a for a in self.anomaly_detector.get_alerts() 
                                  if node_id in a.node_ids])
        }


_global_security_manager = None

def get_security_manager() -> SecurityEnhancementManager:
    """获取全局安全管理器"""
    global _global_security_manager
    if _global_security_manager is None:
        _global_security_manager = SecurityEnhancementManager()
    return _global_security_manager
