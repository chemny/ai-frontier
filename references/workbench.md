# 旧 Canvas 工作台：历史兼容

新项目默认使用 [HyperFrames原生流程](hyperframes-workbench.md)。本页命令仅适用于旧格式 project.json 工程；不要用其创建命令生成新项目。

# HTML 工作台：契约与复用

工作台将视频、单一讲解旁白、字幕、图卡文字和来源/演绎标注分层。支持定位、逐帧、独看/静音、镜头顺序/入点/时长、字幕拆分合并、图卡文字样式、撤销、保存重开和预览导出。保存使用版本检查和历史快照；预览与导出使用同一浏览器画布。旧工程保留，新项目使用新目录。

当前模板适用于独立旁白配画，视频素材原声关闭。若用户要求原声同步引用，需要显式选择混音/多音轨方案；计划中出现audio_mode=original或usage=synchronous_quote时会拒绝静默静音，不能把无声配画标成原声引语。

## 准备与命令

已有 Python、Node、FFmpeg/FFprobe，以及可用浏览器和已有 Playwright。先发现当前环境的工具；缺依赖时报出缺口，不安装。`runtime.json` 存项目级 `playwrightModule`（已有包路径或可解析包名）和可选 `browserExecutable`，也可用 AI_FRONTIER_PLAYWRIGHT_MODULE / AI_FRONTIER_BROWSER 环境变量。

```bash
python scripts/workbench.py create --engine legacy --plan /project/edit-plan.json --out /project/workbench --runtime /project/browser-runtime.json
python scripts/workbench.py check /project/workbench --strict
python scripts/workbench.py serve /project/workbench --port 8766
python scripts/workbench.py render /project/workbench --url http://127.0.0.1:8766
python scripts/workbench.py captions /project/workbench > /project/captions.srt
```

create 复制所需媒体与模板，探测真实时长，记录哈希；拒绝覆盖已有目标目录。render 只向与当前目录工程一致的本机工作台提交任务，保存导出时快照；超时不重复提交或取消其他任务。

## 编辑计划 schemaVersion=2

内容证据工程仍使用 schema_version=1（validate_project.py）。视频编辑计划是独立数据契约；不要把这两个结构混用。内容工程保留纯口播和证据，workbench/project.json 是当前编辑事实来源。

- title、brand、width、height、fps：逐项目配置；不能沿用前一期时长、稿件、来源或素材ID。尺寸为正偶数。数字人原生尺寸须与交付目标一致；不以拉伸或放大冒充原生生成。
- assets：以素材ID索引，path 指已有本地视频；create 后改为工程内路径，frames 按工程fps换算可用时长，audio=muted。外部路径只在导入计划/私有任务配置中使用。
- clips：id、name、kind（avatar/source/graphic）、asset（图卡为null）、inFrame、duration。时间整数单位是工程fps下的帧；按列表连续编排。inFrame 表示源媒体时间，不假设原片与工程帧率相同。fit=cover 等比例裁边，fit=contain 等比例完整显示。
- narration：path、volume（0—1）、voice（用于识别已确认音色）、duration。导出只使用此旁白，所有视频素材原声静音。提升音量须先处理音频和验证峰值，不能在浏览器和导出各用不同增益。
- captions：id、text、start、end（左闭右开），顺序且不重叠。实际音频未锁定时不要创建号称已对齐的编辑计划。
- graphics：id、clip、text、x、y、size、color、at、until（null持续至该镜头结束）、role（text/card）；卡片另含w/h。布局坐标以1344×768逻辑画布为单位，随目标画布缩放；纵屏需重新布局，不能声称横屏排版已验证纵屏。
- captionStyle：size、y、color、graphicColor、maxWidth、shadow。浅色图卡和真人视频分别设置字幕颜色，避免把黑色底渐变固定用于所有画面。
- labelStyle：source、avatar、x、y、size。来源按项目填写，不从前一期复制公司/节目名。
- layers：video/audio/captions/graphics/labels 五个开关；review 保存当前技术自测、感知审片和用户接受范围。

## 工作台验收

用实际替换后的项目验证：完整播放及跨镜头同步；各层开关；字幕和图卡改字后列表立即更新；保存、刷新和重开；保存后撤销；过期窗口保存冲突；素材入出点越界；独看状态导出提示；字幕SRT下载；导出快照不受后续编辑影响。测试改字结束必须恢复，成片不得残留测试文案。

导出后完整解码，核对帧数/尺寸/fps、旁白时长与内容、音轨来源；对比切点前后与最长字幕状态的预览/导出画面。像素相似度验证渲染一致性，不等于美感或口型合格。重听全片，并请用户验收主观音色/节奏；不能把无错误日志写成全片已听审。

## 局部修复与可回退交付

以用户当前编辑工程为输入，保存修复前快照和素材清单。记录修改的段落、声音/画面版本、字幕范围及实际时长差；保留旧版，不从过期计划覆盖用户已经保存的编辑。

替换前核对声音已被接受及对应画面是否需要重生成；替换后按实际时间重对齐字幕，并区分镜头内相对时间与全局时间，后续偏移只应用一次。核对无关音频区间未变、所选素材不含弃用候选、字幕全文仍匹配口播。声音版本锁定与验证方法见 [音频规范](audio-quality.md)。

实际导出使用工程快照，完成后对比该快照的预览，不能拿后续编辑状态当导出依据。交付时给出当前工作台、成片、修改时间区间及自测报告，让用户能快速定位验收。用户接受之后记录版本基线，不擅自发布、继续全篇制作或启动已延期的精修。


