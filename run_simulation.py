#!/usr/bin/env python3
"""
JGP Protocol - 模拟运行脚本

演示完整的治理流程
"""
import sys
import time

# 添加src到路径
sys.path.insert(0, 'src')

from src.models import NodeRole, VoteDecision
from src.node import GovernanceSystem
from src.state_machine import GovernanceStateMachine


def print_header(title: str):
    """打印标题"""
    print("\n" + "="*60)
    print(f" {title}")
    print("="*60)


def print_section(title: str):
    """打印章节标题"""
    print(f"\n--- {title} ---")


def scenario_1_standard_proposal(system: GovernanceSystem):
    """
    场景1：标准提案流程（成功路径）

    基层发起 -> 区域审议通过 -> 中央批准 -> 生效
    """
    print_header("场景1：标准提案流程（成功路径）")

    # 设置区域节点高赞成率
    for regional in system.regional_nodes:
        regional.set_approval_rate(0.9)  # 90%赞成
        regional.auto_vote = True

    # 设置中央节点高批准率
    for central in system.central_nodes:
        central.auto_ratify = True
        central.can_veto = True
        central.veto_rate = 0.0  # 不否决

    # 1. 基层发起提案
    print_section("步骤1：基层发起提案")
    proposal = system.submit_proposal(
        title="关于建立跨域数据共享机制的提案",
        content="建议在各区域之间建立统一的数据共享标准，实现业务协同"
    )
    print(f"  提案ID: {proposal.id}")
    print(f"  状态: {proposal.status.value}")

    # 等待区域审议
    time.sleep(1.0)
    print_section("步骤2：区域审议")
    print(f"  当前状态: {proposal.status.value}")
    print(f"  赞成权重: {proposal.approve_weight}")
    print(f"  反对权重: {proposal.reject_weight}")

    # 检查是否进入中央审议
    if proposal.status == ProposalStatus.CENTRAL_REVIEW:
        print("  -> 区域审议通过，进入中央确权")

    # 等待中央审议
    time.sleep(1.0)
    print_section("步骤3：中央确权")
    print(f"  当前状态: {proposal.status.value}")

    # 等待最终结果
    final_status = system.wait_for_consensus(proposal.id, timeout=5.0)
    print_section("步骤4：最终结果")
    print(f"  最终状态: {final_status.value}")

    if final_status == ProposalStatus.PASSED:
        print("  -> 提案通过！治理流程完成")
    else:
        print("  -> 提案未通过")

    return proposal


def scenario_2_regional_rejection(system: GovernanceSystem):
    """
    场景2：区域审议否决

    基层发起 -> 区域审议否决 -> 提案失败
    """
    print_header("场景2：区域审议否决")

    # 清空消息
    system.bus.clear()

    # 设置区域节点低赞成率
    for regional in system.regional_nodes:
        regional.set_approval_rate(0.2)  # 20%赞成
        regional.auto_vote = True

    # 发起提案
    print_section("步骤1：发起提案")
    proposal = system.submit_proposal(
        title="关于调整区域边界的提案",
        content="建议重新划分区域管辖范围"
    )
    print(f"  提案ID: {proposal.id}")

    # 等待区域审议
    time.sleep(1.5)
    print_section("步骤2：区域审议")
    print(f"  当前状态: {proposal.status.value}")
    print(f"  赞成权重: {proposal.approve_weight}")
    print(f"  反对权重: {proposal.reject_weight}")

    # 等待最终结果
    final_status = system.wait_for_consensus(proposal.id, timeout=3.0)
    print_section("步骤3：最终结果")
    print(f"  最终状态: {final_status.value}")

    if final_status == ProposalStatus.REJECTED:
        print("  -> 提案在区域审议阶段被否决")

    return proposal


