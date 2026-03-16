"""
JGP Protocol - Constitutional Layer
联合治理协议 - 宪法层（不可变）

定义协议的根本规则，这些规则不可改变
除非通过硬分叉（代码修改）
"""
from enum import Enum
from typing import Any, Dict, Set
from dataclasses import dataclass, field


class GovernanceTier(Enum):
    """治理层级"""
    CENTRAL = "central"
    REGIONAL = "regional"
    GRASSROOTS = "grassroots"


class EvolutionLayer(Enum):
    """演化层级"""
    CONSTITUTIONAL = "constitutional"   # 宪法层（不可变）
    REGULATORY = "regulatory"           # 规章层（慢速动态）
    OPERATIONAL = "operational"         # 操作层（快速动态）


class ConstitutionalViolation(Exception):
    """宪法违反异常"""
    pass


class Constitution:
    """
    宪法定义

    这些是不可变的根本规则，构成了治理系统的基础
    任何尝试修改这些规则的行为都会被宪法监督器拒绝
    """

    # ========== 治理架构（不可变）==========

    # 治理层级数量（固定为3层）
    MAX_TIERS: int = 3

    # 层级定义
    TIERS: tuple = (
        GovernanceTier.CENTRAL,
        GovernanceTier.REGIONAL,
        GovernanceTier.GRASSROOTS,
    )

    # 权重级差（上层必须大于下层）
    WEIGHT_DIFFERENTIAL: int = 10  # 最小级差为10倍

    # 基础权重（不可改变）
    BASE_WEIGHTS: tuple = (100, 10, 1)  # 中央:100, 区域:10, 基层:1

    # ========== 提案生命周期（不可变）==========

    # 提案阶段定义
    REQUIRED_STAGES: tuple = (
        "draft",
        "regional_review",
        "central_review",
        "terminal"  # passed/rejected/vetoed
    )

    # 阶段顺序不可改变
    STAGE_ORDER: tuple = (
        "draft",
        "regional_review",
        "central_review",
        "terminal"
    )

    # ========== 基本权利（不可变）==========

    # 基本权利集合
    FUNDAMENTAL_RIGHTS: tuple = (
        "proposal_right",     # 提案权
        "vote_right",          # 投票权
        "information_right",   # 知情权
        "scrutiny_right",     # 监督权
    )

    # ========== 变更约束（不可变）==========

    # 宪法变更需要的超级多数比例
    CONSTITUTIONAL_SUPER_MAJORITY: float = 0.75  # 75%

    # 宪法变更冷却期（天）
    CONSTITUTIONAL_COOLDOWN_DAYS: int = 365

    # 规章层变更需要的多数比例
    REGULATORY_MAJORITY: float = 0.60  # 60%

    # 规章层变更冷却期（天）
    REGULATORY_COOLDOWN_DAYS: int = 30

    # ========== 安全约束（不可变）==========

    # 最小冷却期（秒）
    MIN_COOLING_PERIOD: int = 7 * 24 * 3600  # 7天

    # 最大区域阈值
    MAX_THRESHOLD: float = 0.80  # 80%

    # 最小区域阈值
    MIN_THRESHOLD: float = 0.30  # 30%

    # ========== 不可变字段集合 ==========

    # 这些字段在任何情况下都不可改变
    # 使用类变量而非dataclass field，避免类方法访问问题
    _IMMUTABLE_FIELDS = {
        "MAX_TIERS",
        "TIERS",
        "WEIGHT_DIFFERENTIAL",
        "BASE_WEIGHTS",
        "REQUIRED_STAGES",
        "STAGE_ORDER",
        "FUNDAMENTAL_RIGHTS",
        "CONSTITUTIONAL_SUPER_MAJORITY",
        "CONSTITUTIONAL_COOLDOWN_DAYS",
        "MIN_COOLING_PERIOD",
    }

    # ========== 方法 ==========

    @classmethod
    def get_immutable_fields(cls) -> Set[str]:
        """获取所有不可变字段"""
        return cls._IMMUTABLE_FIELDS.copy()

    @classmethod
    def is_immutable(cls, field_name: str) -> bool:
        """检查字段是否不可变"""
        return field_name in cls._IMMUTABLE_FIELDS

    @classmethod
    def get_weight(cls, tier: GovernanceTier) -> int:
        """获取指定层级的权重"""
        weights = {
            GovernanceTier.CENTRAL: cls.BASE_WEIGHTS[0],
            GovernanceTier.REGIONAL: cls.BASE_WEIGHTS[1],
            GovernanceTier.GRASSROOTS: cls.BASE_WEIGHTS[2],
        }
        return weights.get(tier, 1)

    @classmethod
    def validate_weight_structure(cls, weights: Dict[str, int]) -> bool:
        """
        验证权重结构是否符合宪法要求

        Args:
            weights: 权重字典 {tier_name: weight}

        Returns:
            是否有效
        """
        # 检查层级数量
        if len(weights) != cls.MAX_TIERS:
            return False

        # 检查权重级差
        tier_weights = [
            weights.get(GovernanceTier.CENTRAL.value, 0),
            weights.get(GovernanceTier.REGIONAL.value, 0),
            weights.get(GovernanceTier.GRASSROOTS.value, 0),
        ]

        # 中央权重必须最大
        if tier_weights[0] <= tier_weights[1]:
            return False

        # 区域权重必须大于基层
        if tier_weights[1] <= tier_weights[2]:
            return False

        # 检查最小级差
        if tier_weights[0] / max(tier_weights[2], 1) < cls.WEIGHT_DIFFERENTIAL:
            return False

        return True

    @classmethod
    def get_layer_type(cls, field_name: str) -> EvolutionLayer:
        """
        获取字段所属的演化层级

        Args:
            field_name: 字段名

        Returns:
            演化层级
        """
        if cls.is_immutable(field_name):
            return EvolutionLayer.CONSTITUTIONAL
        elif field_name in cls._get_regulatory_fields():
            return EvolutionLayer.REGULATORY
        else:
            return EvolutionLayer.OPERATIONAL

    @classmethod
    def _get_regulatory_fields(cls) -> Set[str]:
        """获取规章层字段"""
        return {
            "regional_threshold",
            "central_threshold",
            "cooling_period_seconds",
            "max_regional_nodes",
            "min_regional_nodes",
            "regional_review_duration",
            "central_review_duration",
        }

    @classmethod
    def get_all_constitutional_rules(cls) -> Dict[str, Any]:
        """获取所有宪法规则"""
        return {
            "max_tiers": cls.MAX_TIERS,
            "base_weights": cls.BASE_WEIGHTS,
            "weight_differential": cls.WEIGHT_DIFFERENTIAL,
            "required_stages": cls.REQUIRED_STAGES,
            "stage_order": cls.STAGE_ORDER,
            "fundamental_rights": cls.FUNDAMENTAL_RIGHTS,
            "constitutional_super_majority": cls.CONSTITUTIONAL_SUPER_MAJORITY,
            "constitutional_cooldown_days": cls.CONSTITUTIONAL_COOLDOWN_DAYS,
            "min_cooling_period": cls.MIN_COOLING_PERIOD,
            "min_threshold": cls.MIN_THRESHOLD,
            "max_threshold": cls.MAX_THRESHOLD,
        }


