# 依赖与跨电脑迁移

本 Skill 自带写作规范、数据校验、TTS/ComfyUI 适配器及工作台。唯一明确的外部 Skill 依赖是链接获取阶段的 cmm-content-downloader；已有材料时不需要它。数字人阶段直接使用服务 API，不依赖其他数字人口播 Skill 的目录、脚本、persona 或模板。

## 按阶段准备

| 阶段 | 环境要求 | 配置与验证 |
|---|---|---|
| 已有逐字稿 → 内容稿 | Agent；Python 3.9+ 用于校验 | `--stage content` 仅检查校验运行环境，不证明内容质量 |
| 链接获取 | Node、cmm-content-downloader、其下载后端及平台登录条件 | `downloaderDir` 可省略以使用同级目录；检查后按 acquisition.md 运行下载器 doctor |
| 本地转录 | FFmpeg/FFprobe、whisper-cli、多语言模型 | `asrModel`；平台字幕可用时不强制重新转录 |
| 配音 | 已有 VoxCPM 兼容 CLI、专用 Python 环境、模型、批准的声音参考 | `python`、`generator`、`ttsModelFiles`、`referenceAudio`；续接另需 `referenceText` |
| 数字人 | 可连接的原生 ComfyUI API、选定工作流中的全部节点与模型 | `comfyUrl`、`avatarGraph`、`referenceImage`；认证只存 `tokenEnvironment` 变量名 |
| 工作台与导出（默认原生） | Python、Node、FFmpeg/FFprobe、已安装 HyperFrames CLI 及其可用浏览器、思源黑体、GSAP | `workbenchEngine=hyperframes`、`hyperframesCli`、`font`、`gsap`；原生浏览器检查见 hyperframes-workbench.md |
| 旧Canvas兼容 | Python、Node、FFmpeg/FFprobe、Playwright、可启动的 Chromium/Chrome | `workbenchEngine=legacy`、`playwrightModule`、`browserExecutable` |
| 音频技术检查 | FFmpeg、含 NumPy 的 Python | 用配置中的 Python 运行 check_audio.py |

不用完整制作时不必安装全部依赖。TTS 模型兼容性、显存是否足够、平台登录、OCR、字体和音色听感不能仅靠文件存在判定。H3 的模型与节点在 ComfyUI 主机上检查，客户端不要求有 GPU；不同硬件的可运行尺寸、速度与质量必须短测，不承诺固定显存下必定成功。

## 配置文件

将 assets/runtime.example.json 复制到**项目目录**，改为新机器真实配置；不要修改通用示例为个人路径。它的平铺字段可直接供 run_local.py 使用。原生工作台使用配置中的 hyperframesCli（执行命令传 --cli），不借旧Playwright导出器。仅旧Canvas导出将 playwrightModule/browserExecutable 同步到工作台 runtime.json，或使用 AI_FRONTIER_PLAYWRIGHT_MODULE / AI_FRONTIER_BROWSER。声音和人物素材留在项目私有目录；不把凭证、录音或模型打包进 Skill。

路径推荐绝对路径。Python/TTS 与 NumPy 可在现有虚拟环境；不要使用另一台电脑旧虚拟环境的二进制。远程服务地址不可默认照搬；确认网络、授权和服务实际模型。示例 `/configure/…` 都是占位符，不是预装资产。

## 检查命令

```bash
python3 scripts/doctor.py --stage content
python3 scripts/doctor.py --config /project/runtime-private.json --stage voice
python3 scripts/doctor.py --config /project/runtime-private.json --stage avatar --online
python3 scripts/doctor.py --config /project/runtime-private.json --stage all --online
```

默认不访问服务；`--online` 仅 GET 服务状态及节点/模型清单，不上传、不生成。原生doctor检查CLI可执行性并提示另跑原生浏览器检查；旧Canvas doctor会启动并关闭独立无头浏览器，不操作用户页面。检查不安装依赖、不修改配置、不输出令牌。JSON 输出缺失项和补齐方向：退出码 0=所选自动检查就绪，2=缺失/阻塞，3=仍需服务核对或人工验证。不是所有项为绿色才允许写稿，应按本次阶段判断。

## 换机顺序与验收

1. 复制本 Skill，以及所需阶段的下载 Skill；单独迁移项目媒体、稿件、声音参考、工作流和编辑数据。保留文件哈希；不复制凭证、缓存及旧虚拟环境。
2. 配置新路径和服务。先跑各阶段 doctor，将缺口列清；安装、模型下载和服务变更另获授权。
3. 检查中文字体可用、解释图和字幕无缺字。原生工程的HTML/CSS/GSAP是实时编辑源，旧Canvas才使用project.json；修复旧绝对素材路径后检查所有媒体可读。不要用旧导出快照覆盖实时编辑。
4. 运行单元测试、项目校验与工作台测试。内容、声音、人物分别验收；环境通过不能替代实际生成与听看。
5. 经授权生成短配音和单镜头短测，核对音色、人物及规格，再进行长流程。记录新机配置、软件版本、模型标识和实测结果到项目。

未完成换机实测时只能报告“检查器/迁移文档已验证”，不能声称另一台机器端到端通过。

## 工程存储与已有项目检查

本机项目根目录位于 ~/.config/ai-frontier/storage.json 的 projectRoot，换机重新配置。`scripts/workbench.py inspect /project/workbench` 只读列出缺失媒体和工程外依赖，不修改历史报告或工程。导出状态和最新成片索引随工程保存；新机器不自动重提未完成任务。

整期任务、配音文字完整性与分阶段验收命令见 [episode-management.md](episode-management.md)。新增管理/比较/汇总脚本使用 Python 标准库；需要新转录时才调用已有 ffmpeg、whisper-cli 与本地模型，不自动安装依赖。

## Windows 与 macOS 入口

在 Skill 根目录执行命令。macOS 通常使用 `python3`，Windows 使用可用的 `python` 或 `py -3`；将文档示例中的 Python 入口替换为已检测到的入口。Windows 在当前 PowerShell 会话设置 `$env:PYTHONUTF8="1"` 后再运行脚本，确保中文 JSON/稿件按 UTF-8 读取；不修改系统编码。JSON 路径可使用 `C:/projects/example/...`，Python 虚拟环境解释器为 `.../Scripts/python.exe`，macOS 为 `.../bin/python`。媒体 URL 使用正斜杠，由创建/上传适配器生成。

Python 可从 python.org 获取，Node.js 使用现有受支持 LTS，FFmpeg/FFprobe 使用适用于当前系统的发行包；Playwright 使用现有 Node 包及浏览器可执行文件。whisper-cli、多语言模型及 ComfyUI 仅在相应阶段需要。先运行 doctor 报缺项；安装前确认具体来源、版本和目录，安装后重跑同阶段检查及短样例。检查器不自动安装，也不执行下载器后端的登录。

配音接口只适配支持 `--mode`、`--text`、`--ref-audio`、`--steps`、`--seed`、`--output`（续接另有 `--ref-text`）的现有 CLI。本仓库不提供 TTS 推理引擎；没有该接口时可先在其他工具生成并审核旁白 WAV，再导入工作台，不要求寻找作者私有脚本。没有下载 Skill 时同样可直接提供本地逐字稿与素材。

## 可执行依赖探测

FFmpeg/FFprobe 不仅检查 PATH，还用5秒超时运行所选二进制的 `-version`。缺失、无法执行、非零退出、超时或返回其他程序输出均阻塞，并附 reason；成功记录版本。此探测不处理媒体，不证明具体编码器/模型兼容性，也不自动安装或修复工具。
