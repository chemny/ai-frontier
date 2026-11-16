# 新项目默认：HyperFrames 完整视频工作台

`workbench.py create` 默认创建原生 HyperFrames 工程。旧 Canvas 仅维护历史工程；明确创建兼容工程需 `--engine legacy`。现有工程的 inspect/check/serve/render 按 index.html 的原生合成标记识别引擎。不得把旧 project.json 的创建或导出命令直接套到原生工程。

## 两个创建入口

完整混剪计划：

```sh
python scripts/workbench.py create --plan /project/mixed-plan.json --out /project/workbench
```

计划见 assets/hyperframes/mixed-plan.example.json。clips 按顺序排列，duration_frames/in_frame 为整数帧；支持 avatar、source、graphic。视频默认静音；只有一条 narration。字幕按全局帧对齐，跨镜头字幕会分拆以保持真人/图解的批准颜色。图解输入为独立 HyperFrames 场景包 index.html，具有唯一合成 ID（场景计划设置 composition_id，不使用主时间轴保留的 main）、明确时长及完整本地依赖。字幕统一放主时间轴，图解包不要再带配音/字幕。六类解释图可用 graphics_workbench.py 创建场景包，再接入混剪计划。文本和图形不栅格化。

复用已编辑的原生工程：

```sh
python scripts/workbench.py create --source /existing/native-project --out /new/isolated-workbench
```

按真实 HTML/CSS 依赖复制，保留原文、样式和 GSAP，不从旧计划重建；代码及媒体独立复制，目标存在拒绝覆盖。仅复制运行依赖和相关许可文件，不复制缓存与大批测试录像。工程副本属于用户授权的工作产物，不额外制造媒体备份。计划路径相对计划文件；原生工程的运行依赖必须位于工程目录内，缺文件、越界和远程资源报错，不能隐式联网下载。动态 JavaScript 加载的额外资源需显式纳入工程并用原生检查验证，当前静态依赖扫描不保证发现任意运行时代码请求。

## 检查和编辑

```sh
python scripts/doctor.py --stage workbench --config /project/runtime.json
python scripts/workbench.py inspect /project/workbench
python scripts/workbench.py check /project/workbench --strict
python scripts/workbench.py serve /project/workbench --cli /existing/hyperframes --port 8796
hyperframes check /project/workbench --no-craft --samples 40 --json
```

runtime.json 设置 workbenchEngine=hyperframes、hyperframesCli、font、gsap。doctor 检查CLI、FFmpeg等依赖，不安装软件；实际浏览器和字体渲染仍须原生检查。旧浏览器配置仅服务 legacy 引擎。

inspect/check 使用当前 HTML 而非 initial-plan.json；严格检查媒体时长，所有源视频静音、唯一旁白、引用完整和片段时序。它不替代原生浏览器检查、语义审读、音色和节奏听审。编辑入口只有 HyperFrames Studio；改后保存重开，并用实际文件复查。初始 JSON 不是双向编辑存储，禁止从中回写覆盖 Studio 编辑。

解释图 motion 缺省为 none；节点 at/until 缺省覆盖整段，emphasis 缺省或 null 不高亮。仅显式请求 rise/fade 才入场，显式 at>0 配 none 表示延迟直接出现。需要强调时给有效帧区间，避免短促闪动。既有明确配置的模板仍保持原行为，不能更新生成器后重建已确认项目。

## 任务与导出

```sh
python scripts/import_episode.py /project/workbench --project-id episode-id --out /project/production/tasks.json
python scripts/workbench.py render /project/workbench --cli /existing/hyperframes --output /project/workbench/exports/candidate.mp4
python scripts/workbench.py deliver /project/workbench --video /project/workbench/exports/candidate.mp4 --binding /project/workbench/exports/candidate.binding.json --name 本期名称
```

原生任务从当前依赖文件生成 voice/media/workbench/export 分层任务，不伪造旧 project.json。HTML内字幕和图形目前保守地共同版本化；仅改图解不应失效音频/人物输入。批准状态需绑定真实检查回执，不能仅靠导入自动通过。

render 仅在授权导出时调用本机原生CLI；记录导出前文件哈希，成功后核对源未改变，再绑定成片哈希。输出已存在拒绝覆盖。deliver 是显式登记步骤：核对同一源、同一视频、尺寸/帧率/帧数和完整解码，再登记具名历史视频、固定最新视频与导出索引。索引技术通过不等于用户验收。

