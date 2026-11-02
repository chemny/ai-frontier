# 交付与项目数据契约 v1

项目目录建议含：`project.json`、`口播稿.txt`、`议题与编辑说明.md`、`观点证据表.md`、`镜头脚本.csv`、`字幕断句.csv`、`字卡清单.csv`、`制作交接.md`。实际命名可调整；不要覆盖用户编辑，修订前核对当前版本与批准状态。

`assets/project-template.json` 中空数组表示尚未生成，不能标为完成。

## 必需结构

- `schema_version=1`；`status` 为 draft / review_ready / production_ready。
- `settings` 包含 audience、style、platform、target_minutes；未知时null或保守假设并说明。
- `sources[]`：id、role（primary / reference）、kind（video / transcript）、url、local_path、duration_seconds、transcript_path、transcript_method。路径相对project.json解析；未知值用null，不能空字符串伪装。
- `evidence[]`：id、attribution（interviewee / interviewer / publisher / explanation / inference）、speaker、claim、verification（subtitle_checked / audio_checked / external_checked / source_description_checked / needs_review）、caveats、locators[]。每个locator含source_id，时间定位用start/end秒，或无时间文本用text_anchor，不凭空生成时间。
- `paragraphs[]`：id、role（narration / transition）、text、evidence_ids。口播为这些text按顺序以空行连接；transition可无证据，但不得夹带事实主张。不能用角色标记绕过内容审读。
- `audio`：status（not_generated / generated）、path、duration_seconds。generated表示真实文件存在，且经媒体工具核验。
- `shots[]`：id、paragraph_id、evidence_ids、type（avatar / source / graphic）、usage（presentation / broll / synchronous_quote）、timeline={start,end,basis}；basis为estimated / aligned。source_range={source_id,start,end}可为空；material_status为available / planned，material_path可为空；audio_mode、purpose。素材范围与观点依据是独立数据。
- `captions`：status（planned / aligned）、cues[]、keyword_cards[]、srt_path。cue含id、paragraph_id、text；仅aligned时有start/end。卡片含id、paragraph_id、text、effect、timing_basis（paragraph / aligned），对齐后才加start/end。
- `exports`：narration_file；`production_gaps[]`、`editorial_notes[]`。

## 观点证据表

每个关键说法需有来源，标明归属、时间/段落定位、释义、限定和核验层级。标题和开头单独审读。编者解释也关联依据；新增事实需另找来源。用自动字幕对照只标subtitle_checked，不能升级成听过原声或外部事实核验。

表格是JSON的可读视图。变更稿件时同步段落映射和证据，删去不用的引语，不因为ID仍存在就认为语义已经一致。

## 状态

- draft：未完成或仍有关键核验疑点，保留可用成果。
- review_ready：稿件与制作方案可供审阅，允许存在明确的配音/素材缺口和估算时间。
- production_ready：所有用于制作的关键证据无needs_review，最终音频已生成并核验，镜头时间已校准，所需素材就绪、字幕已对齐；仍不等于视频已渲染或已发布。

校验器只能检验部分结构条件；语义正确性、来源真实性、发音、观感和最终状态必须人工复核。

官方发布页/配文可用publisher与source_description_checked，明确不是采访听审。显示字幕允许省略普通停顿标点，覆盖检查保留全部实词、否定、数字及必要符号；纯口播导出仍严格匹配有标点的原稿。视频工作台使用独立schemaVersion=2契约，见workbench.md。
