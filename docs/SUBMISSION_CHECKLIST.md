# 课程提交对照

| 评分项 | 材料位置 | 状态 |
|---|---|---|
| 源码 30% | app、sql、data、tests、eval、README | 已整理并复测 |
| 在线代码仓库 | submission_info.json 的 repository_url | 尚无，须创建并填入可访问地址 |
| 视频 20% | docs/DEMO_SCRIPT.md | 已准备 6:30 脚本，须实际录制并上传 5–8 分钟视频 |
| 视频可访问链接 | submission_info.json 的 video_url | 尚无，须验证分享权限后填入 |
| 报告 50% | submission/DSC5003-report.pdf、同名 Word | 报告主体完成；个人信息及外链待补 |
| 姓名/本科专业 | 报告第 1 页 | 姓名学号已依据原包填写，四位本科专业尚未提供 |
| 贡献说明 | 报告第 1 页 | 按原方案列责任分配，组员须核对实际贡献 |
| 架构及 ER 图 | 报告第 2、3 页；docs/figures | 已生成 |
| 范式、索引、查询 | 报告及 sql/queries_final.sql | 已完成 |
| 效率与评价 | eval/*.json、eval/test-results.txt | 使用本次实测值 |
| XXXX-report.pdf 命名 | 当前使用 DSC5003-report.pdf | 未获 XXXX 指定含义，确认小组编号后改名前缀 |

补全 `submission_info.json` 后，安装文档构建依赖 `pip install python-docx Pillow`，运行 `python tools/build_report.py` 更新 Word。打开 Word 另存为同名 PDF；再按文件清单更新压缩包。不要直接提交仍写有 Not provided 或缺少链接的版本。

在线仓库可以新建为私有仓库并邀请教师，或按课程要求设为可访问；不能仅提交本机文件夹路径。材料中不含已创建仓库或已上传视频的虚假地址。
