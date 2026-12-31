---
title: 多尺度织物外观与细节过滤
page_type: paper
domains: [cloth-and-appearance]
aliases: []
evidence_level: literature
sources: [src-multiscale-cloth]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# 多尺度织物外观与细节过滤

## 这篇是什么
Zhu 等，SIGGRAPH 2024：针对织物不同观看距离下的外观，增加视差与多尺度积分。

## 机制与证据
方法模拟掠射角下的视差、遮蔽及纤维绒光，借助预计算与积分加速；论文称相对所比较方案加速约 30 倍，并展示 RTX 4090 上约 120 帧每秒的简化演示。

## 边界与迁移
演示未包含完整的残差项及其时空降噪；织物图案或粗糙度变化需要数分钟预计算。演示数字不是完整 UE 场景帧率；丝袜细密纹理仍需研究远近尺度抗闪烁。

## 关联
[2023 表面模型](surface-cloth-2023.md)
