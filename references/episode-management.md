# 引擎适用范围

新项目默认HyperFrames，使用 [原生流程](hyperframes-workbench.md)。import_episode.py 已按实际HTML识别原生依赖；下文 project.json、renderer-files.json 和旧服务任务恢复描述仅适用Canvas兼容工程。通用任务签名和回执规则仍适用两者。

# 整期任务、配音完整性与分阶段验收

本入口管理制作依赖和检查证据，不自动下载、生成、重试或导出。实际配音、H3 单镜头与工作台导出继续调用已有适配器；模型与采样设置由项目锁定，本次能力升级不更换它们。

## 1. 项目任务清单

```sh
python scripts/import_episode.py /项目/workbench --project-id 本期唯一编号 --out /项目/production/tasks.json
python scripts/pipeline_state.py plan /项目/production/tasks.json --out /项目/production/plan.json
```

导入器读取当前工作台的稿件、旁白、素材、字幕、图卡、时间轴及最新成片索引，只新建小型清单，不复制媒体，不继承旧检查或接受状态。已有整段混音旁白按一个版本管理；不假装已知道每段音频的生成依赖。导入一次后人工补充来源、分段、工作流与真实检查，不重复导入覆盖已登记状态。

新项目应在生成前按语义段、人物镜头、素材建立任务（参见 assets/episode-tasks.example.json）：

- `project_id` 在一期内稳定，跨期不同；每个任务有唯一 `id`、`kind`、`depends_on`。
- `inputs` / `outputs` / `checks` 是逻辑名称到路径的映射；路径默认相对清单所在目录，可传 `--root`。迁移时显式更新路径，不能按同名文件猜测。
- JSON 输入可写成 `{"path":"../workbench/project.json","select":["graphics"]}`，按选中内容计算版本，因此只改图卡不会失效声音。
- `settings` 放影响结果的模型、LoRA、采样、种子、时长等；参考图、声音引导、graph、提示词文件均作为输入。参数/输入/上游输出任一变化即失效。
- `requires_approval: true` 是项目约定的审稿/试听门。`approval` 包含 `status: approved`、当前计划的 `signature` 及真实用户反馈 `record`。工具不自动替用户批准；已有批准可登记一次，内容变化不得沿用。
- `job_dir` 指向既有 Comfy 单镜头目录，`job_signature` 记录提交时任务签名。已有 prompt_id 只返回 `inspect_existing_job`；签名不符先核对，不能当作本次输出。仅有提交意图时返回阻塞，不重发。

计划动作：`reuse`（哈希及检查一致）、`needs_work`、`inspect_existing_job`、`blocked`。缺依赖、审批、检查或产物不显示已完成。只读计划没有生成副作用；执行者按拓扑顺序、默认串行逐项调用已有适配器，不无限重试或取消其他任务。

检查通过后，用实际检查结果创建 JSON 回执，包含 `status: pass`、`task_signature`、`outputs`（与计划中一致的哈希）及检查范围/证据。登记：

```sh
python scripts/pipeline_state.py checkpoint /项目/production/tasks.json --task avatar-P001
```

登记完成采用原子写入；下一次计划重验输入、输出、检查文件。文件存在不等于通过，回执也不能代替真实检查。一次只允许一个执行者更新同一清单；中断后先读取清单与已有远端任务，不按“未完成”直接再提交。

### 改动影响

- 图卡/来源标注 → 布局、工作台、导出。
- 字幕 → 字幕覆盖、布局、工作台、导出。
- 某段台词 → 该段配音、对齐、人物及后续时间轴；保持其他段独立输入，避免所有段依赖整份稿件文件。
- 同词新音频 → 音频检查、字幕对齐、人物、时间轴。
- 镜头顺序/时长 → 时间轴、字幕与图卡时段、导出。
- 仅迁移目录 → 路径/哈希复核，不自动重新生成。

工具只沿声明依赖传播。若遗漏输入或依赖，就无法判断其变化；导入旧工程的整条旁白采用保守失效范围，新工程须按段细化。

## 2. 配音完整性

`check_narration.py` 对比批准稿和真实音频的时间戳 ASR，不修改音频。优先复用已有同源 ASR；缺失时显式使用已有 whisper-cli 与本地模型，不下载、不安装：

```sh
python scripts/check_narration.py transcribe --audio /项目/audio/P001.wav --model /已有模型/ggml-small.bin --out /项目/asr/P001.json
python scripts/check_narration.py check /项目/production/narration.json --out /项目/qa/narration.json
```

清单见 assets/narration-check.example.json。`paragraph_ids` 是批准稿的完整且有序段落清单，不能仅填已成功生成的部分。每段包含批准 `text`、实际 `audio`、`asr`、全局 `offset` 和时长；`asr_binding` 需来自转录时记录的音频及 ASR 哈希，不准事后算两个哈希就假定同源。新转录命令生成 `.binding.json`，将其记录引用内容填入对应段落。旧报告无绑定时保留待核对。

