---
title: 用颜色反射估计针织物拉伸（2026）
page_type: paper
domains: [cloth-and-appearance]
aliases: [拉伸与覆盖率, color reflectance, optical strain sensing]
evidence_level: literature
sources: [src-knit-stretch-optics-2026]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# 用颜色反射估计针织物拉伸（2026）

## 这篇是什么

Woelfle、Adeleke、Holschuh，*Frontiers in Computer Science* 8:1841037，DOI `10.3389/fcomp.2026.1841037`。研究用相机测得的颜色变化估计静态拉伸。

## 机制

线圈拉伸后，纱线覆盖和整个布面的光学响应都会变化。当底板与布颜色不同，颜色变化可以作为拉伸的观察量。

## 证据

同类弹性针织物三种颜色，在三种颜色的底板前分步做单轴拉伸。相机测得的 RGB 距离和 ΔE（颜色差异指标）与拉伸相关；低对比组合的响应较弱。

## 边界

相机角度、曝光、布样和底色限制适用范围，不能把这组颜色关系直接当作丝袜的透光曲线。

## 可迁移点

可在锁定曝光与机位后分别用肤色底板及中性底板拍摄同一布样，同时记录横纵向伸长，供实时材质校准。

## 关联

[针织织物几何与弹性](knit-elasticity-2018.md)；[织物反射与透射](surface-cloth-2023.md)
