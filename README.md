# 测温枪读数模块

本项目提供一个本地读数服务和样例脚本，用图片识别测温枪或标准仪屏幕读数。当前实现路线是：屏幕 ROI 定位、图像增强、百度 OCR 多接口候选、温度格式后处理。

百度 OCR 当前调用策略：

- 优先尝试仪器仪表盘读数识别 `/meter`。
- 同时尝试通用文字识别高精度版 `/accurate_basic` 和通用文字识别 `/general_basic`。
- 从多个 OCR 返回中选择最可信的温度候选。

当前样例结论：

- `video1.webp` 标准仪样例可识别为 `23.91 °C`。
- `image2.jpg` 亮屏测温枪样例可识别为 `24.3 °C`。
- 当前测温枪流程只按亮屏 LCD 处理，不再兼容暗色 LCD 屏。

## 1. 进入本地环境

推荐使用本机已有的 `llmwiki` conda 环境：

```powershell
conda activate llmwiki
```

确认 Python 版本：

```powershell
python --version
```

本项目要求 Python `>=3.10`。

## 2. 安装依赖

在项目根目录执行：

```powershell
python -m pip install -r requirements.txt
```

已验证依赖包括：

- `fastapi`
- `uvicorn`
- `python-multipart`
- `requests`
- `Pillow`
- `numpy`
- `pytest`

## 3. 配置百度 OCR 凭证

服务通过环境变量读取百度 OCR 凭证。不要把真实密钥写入代码或 README。

PowerShell 当前窗口临时配置：

```powershell
$env:BAIDU_OCR_API_KEY="你的 API Key"
$env:BAIDU_OCR_SECRET_KEY="你的 Secret Key"
```

配置只对当前 PowerShell 窗口有效。重新打开终端后需要重新设置。

没有配置凭证时，API 和脚本会返回 `status=failed` 和明确错误，不会伪造读数。

## 4. 运行测试

如果在 VSCode 的 cmd 终端里运行，建议先设置 UTF-8 输出，避免 `°C` 等字符触发 Windows GBK 编码问题：

```cmd
set PYTHONIOENCODING=utf-8
```

```powershell
pytest
```

测试覆盖：

- 温度文本抽取。
- 样例 ROI 定位。
- 无效图片处理。
- 服务成功/失败响应。
- 可视化图片生成。

当前验证结果：`13 passed`。

## 5. 一条命令跑端到端流程

端到端脚本会自动完成：读取图片、调用百度 OCR、解析读数、打印识别结果、生成左上角读数可视化图。

标准仪样例：

```powershell
python scripts/run_e2e.py --image video1.webp --device-type standard_meter
```

亮屏测温枪样例：

```powershell
python scripts/run_e2e.py --image image2.jpg --device-type thermogun
```

如果当前终端没有配置 `BAIDU_OCR_API_KEY` 或 `BAIDU_OCR_SECRET_KEY`，脚本会提示输入。输入的密钥只在当前进程中使用，不会写入文件。

成功时会输出类似：

```json
{
  "status": "ok",
  "reading": 23.91,
  "unit": "\u00b0C",
  "device_type": "standard_meter",
  "confidence": 0.8,
  "roi_box": [67, 188, 289, 320],
  "output_image": "C:\\Users\\A\\Documents\\测温枪读数\\outputs\\video1_result.jpg"
}
```

默认输出图片路径：

```text
outputs/<图片名>_result.jpg
```

也可以指定输出路径：

```powershell
python scripts/run_e2e.py --image video1.webp --device-type standard_meter --output outputs/standard_meter_result.jpg
```

失败时只输出失败原因、OCR 文本和 ROI 框，不生成伪造读数图。

## 6. 启动本地 API 服务

在项目根目录执行：

```powershell
uvicorn temp_reader.app:app --app-dir src --host 0.0.0.0 --port 8000
```

服务启动后，浏览器或命令行访问健康检查：

```powershell
curl http://127.0.0.1:8000/health
```

预期返回：

```json
{"status":"ok"}
```

## 7. 调用 API 识别读数

标准仪样例：

```powershell
curl -X POST "http://127.0.0.1:8000/readings/temperature" `
  -F "file=@video1.webp" `
  -F "device_type=standard_meter"
```

测温枪样例：

```powershell
curl -X POST "http://127.0.0.1:8000/readings/temperature" `
  -F "file=@image2.jpg" `
  -F "device_type=thermogun"
```

`device_type` 可选值：

- `auto`：自动判断测温枪或标准仪。
- `thermogun`：按测温枪亮屏 LCD 处理。
- `standard_meter`：按标准仪蓝色亮屏处理。

响应字段：

- `status`：`ok` 或 `failed`。
- `reading`：识别到的数值；失败时为 `null`。
- `unit`：默认 `°C`。
- `device_type`：最终使用的设备类型。
- `confidence`：综合 OCR 和规则后的置信度。
- `raw_ocr_text`：OCR 原始文本拼接。
- `roi_box`：原图中的裁剪区域 `[x1, y1, x2, y2]`。
- `raw_ocr_result`：OCR 原始响应。
- `error`：失败原因，仅失败时出现。

## 8. 使用脚本识别样例

不启动 API，也可以直接用脚本调用服务逻辑。

标准仪样例：

```powershell
python scripts/read_sample.py video1.webp --device-type standard_meter
```

测温枪样例：

```powershell
python scripts/read_sample.py image2.jpg --device-type thermogun
```

标准仪样例预期会得到 `reading: 23.91`。亮屏测温枪样例预期会得到 `reading: 24.3`。

## 9. 生成可视化输出图

识别成功后，可以生成一张在原图左上角标出读数的图片。

```powershell
python scripts/visualize_reading.py video1.webp --device-type standard_meter --output outputs/standard_meter_result.jpg
```

输出文件：

```text
outputs/standard_meter_result.jpg
```

当前已生成的示例输出图就是标准仪样例，左上角标注 `23.91 °C`。

## 10. 常见问题

### 未配置百度 OCR 凭证

现象：

```text
Baidu OCR is not configured. Set BAIDU_OCR_API_KEY and BAIDU_OCR_SECRET_KEY.
```

处理：按第 3 步设置环境变量。

### PowerShell 输出里的 `°C` 乱码

API 返回本身是正常的。脚本默认用 JSON 转义输出，例如 `\u00b0C`，避免 Windows 控制台编码问题。如果使用 cmd 终端，先执行 `set PYTHONIOENCODING=utf-8`。

### 测温枪暗屏样例识别失败

当前需求已收窄为亮屏 LCD 测温枪，不再兼容暗色 LCD 屏。现场采集时请保持屏幕背光开启、正对相机，并减少反光。
