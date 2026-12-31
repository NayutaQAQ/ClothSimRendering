---
title: HOOD：层次图预测服装动态
page_type: paper
domains: [cloth-and-appearance]
aliases: []
evidence_level: literature
sources: [src-hood]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# HOOD：层次图预测服装动态

## 这篇是什么
Grigorev、Black、Hilliges，CVPR 2023：用图神经网络预测不同服装、体型、动作和部分材料变化下的衣物动态。

## 机制与证据
无监督物理损失训练，层次消息传递加速长距离的拉伸信息传播；论文报告基线定量比较和用户视觉评价，并展示衣物拓扑及参数变化。

## 边界与迁移
实时是论文特定实验条件下的结果，不代表直接可嵌入 UE 或目标硬件。训练模型、人体模型及数据另有依赖和许可，复杂接触与训练分布外动作需单独验证；[代码入口](https://github.com/dolorousrtur/hood)。

## 关联
[领域地图](../../domains/cloth-and-appearance.md)
