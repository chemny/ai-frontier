# 图解运行验收工具

`scripts/check_graphics_runtime.py` 提供 plan、capture、compare、audio 四个独立命令。它不配音、不生成人物、不调用视频 render、不登记成片。只有 capture 调用本机 HyperFrames CLI 生成静态 PNG；只在隔离工程运行，CLI可能创建工程缓存。输出路径已存在会拒绝覆盖。

## 使用

```sh
python scripts/check_graphics_runtime.py plan /isolated/workbench --out /isolated/qa/plan.json
python scripts/check_graphics_runtime.py capture /isolated/workbench --plan /isolated/qa/plan.json --cli /installed/hyperframes --out /isolated/qa/stills
# 可用 --frames 0,120,240 限定测试范围，报告不能将子集声称为完整覆盖。
python scripts/check_graphics_runtime.py audio /isolated/workbench --reference /approved/voice.wav --sha256 APPROVED_SHA256 --out /isolated/qa/audio.json
python scripts/check_graphics_runtime.py compare /isolated/workbench --capture /isolated/qa/stills/capture.json --video /existing/export.mp4 --binding /existing/export.binding.json --out /isolated/qa/comparison
```

plan 读取当前 HTML 及嵌套场景，生成镜头切点/中点和节点、连接线显隐边界的整数帧采样计划，绑定当前运行文件哈希。新生成器输出 data-af-visible-from/until 供定位；手写、旧版或 Studio 另改动画没有同步元数据时，必须人工核对实际时间轴。元数据是采样提示，不是画面正确的证明。对于生成器的显式数值 GSAP 命令，会核对实际入场时间与元数据；Studio 改动后不一致将阻止采样，需按保存后的实际时点审阅并同步元数据，不能回写旧计划覆盖动画。旧动画无元数据会报告覆盖缺口，不能猜任意 JavaScript 的真实时点。

capture 验证计划版本、保存主合成截图及每张图哈希，采集前后再次核对源。独立、唯一输出目录避免旧截图混入；不使用远程图像分析。返回 captured_requires_visual_review，必须实际检查节点和连线状态、阅读顺序与口播语义，不能当成“自测通过”。

compare 只读取已经存在、与截图源版本完全绑定的 MP4；尺寸、帧率、总帧数或源哈希不匹配即拒绝。使用精确帧号抽取画面；全图误差和64像素局部块误差同时检查，避免大片背景掩盖局部文字缺失。报告像素差异，不自动判定文案或动效节奏正确。未授权导出时，只可用既有匹配成片测试该命令；修复后的新工程没有新成片，就明确新导出一致性待测，不能把旧视频改绑到新源。

compare 需要已有 NumPy、Pillow 和 FFmpeg；其余命令使用 Python 标准库，capture另需本机HyperFrames。缺依赖报告，不自动安装。

audio 验证批准参考文件的固定哈希、唯一旁白与所有视频静音，并核对旁白字节一致。不证明导出声音无爆音；有既有成片时可用 check_audio.py --reference 另做波形检查，实际听审单列。

## 必须保留的反例测试

入场前提前显示、首节点被同时间隐藏、连接线先于目标、倒退后状态残留、互斥误标、源改后复用旧采样、截图被替换、音轨不匹配、输出目录已有证据。测试不得触发新视频生成；正式工程和确认样例用哈希保护。
