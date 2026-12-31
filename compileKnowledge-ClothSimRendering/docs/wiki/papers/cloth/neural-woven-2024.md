---
title: 神经网络实时机织物渲染
page_type: paper
domains: [cloth-and-appearance]
aliases: []
evidence_level: literature
sources: [src-neural-woven]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# 神经网络实时机织物渲染

## 这篇是什么
Real-time Neural Woven Fabric Rendering，2024：用轻量网络表示不同织纹及视距下的机织物外观。

## 机制与证据
编码织纹与材料参数，并根据像素覆盖范围查询多尺度外观；论文报告在 RTX 3090 上接近每秒 60 帧的渲染编辑演示。

## 边界与迁移
针对机织而非专门针对丝袜针织；论文独立演示不等于包含人物、灯光、模拟的 UE 游戏帧率。可借鉴根据像素覆盖范围处理织纹闪烁的思路。

## 关联
[多尺度织物](multiscale-cloth-2024.md)