## 排版与版本检查（1.3）

- 图卡短行按实际字形上下界居中。适配按钮根据实际字体测量文字，收紧卡片宽高并保留中心；用户触发才应用，可撤销。禁止打开工程即自动批量重排。字体缺失或换机必须重新预览。
- “检查图卡排版”覆盖画布越界、卡片文字溢出、同时间对象重叠、字幕安全区和明显留白。卡片内的说明文字允许包含关系；留白是提示，不是强制修复。自动检查不能代替审美验收，也不自动改文案。复杂多行和纵屏排版需单独审查。
- “版本与修改检查”按最近成功导出的快照比较当前编辑内容，列受影响的图卡/字幕/镜头。口播、旁白变化分别提示配音、人物口型、字幕和后续时间轴；没有局部替换映射时按全片待核对，不推测哪些已通过。它是依赖提示，不是自动重生成器。
- 仅修字幕、图卡或标注通常只需重新导出，不重新配音或生成人物。改变镜头时长/顺序后检查所有后续时序；图卡相对时间与字幕绝对时间不能混用。
- 保存版本不等于导出版本。比较渲染相关内容而非 revision 数字；保存而无内容变化不算新成片。导出报告记录工程哈希和渲染文件哈希，旧报告没有渲染哈希时标记待核对。失败/缺少文件/快照哈希不符的导出不作为基线。
- renderMode 不展示检查面板内容到画布。导出工作流仍由用户授权单独触发；检查、自动适配和环境测试不能顺带启动导出。
- 模板更新先比较项目定制与通用修复，备份两端后同步；不复制项目姓名、节目来源、镜头尺寸参数或工程数据到通用默认值。当前工程的 project.json 和已有媒体不因模板升级被重建。

专项测试：`node tests/workbench_audit.cjs`；`python3 -m unittest discover -s tests -p test_export_baseline.py`。覆盖布局边界、同时间碰撞、修改范围、导出基线和渲染版本变更，不生成视频。浏览器验收另检查实际字体、卡片适配/撤销及页面错误；保存与导出需用隔离测试工程验证，不能污染生产数据。

## 固定成片入口

成功导出后，`delivery.py` 核对导出哈希和媒体可读性，将视频放入工程根目录的 `成片/`，生成具名最新视频及带日期、导出编号的历史版本，并记录导出索引。优先硬链接，避免重复占用；文件系统不支持时复制。`workbench/delivery-config.json` 可配置 name。失败或未完成的导出不更新最新成片。迁移前等待所有导出完成，保留快照不重写历史哈希；工作台的媒体相对路径须完整迁移，外部依赖单独检查。迁移后核对文件哈希、媒体访问、保存与导出入口。

## 导出恢复与检查（1.3.1）

导出任务状态保存在 exports/<id>/job.json，单独工作进程更新真实帧进度。页面刷新或服务重启后读取原任务，不自动重新生成。进程停止时标记中断，保留已有文件；检查原因后由用户决定重新导出，不声称从中间帧继续渲染。已有活动任务时拒绝重复导出。

新导出先核对帧数并完整解码，保存与视频哈希绑定的 technical-check.json，再更新固定成片入口。技术通过和主观观感验收分别显示；失败不覆盖原最新成片。历史文件没有新检查记录时显示“检查记录待核对”，不推定它不合格。

使用 `workbench.py inspect /project/workbench` 检查当前媒体依赖，历史报告旧路径不属于运行依赖。素材重新关联用 `workbench.py relink /project/workbench --asset ID --file /new/file.mp4`：先停止该工程服务并关闭其他编辑窗口；保留原时序，拒绝不足长度的素材，使用已有 revisions 保存恢复记录，替换后重新审查。旁白必须通过工作台替换并重新检查时序。

新工程创建会检查 storage.json 的项目根目录。磁盘不可用时报错；用户明确指定其他位置时可加 --allow-location，不自动回退 Downloads。

本轮纯软件回归使用 `test_storage_jobs.py`、`test_export_baseline.py`、工作台浏览器隔离测试。不为了测试而启动人物生成或整片导出。旧 test_production.py 会生成临时测试图样视频，只在明确允许合成测试媒体的检查任务中运行。

Windows 导出进程状态使用只读 SYNCHRONIZE 句柄和零超时等待查询，不用 `os.kill(pid, 0)`。无权限、无PID或查询失败时保持原任务状态并标为待核对，不能误判已停止后允许重复导出；只有确认进程退出才标 interrupted。查询不会取消任务。

## 命令行观察与退出码（1.4.2）

render命令仅提交一次，并持续等待rendering、checking、delivering，只有complete才进入已有结果核验；failed/interrupted是失败，未知状态或错任务ID不能算通过。超时/连接异常保留原任务，不取消或自动重发。恢复观察使用：

python scripts/workbench.py watch --url http://127.0.0.1:端口 --job 任务ID --timeout 1800

watch只GET已有任务，不启动导出、不解码或改写视频。0=完成，2=失败/中断/无效状态，3=观察超时或连接待核对。检查类命令的完整约定见episode-management.md。导出开始和结束会比较同一清单的渲染文件哈希；导出途中代码变动不会被登记为成功结果。历史报告缺少新清单版本时只标版本待核对，不覆盖旧成片。

新制作的字体、颜色及切镜头默认值见 [字体与镜头切换规范](visual-style.md)。不要自动迁移已有工程。
