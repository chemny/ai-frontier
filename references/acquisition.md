# 材料获取与复用

先检查本机CLI、MCP或专用接口。已安装的 cmm-content-downloader 是下载/转录依赖。优先按Skill所在目录查找同级 `cmm-content-downloader/SKILL.md` 和 `scripts/cmm-content-downloader.mjs`，或使用用户指定的安装位置。找到后先读取其实际文档；缺失就报告依赖缺失，不复制其他目录的技能或自动安装。

入口形式：

```bash
node {DOWNLOADER_DIR}/scripts/cmm-content-downloader.mjs doctor
node {DOWNLOADER_DIR}/scripts/cmm-content-downloader.mjs destination
node {DOWNLOADER_DIR}/scripts/cmm-content-downloader.mjs inspect "SOURCE_URL"
node {DOWNLOADER_DIR}/scripts/cmm-content-downloader.mjs run "SOURCE_URL" --mode both --output "/chosen/task/path"
```

参数以已安装版本文档为准。不要捏造它支持的本地视频输入参数。纯写稿可只取文字；需要镜头规划时取视频。用户未要求更换保存偏好时只传本次output，不修改全局destination。已有同源视频/字幕优先复用。

原始语言人工字幕优先，其次平台自动字幕，再按已有转录能力处理。字幕请求失败不等于无字幕。认证失败、限流、部分下载保留实际状态，遵守下载器的有界重试与登录规则。读取浏览器会话按用户授权处理，不把旧任务会话许可扩展到新账号或其他用途。

原视频用ffprobe等现有工具检查实际文件、时长、视频和声音轨道。单有元数据、封面、零退出码或一个输出目录不能证明完整下载。登记真实返回路径，不猜目录名。

证据转录方式记录 `manual_subtitle`、`automatic_subtitle`、`local_asr`、`provided_text`。缺失时间戳时用段落定位和 `verification=needs_review`，不造视频秒数。字幕重叠去重时保留原始VTT，不把访谈原片的时间码挪给新口播。

敏感临时下载URL、cookie、账号和引擎原始日志不进入通用模板。仅视频链接本身不授权播放列表、频道或账号批量采集。

## 本地视频且没有字幕

当前下载器CLI没有已确认的本地视频输入参数。复用doctor发现的FFmpeg、whisper-cli及现存多语言模型，直接从本地文件识别，不重新下载或引入其他Skill：

```bash
ffmpeg -n -i "/absolute/input.mp4" -vn -ar 16000 -ac 1 "/task/local-asr-audio.wav"
whisper-cli -m "/existing/multilingual-model.bin" -f "/task/local-asr-audio.wav" -l auto -otxt -osrt -of "/task/local-asr"
```

路径使用本次任务独有文件名，先检查是否存在，不覆盖用户文件。模型位置来自现有doctor配置或用户设置，不自动下载。保留SRT时间戳与原识别输出，transcript_method=local_asr；先检查音轨有实际语音，空白结果报告失败。临时音频清理由任务范围决定，只移除自己生成且不再需要的文件。长视频识别不可恢复时报告实际进度，不承诺断点续跑。仅识别得到的时间戳不等于每句已被人工校正。
