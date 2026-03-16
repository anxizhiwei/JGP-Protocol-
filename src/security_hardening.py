"""
JGP Protocol - Security Hardening Module
安全强化模块：审计日志、速率限制、输入验证、安全监控
"""
import time
import threading
import hashlib
import json
import re
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict, deque
from functools import wraps


class AuditEventType(Enum):
    """审计事件类型"""
    PROPOSAL_CREATE = "proposal_create"
    PROPOSAL_SIGN = "proposal_sign"
    PROPOSAL_SUBMIT = "proposal_submit"
    PROPOSAL_APPROVE = "proposal_approve"
    PROPOSAL_REJECT = "proposal_reject"
    VOTE_CAST = "vote_cast"
    NODE_REGISTER = "node_register"
    NODE_UNREGISTER = "node_unregister"
    MESSAGE_PUBLISH = "message_publish"
    EVOLUTION_PROPOSE = "evolution_propose"
    EVOLUTION_VOTE = "evolution_vote"
    SECURITY_VIOLATION = "security_violation"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    PERMISSION_DENIED = "permission_denied"
    TAMPERING_DETECTED = "tampering_detected"


class AuditSeverity(Enum):
    """审计严重级别"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """审计事件"""
    event_type: AuditEventType
    severity: AuditSeverity
    timestamp: float
    source: str
    description: str
    details: Dict[str, Any] = field(default_factory=dict)
    event_id: str = ""
    
    def __post_init__(self):
        if not self.event_id:
            data = f"{self.event_type.value}:{self.timestamp}:{self.source}"
            self.event_id = hashlib.sha256(data.encode()).hexdigest()[:16]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'event_id': self.event_id,
            'event_type': self.event_type.value,
            'severity': self.severity.value,
            'timestamp': self.timestamp,
            'datetime': datetime.fromtimestamp(self.timestamp).isoformat(),
            'source': self.source,
            'description': self.description,
            'details': self.details
        }


class SecurityAuditLogger:
    """安全审计日志器"""
    
    def __init__(self, max_events: int = 10000):
        self.events: deque = deque(maxlen=max_events)
        self.lock = threading.RLock()
        self._subscribers: List[Callable] = []
        self._counters: Dict[str, int] = defaultdict(int)
    
    def log(self, event_type: AuditEventType, severity: AuditSeverity,
            source: str, description: str, details: Dict[str, Any] = None):
        """记录审计事件"""
        event = AuditEvent(
            event_type=event_type,
            severity=severity,
            timestamp=time.time(),
            source=source,
            description=description,
            details=details or {}
        )
        
        with self.lock:
            self.events.append(event)
            self._counters[event_type.value] += 1
        
        for subscriber in self._subscribers:
            try:
                subscriber(event)
            except Exception:
                pass
        
        if severity in [AuditSeverity.ERROR, AuditSeverity.CRITICAL]:
            print(f"  [Audit] {severity.value.upper()}: {description}")
    
    def subscribe(self, callback: Callable):
        """订阅审计事件"""
        self._subscribers.append(callback)
    
    def get_events(self, event_type: AuditEventType = None,
                   severity: AuditSeverity = None,
                   source: str = None,
                   limit: int = 100) -> List[AuditEvent]:
        """获取审计事件"""
        with self.lock:
            events = list(self.events)
        
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if severity:
            events = [e for e in events if e.severity == severity]
        if source:
            events = [e for e in events if e.source == source]
        
        return events[-limit:]
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取审计统计"""
        with self.lock:
            return {
                'total_events': len(self.events),
                'counters': dict(self._counters),
                'event_types': list(set(e.event_type.value for e in self.events))
            }
    
    def export_logs(self, filepath: str):
        """导出日志"""
        with self.lock:
            events = [e.to_dict() for e in self.events]
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(events, f, indent=2, ensure_ascii=False)