隔离测试登记指定 `--out /isolated/成片`，不触及正式索引。已批准旧导出需使用原有导出前哈希清单转为相对路径绑定，核实视频哈希；不能事后重新扫描当前工程冒充历史基线。正式化仍需用户授权。

当前适配器不提供旧Canvas的HTTP任务恢复接口或从中断帧续跑；原生导出失败保留输出和回执待查，不自动重试或误登记完成。不要对原生工程调用旧 watch、relink、captions 命令；不支持的操作报错，改用原生编辑及单独的字幕流程。

## 未授权生成或导出时的回归范围

测试新项目默认路由、旧格式识别、完整原生复制、混剪计划的三类镜头、静态默认/可选强调、缺依赖/越界/覆盖拒绝、任务依赖、版本变更拒绝登记及已有成片登记。运行浏览器检查及静帧验证，不生成新声音、人物或成片。正式工程与已确认样例用哈希保护。完整导出链路只有实际执行后才能单独声明通过。


## 完整工程验收

1. 打开本次交付的完整主合成（通常为 index），核对总时长与全片镜头、旁白、字幕、解释图。提供可直接访问的整期 Studio 链接，说明主合成与子场景区别；数秒测试片只能证明局部功能，不能替代整期验收。
2. 正式工程保持只读，在隔离工程记录运行依赖哈希。若隔离工程已有用户修改，先识别并保留，不用正式版或旧初始计划覆盖。
3. 实际通过 Studio 修改一处文字和一个已有动效参数，确认保存落盘，关闭重开或刷新后读取原值与修改值，并检查预览。文件脚本修改、HTTP接口成功或文件哈希变化不能冒充 Studio 界面编辑测试。记录具体操作、对象、值和证据。
4. 通过编辑界面恢复测试值，验证完整运行依赖与测试前一致；若 Studio 引入额外序列化变化，核对差异后恢复本次操作涉及的文件，明确区分界面恢复与文件恢复。任何测试标记不得进入交付。
5. 经授权从恢复后的完整主合成执行新版 render，保留导出前源哈希和成片绑定；再执行 deliver 到隔离成片目录。只登记旧视频不算本轮新导出链路通过。未授权导出时明确保留此项待测。
6. 核对尺寸、帧率、帧数、音轨、全片解码、旁白来源和时延；比较人物、采访、解释图、切点及关键入场/强调前后的同帧预览与导出。检查起中末段播放与拖动定位。自动检查、抽样动态审阅、全片人工听看和用户验收分别记录，不互相替代。
7. 交付完整 Studio、具名成片和简短操作入口；正式工程保护哈希不变。用户验收绑定本次具体工程和成片版本，技术通过后仍标为待用户验收。

## 服务生命周期与24fps导出

- `serve` 使用 HyperFrames 原生 `preview --background --no-open`，启动命令正常退出后 Studio 应仍可访问。交付给用户持续操作的服务不得依附临时工具会话的 `--foreground` 进程；关闭标签页、执行会话重载与后台服务生命周期应分离。原生后台不是系统守护进程，不承诺系统重启或崩溃自动恢复。
- 启动后记录原生返回的日志路径、项目和端口，用 `preview <project> --status` 及页面响应确认同一项目健康。只停止本项目明确授权的服务，不能用 `--kill-all`。
- 工程24fps不代表 Studio 的导出面板也是24fps。首次使用、新浏览器/端口或清除站点数据后，进入 Renders 面板，显式核对 MP4、1344×768、24fps 和质量，再点 Export。顶部 Export 可能直接启动任务，不能当作打开设置的按钮。
- CLI `render` 显式传入24fps；工程不是24fps时拒绝导出，不静默改变时间轴。保存独立 `.render.log` 和 `.binding.json`，包含命令、PID、开始/结束时间和退出码；失败保留诊断，已有输出、日志或回执拒绝覆盖。
- 非正常终止可能来不及写失败状态。恢复时结合进程、原生日志和输出核实；`rendering` 回执不等于仍在运行，不能盲重试或登记完成。UI导出同样在提交前保存源哈希，完成后绑定实际MP4与原生日志。
- `Failed to fetch` 是连接失败表现，不能当作根因。检查后台是否存活、最后阶段、会话生命周期和系统事件；无证据不得写成内存不足、GPU错误或素材损坏。
- 验收包含启动命令结束后服务存活、UI帧率保存重开、真实整期导出完成、24fps/完整帧数/单旁白/完整解码、关键动效同帧一致及源哈希不变。保存新的具名成片，旧成片保留。模拟故障测试不能冒充真实后台崩溃恢复测试。