class RegulatoryConfig:
    """
    规章层配置（可动态调整）

    这些参数可以通过治理提案来修改
    """

    def __init__(self):
        # 区域审议阈值（默认50%）
        self.regional_threshold: float = 0.50

        # 中央确权阈值（默认66%）
        self.central_threshold: float = 0.66

        # 冷却期（秒，默认7天）
        self.cooling_period_seconds: int = 7 * 24 * 3600

        # 最大区域节点数
        self.max_regional_nodes: int = 20

        # 最小区域节点数
        self.min_regional_nodes: int = 2

        # 区域审议期限（秒）
        self.regional_review_duration: int = 3 * 24 * 3600

        # 中央审议期限（秒）
        self.central_review_duration: int = 3 * 24 * 3600

        # 版本号
        self.version: int = 1

        # 版本历史
        self.version_history: list = []

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "regional_threshold": self.regional_threshold,
            "central_threshold": self.central_threshold,
            "cooling_period_seconds": self.cooling_period_seconds,
            "max_regional_nodes": self.max_regional_nodes,
            "min_regional_nodes": self.min_regional_nodes,
            "regional_review_duration": self.regional_review_duration,
            "central_review_duration": self.central_review_duration,
            "version": self.version,
        }

    def update(self, changes: Dict[str, Any], version: int = None):
        """
        更新配置

        Args:
            changes: 变更字典
            version: 新版本号
        """
        # 保存旧版本
        self.version_history.append({
            "version": self.version,
            "config": self.to_dict(),
        })

        # 应用变更
        for key, value in changes.items():
            if hasattr(self, key):
                setattr(self, key, value)

        # 更新版本号
        if version:
            self.version = version
        else:
            self.version += 1

    def rollback(self) -> bool:
        """
        回滚到上一个版本

        Returns:
            是否成功回滚
        """
        if not self.version_history:
            return False

        last_version = self.version_history.pop()
        old_config = last_version["config"]

        for key, value in old_config.items():
            if hasattr(self, key):
                setattr(self, key, value)

        return True


class OperationalConfig:
    """
    操作层配置（快速动态）

    这些参数可以在运行时动态调整
    """

    def __init__(self):
        # 投票偏好权重（基于历史学习）
        self.voting_preference_weights: Dict[str, float] = {}

        # 路由优化策略
        self.routing_strategy: str = "balanced"  # balanced, speed, reliability

        # 负载均衡比率
        self.load_balance_ratio: float = 0.5

        # 消息批处理大小
        self.message_batch_size: int = 10

        # 自动投票启用
        self.auto_vote_enabled: bool = True

        # 投票延迟（秒）
        self.voting_delay_seconds: float = 0.5

        # 日志级别
        self.log_level: str = "info"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "voting_preference_weights": self.voting_preference_weights,
            "routing_strategy": self.routing_strategy,
            "load_balance_ratio": self.load_balance_ratio,
            "message_batch_size": self.message_batch_size,
            "auto_vote_enabled": self.auto_vote_enabled,
            "voting_delay_seconds": self.voting_delay_seconds,
            "log_level": self.log_level,
        }

    def update(self, changes: Dict[str, Any]):
        """
        更新配置（热更新，无需重启）

        Args:
            changes: 变更字典
        """
        for key, value in changes.items():
            if hasattr(self, key):
                setattr(self, key, value)