class RateLimitRule:
    """速率限制规则"""
    
    def __init__(self, max_requests: int, window_seconds: float):
        self.max_requests = max_requests
        self.window_seconds = window_seconds


class RateLimiter:
    """速率限制器"""
    
    DEFAULT_RULES = {
        'proposal_create': RateLimitRule(100, 60.0),
        'vote_cast': RateLimitRule(1000, 60.0),
        'message_publish': RateLimitRule(5000, 60.0),
        'node_register': RateLimitRule(10, 60.0),
        'evolution_propose': RateLimitRule(10, 3600.0),
    }
    
    def __init__(self, rules: Dict[str, RateLimitRule] = None):
        self.rules = rules or self.DEFAULT_RULES
        self._requests: Dict[str, Dict[str, deque]] = defaultdict(lambda: defaultdict(deque))
        self.lock = threading.RLock()
        self._violations: Dict[str, int] = defaultdict(int)
    
    def check_rate(self, operation: str, source: str) -> bool:
        """检查速率限制"""
        if operation not in self.rules:
            return True
        
        rule = self.rules[operation]
        now = time.time()
        cutoff = now - rule.window_seconds
        
        with self.lock:
            requests = self._requests[operation][source]
            
            while requests and requests[0] < cutoff:
                requests.popleft()
            
            if len(requests) >= rule.max_requests:
                self._violations[f"{operation}:{source}"] += 1
                return False
            
            requests.append(now)
            return True
    
    def get_remaining(self, operation: str, source: str) -> int:
        """获取剩余配额"""
        if operation not in self.rules:
            return -1
        
        rule = self.rules[operation]
        now = time.time()
        cutoff = now - rule.window_seconds
        
        with self.lock:
            requests = self._requests[operation][source]
            while requests and requests[0] < cutoff:
                requests.popleft()
            return max(0, rule.max_requests - len(requests))
    
    def get_violations(self) -> Dict[str, int]:
        """获取违规统计"""
        with self.lock:
            return dict(self._violations)
    
    def reset(self, operation: str = None, source: str = None):
        """重置限制"""
        with self.lock:
            if operation and source:
                if operation in self._requests and source in self._requests[operation]:
                    self._requests[operation][source].clear()
            elif operation:
                self._requests[operation].clear()
            else:
                self._requests.clear()


class InputValidator:
    """输入验证器"""
    
    DANGEROUS_PATTERNS = [
        r'<script[^>]*>.*?</script>',
        r'javascript:',
        r'on\w+\s*=',
        r'\.\./',
        r'UNION\s+SELECT',
        r'DROP\s+TABLE',
        r'INSERT\s+INTO',
        r'DELETE\s+FROM',
        r'--\s*$',
        r'/\*.*\*/',
    ]
    
    MAX_TITLE_LENGTH = 1000
    MAX_CONTENT_LENGTH = 100000
    MAX_ID_LENGTH = 256
    
    @classmethod
    def validate_proposal_title(cls, title: str) -> tuple:
        """验证提案标题"""
        if not title:
            return False, "Title cannot be empty"
        
        if len(title) > cls.MAX_TITLE_LENGTH:
            return False, f"Title exceeds maximum length ({cls.MAX_TITLE_LENGTH})"
        
        for pattern in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, title, re.IGNORECASE):
                return False, f"Title contains forbidden pattern"
        
        return True, "Valid"
    
    @classmethod
    def validate_proposal_content(cls, content: str) -> tuple:
        """验证提案内容"""
        if content is None:
            return False, "Content cannot be None"
        
        if len(content) > cls.MAX_CONTENT_LENGTH:
            return False, f"Content exceeds maximum length ({cls.MAX_CONTENT_LENGTH})"
        
        return True, "Valid"
    
    @classmethod
    def validate_node_id(cls, node_id: str) -> tuple:
        """验证节点ID"""
        if not node_id:
            return False, "Node ID cannot be empty"
        
        if len(node_id) > cls.MAX_ID_LENGTH:
            return False, f"Node ID exceeds maximum length ({cls.MAX_ID_LENGTH})"
        
        if not re.match(r'^[\w\-\.]+$', node_id):
            return False, "Node ID contains invalid characters"
        
        return True, "Valid"
    
    @classmethod
    def sanitize_input(cls, text: str) -> str:
        """清理输入"""
        if not text:
            return text
        
        sanitized = text
        sanitized = re.sub(r'<[^>]+>', '', sanitized)
        sanitized = sanitized.replace('\x00', '')
        
        return sanitized.strip()


