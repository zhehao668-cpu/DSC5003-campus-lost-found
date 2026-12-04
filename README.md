# 归物 Campus Lost and Found

> GitHub 仓库：<https://github.com/zhehao668-cpu/DSC5003-campus-lost-found>
> 视频链接： <https://1drv.ms/v/c/94da3544d4478659/IQBqhlTcbhDnQpUe_ocmKd2eAad4sfubz7tXdRg4p8o8NIU?e=HsAakK>
> 
DSC5003 Track 1 可运行交付版本。Python 标准库后端、SQLite 数据库、响应式 HTML 页面；运行应用不需要 pip 安装包。所有演示数据是脚本合成，不含真实校园个人信息。

## 快速运行

需要 Python 3.10+，SQLite 3.38+。Windows 双击 `start.bat`，或在本目录运行：
```bash
python start.py
```
首次启动自动建库；以后启动保留登记和审核记录。浏览器地址为 http://127.0.0.1:8000 。端口冲突时使用 `python -m app.web --port 8053`，浏览器打开 http://127.0.0.1:8053 。服务仅绑定本机。

| 账号 | 演示密码 | 权限 |
|---|---|---|
| student | Student@5003 | 登记、检索、为本人失物申请认领、撤销本人登记 |
| staff | Staff@5003 | 现场核验、确认或排除匹配、审核申请、关闭登记 |
| admin | Admin@5003 | 工作人员全部权限、调参重算、CSV 导出 |

这些是公开的本机演示账号。真实部署前须替换演示账号、接入 HTTPS/正式 Web 服务并设计注册和密码管理；当前不提供互联网生产部署。

## 复现实验和测试

```bash
python run_all.py                                  # 重置数据库，会清空演示操作
python eval/compare.py                            # A/B/C 配置对比，恢复为默认配置
python eval/evaluate.py                           # 当前候选评估
python eval/benchmark.py                          # 独立临时库，12,000 条检索实验
python -m unittest discover -s tests -p test_final.py -v
```
不要在服务有人操作时重置数据库。`eval/compare.py` 在实验库副本上执行更适合复核，避免影响已经录制的业务状态。默认演示库可以完整重建，交付中的 SQLite 文件便于直接查看。

## 目录

- `app/`：数据库连接、确定性数据生成、匹配评分、查询、登录会话、认领审核、Web 服务与 CSS。
- `sql/schema.sql`：10 张表、主外键、约束、索引；`queries_final.sql`：24 条可执行查询与 EXPLAIN。
- `data/lostfound.db`：120 条合成物品；`truth_pairs.json`：20 对受控真值。
- `eval/`：可重复的评估、消融对比、查询性能实验及本轮真实输出。
- `tests/test_final.py`：数据库与本机 HTTP 回归测试；无需手动开服务。
- `docs/FINAL_DESIGN.md`：现行架构、状态流转、权限与偏离说明；`data_dictionary.md`：完整字段清单。
- `docs/DEMO_SCRIPT.md`：6 分 30 秒录屏脚本；`docs/screenshots/`：实际浏览器核对截图。
- `submission_info.json`：待补真实成员专业、小组编号、仓库地址和视频链接。

## 实测结果口径

当前 120 条合成物品产生 50 条候选，命中 20 对真值；候选 precision 为 0.400，recall 与 Top-3 recall 为 1.000。22 条高置信中有 2 条误报，高置信 precision 为 0.909。`false_alarm_in_high=0.091` 的分母是高置信条数，是错误发现占比（1−precision），**不是**以全部负例为分母的传统 false-positive rate。

所有非真值组合按负例评估，是受控合成数据假设；没有独立真实测试集或线上准确率结论。覆盖层在本样本上与无覆盖层结果相同，不宣称额外收益。

## 教师验收入口

先看材料包 `02-Submission/DSC5003-report.pdf`，然后进入 `01-Source` 运行上述命令。源码已包含初始化、种子生成、测试和实验；`docs/SUBMISSION_CHECKLIST.md` 对照 30% 源码、20% 视频、50% 报告列出证据和仍待补齐的真实信息。