检查遗漏、重复/额外内容、截断、词序、数字/否定/限定和项目 `protected_terms`。保留原始 ASR 和差异文本、段落与时间范围。标点、空格和大小写可忽略；同音字归一化仅限项目明确的 `from/to/reason/reviewer`。关键字数量在归一化前检查，防止映射掩盖数字或否定差异。映射后无法精确定位的差异使用整段时间窗，不伪造逐词时间。

ASR 超过3秒无识别内容的间隔只提示“待听审区间”，不等于实际静音；正常停顿可在听审记录中解释。差异可能是 ASR 误识别，不能自动断言配音读错；整体相似度高也不能吞掉关键差异。名字、单位、日期、模型型号等在项目清单显式列为保护词。

输出将文字对照、信号、听感、用户接受分开；本脚本只完成文字对照，不能证明音色稳定、没有爆音或口型准确。未绑定 ASR、缺段、缺工具、未听审均不能自动算通过。不要因为升级检查器而重配已批准的声音。

## 3. 统一验收入口

```sh
python scripts/accept_episode.py /项目/production/acceptance.json --stage export --out /项目/qa/acceptance.json
```

支持 `content / voice / media / workbench / export`，逐阶段累积要求，同时输出 JSON 与 Markdown。缺项明确标为“未执行/待人工确认”，结果不是报错退出后的全绿。

清单包含 `project_id`、`subjects`（逻辑对象到路径）、`requirements`（每项必须绑定的对象）、`evidence` 与项目级 `deferred`。每项证据记录 `kind`、`subjects` 的实际哈希、`report` 及 `report_sha256`。回执同样绑定项目ID、检查项及全部对象哈希：

- 自动检查回执附 `source_report`、其哈希和可选 `result_path`（默认 status）；原始检查必须确实通过，不能仅把汇总状态改成 pass。
- 人工/用户回执有真实 `reviewer`、`scope`、`record`，包括反馈发生的上下文/记录位置。不能使用工具结果冒充人工观看或用户批准。
- 内容事实须绑定稿件、原始材料/证据表；声音须绑定稿件与音频；素材须绑定真实文件、选用清单和参数；工作台须绑定project、媒体与渲染文件；导出须绑定MP4、冻结快照、renderer与对应检查报告。
- 路径迁移不更改内容版本；新文件、新检查、新音频或新导出不得继承旧验收。测试夹具不得登记到正式接受记录。

验收入口是证据汇总，不自动执行所有检查，也不替换已有导出 technical-check 与 latest 发布门。通过文字/信号检查与“用户认为好听”分别记录。现有工程缺少可验证的旧绑定时，保留缺口，不否定此前用户反馈，也不补写未经执行的审片结论。

示例见 assets/acceptance.example.json。嘴型与表情延期只写当前项目的 `deferred`，不作为所有项目的通用合格标准。

## 隔离回归

使用独立测试目录，小型JSON复制；大媒体只读引用或硬链接，禁止在测试中原地写硬链接媒体。测试前后校验真实工程、音频、人物与成片哈希。验证局部失效、重复运行、损坏/缺失、跨期隔离、模糊提交、旧接受失效；回归仅检查已有媒体，不隐式调用配音、人物或导出。需要真正生成/导出另按用户授权执行。

## 命令结果与版本追踪（1.4.2）

检查入口统一返回：0=本项通过，2=已知阻塞/输入错误，3=尚未完成或需要人工/任务核对。调用者必须结合JSON范围读取结论，不能把“脚本已输出报告”当作通过。计划中尚需执行的任务返回2，已有任务待观察/审批返回3；配音文字疑点或未听审返回3；验收证据缺失待补返回3，错版本证据返回2。内容结构校验失败现在返回2（旧版为1），依赖旧退出码的调用方须调整。

渲染依赖由 assets/workbench/renderer-files.json 集中声明：预览/渲染五文件、导出执行代码及可选runtime/delivery配置。任务导入、服务端基线、JS导出报告消费同一清单；新工作台创建时带上清单与读取模块。清单本身也纳入版本。必要文件缺失不可静默跳过；可选配置从不存在变为存在、改写或删除均使对应检查失效。旧工作台未带清单时，导入器只读使用Skill清单，不自动更新该工程。

旧任务清单需要在隔离副本中重新导入/合并依赖，旧签名和接受记录不得直接移植为新版通过。代码/配置变化只影响工作台及导出链，不能因此要求重配音或重新生成人物。全片脚本、字幕、时间轴和媒体仍按各自已有依赖检查。