class SecurityMonitor:
    """安全监控器"""
    
    def __init__(self, audit_logger: SecurityAuditLogger = None,
                 rate_limiter: RateLimiter = None):
        self.audit_logger = audit_logger or SecurityAuditLogger()
        self.rate_limiter = rate_limiter or RateLimiter()
        self._alerts: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
        
        self.audit_logger.subscribe(self._handle_audit_event)
    
    def _handle_audit_event(self, event: AuditEvent):
        """处理审计事件"""
        if event.severity == AuditSeverity.CRITICAL:
            self._add_alert(event)
    
    def _add_alert(self, event: AuditEvent):
        """添加安全警报"""
        alert = {
            'timestamp': time.time(),
            'event_id': event.event_id,
            'severity': event.severity.value,
            'description': event.description,
            'source': event.source
        }
        with self._lock:
            self._alerts.append(alert)
    
    def check_operation(self, operation: str, source: str,
                        validate_func: Callable = None, **kwargs) -> Dict[str, Any]:
        """检查操作安全性"""
        result = {
            'allowed': True,
            'rate_limited': False,
            'validation_failed': False,
            'errors': []
        }
        
        if not self.rate_limiter.check_rate(operation, source):
            result['allowed'] = False
            result['rate_limited'] = True
            result['errors'].append('Rate limit exceeded')
            
            self.audit_logger.log(
                AuditEventType.RATE_LIMIT_EXCEEDED,
                AuditSeverity.WARNING,
                source,
                f"Rate limit exceeded for operation: {operation}",
                {'operation': operation}
            )
        
        if validate_func and result['allowed']:
            valid, message = validate_func(**kwargs)
            if not valid:
                result['allowed'] = False
                result['validation_failed'] = True
                result['errors'].append(message)
        
        return result
    
    def get_alerts(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取安全警报"""
        with self._lock:
            return self._alerts[-limit:]
    
    def get_security_status(self) -> Dict[str, Any]:
        """获取安全状态"""
        return {
            'audit_statistics': self.audit_logger.get_statistics(),
            'rate_violations': self.rate_limiter.get_violations(),
            'alert_count': len(self._alerts)
        }


def audit_decorator(event_type: AuditEventType, severity: AuditSeverity = AuditSeverity.INFO):
    """审计装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            source = kwargs.get('source', 'unknown')
            description = f"Function {func.__name__} called"
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                raise
        return wrapper
    return decorator


_global_audit_logger = None
_global_rate_limiter = None
_global_security_monitor = None


def get_audit_logger() -> SecurityAuditLogger:
    """获取全局审计日志器"""
    global _global_audit_logger
    if _global_audit_logger is None:
        _global_audit_logger = SecurityAuditLogger()
    return _global_audit_logger


def get_rate_limiter() -> RateLimiter:
    """获取全局速率限制器"""
    global _global_rate_limiter
    if _global_rate_limiter is None:
        _global_rate_limiter = RateLimiter()
    return _global_rate_limiter


def get_security_monitor() -> SecurityMonitor:
    """获取全局安全监控器"""
    global _global_security_monitor
    if _global_security_monitor is None:
        _global_security_monitor = SecurityMonitor(
            get_audit_logger(),
            get_rate_limiter()
        )
    return _global_security_monitor