def scenario_3_central_veto(system: GovernanceSystem):
    """
    场景3：中央一票否决

    基层发起 -> 区域审议通过 -> 中央否决
    """
    print_header("场景3：中央一票否决")

    # 清空消息
    system.bus.clear()

    # 设置区域节点高赞成率
    for regional in system.regional_nodes:
        regional.set_approval_rate(1.0)  # 100%赞成

    # 设置中央节点高否决率
    for central in system.central_nodes:
        central.auto_ratify = True
        central.can_veto = True
        central.veto_rate = 1.0  # 100%否决

    # 发起提案
    print_section("步骤1：发起提案")
    proposal = system.submit_proposal(
        title="关于紧急条例的提案",
        content="建议实施临时管制措施"
    )
    print(f"  提案ID: {proposal.id}")

    # 等待区域审议
    time.sleep(1.0)
    print_section("步骤2：区域审议通过")
    print(f"  当前状态: {proposal.status.value}")
    print(f"  赞成权重: {proposal.approve_weight}")

    # 等待中央审议
    time.sleep(1.0)
    print_section("步骤3：中央审议")
    print(f"  当前状态: {proposal.status.value}")

    # 等待最终结果
    final_status = system.wait_for_consensus(proposal.id, timeout=3.0)
    print_section("步骤4：最终结果")
    print(f"  最终状态: {final_status.value}")

    if final_status == ProposalStatus.VETOED:
        print("  -> 提案被中央一票否决")

    return proposal


def scenario_4_state_machine_direct():
    """
    场景4：状态机直接测试

    不通过消息总线，直接测试状态转换
    """
    print_header("场景4：状态机直接测试")

    sm = GovernanceStateMachine()

    # 创建测试提案
    from src.models import Proposal
    proposal = Proposal(title="Test", content="Test content")

    # 初始化
    sm.initialize(proposal)
    print(f"  初始状态: {sm.get_status().value}")

    # 提交 -> 区域审议
    sm.submit()
    print(f"  提交后: {sm.get_status().value}")

    # 区域通过 -> 中央审议
    sm.pass_regional()
    print(f"  区域通过: {sm.get_status().value}")

    # 中央批准 -> 生效
    sm.ratify()
    print(f"  中央批准: {sm.get_status().value}")

    # 验证终态
    if sm.is_terminal():
        print("  -> 状态机到达终态，流程完成")

    print(f"  状态转换历史: {len(sm.get_history())} 步")

    return sm


def main():
    """主函数"""
    print("\n" + "="*60)
    print(" JGP 联合治理协议 - 模拟演示")
    print("="*60)

    # 导入枚举以避免引用问题
    global ProposalStatus
    from src.models import ProposalStatus

    # 创建治理系统
    print("\n初始化治理系统...")
    system = GovernanceSystem()

    # 设置拓扑
    print("创建治理节点...")
    system.create_node("中央委员会", NodeRole.CENTRAL, "北京")
    system.create_node("华东区域", NodeRole.REGIONAL, "上海")
    system.create_node("华南区域", NodeRole.REGIONAL, "广州")
    system.create_node("华北区域", NodeRole.REGIONAL, "北京")
    system.create_node("华西区域", NodeRole.REGIONAL, "成都")

    # 创建基层节点
    for i in range(5):
        system.create_node(f"基层单位{i+1}", NodeRole.GRASSROOTS, f"区{i+1}")

    # 启动所有节点
    system.start_all()

    # 等待节点完全启动
    time.sleep(0.5)

    # 运行场景
    try:
        # 场景1：成功路径
        scenario_1_standard_proposal(system)

        # 场景2：区域否决
        scenario_2_regional_rejection(system)

        # 场景3：中央否决
        scenario_3_central_veto(system)

        # 场景4：状态机测试
        scenario_4_state_machine_direct()

    except KeyboardInterrupt:
        print("\n\n演示被中断")

    # 打印最终统计
    print_header("系统统计")
    system.print_status()

    # 停止所有节点
    print("停止所有节点...")
    system.stop_all()

    print("\n演示完成！\n")


if __name__ == "__main__":
    main()
