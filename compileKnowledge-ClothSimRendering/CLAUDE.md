# Claude Code 规则

本项目规则以 `AGENTS.md` 为唯一权威，本页只保留摘要。

1. 开始任务前读 `docs/wiki/session-brief.md` 和 `docs/wiki/index.md`，选择 quick / standard / deep。
2. 持久结论写回 `docs/wiki/`；原始文件登记 `manifests/raw_sources.csv`。
3. 文献结论与运行记录分开，论文页不写实验结果正文。
4. 结束前运行 `python scripts/kb.py refresh` 和 `python scripts/kb.py check`。
