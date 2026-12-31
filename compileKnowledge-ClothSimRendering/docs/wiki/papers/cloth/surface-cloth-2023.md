---
title: 表面织物渲染：反射与透射
page_type: paper
domains: [cloth-and-appearance]
aliases: []
evidence_level: literature
sources: [src-surface-cloth]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# 表面织物渲染：反射与透射

## 这篇是什么
Zhu、Jarabo、Aliaga、Yan、Chiang，SIGGRAPH 2023：以表面模型表示针织与薄机织材料的纱线尺度外观。

## 机制与证据
模型考虑方向相关反射、透射、直通透射及遮蔽；论文展示与实物布样反射和透射的对照。

## 边界与迁移
论文场景使用 CPU 路径追踪，不能视为现成实时 UE 材质；作者指出手工输入参数可能不符合物理。丝袜透肤需区分纱线遮挡、透射与皮肤反射。

## 关联
[综合路线](../../syntheses/real-time-character-clothing.md)
