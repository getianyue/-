# 测温枪读数模块

本项目提供一个本地读数服务和样例脚本，用图片识别测温枪或标准仪屏幕读数。当前实现路线是：屏幕 ROI 定位、Qwen VLM 读数识别、温度格式后处理。

当前样例结论：

- `video1.webp` 标准仪样例预期读数为 `23.91 °C`。
- `image2.jpg` 亮屏测温枪样例预期读数为 `24.3 °C`。
- 当前测温枪流程只按亮屏 LCD 处理，不再兼容暗色 LCD 屏。

## 1. 进入本地环境

推荐使用本机已有的 `llmwiki` conda 环境：

```powershell
conda activate llmwiki
python --version
```

本项目要求 Python `>=3.10`。

## 2. 安装依赖

在项目根目录执行：

```powershell
python -m pip install -r requirements.txt
```

依赖包括 `fastapi`、`uvicorn`、`python-multipart`、`requests`、`Pillow`、`numpy` 和 `pytest`。

## 3. 配置 DashScope / Qwen VLM

服务通过环境变量读取 DashScope 凭证。不要把真实密钥写入代码或 README。

PowerShell 当前窗口临时配置：

```powershell
$env:DASHSCOPE_API_KEY="你的 DashScope API Key"
```

可选配置：

```powershell
$env:QWEN_VLM_MODEL="qwen3-vl-plus"
$env:QWEN_VLM_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:QWEN_VLM_TIMEOUT="15"
```

默认模型是 `qwen3-vl-plus`。如果现场更关注成本或延迟，可以把 `QWEN_VLM_MODEL` 改为 `qwen3-vl-flash`。

没有配置 `DASHSCOPE_API_KEY` 时，API 和脚本会返回 `status=failed` 和明确错误，不会伪造读数。

## 4. 运行测试

```powershell
pytest
```

测试覆盖：

- 温度文本抽取。
- 样例 ROI 定位。
- VLM JSON 响应解析。
- VLM 纯文本响应兜底解析。
- 服务成功/失败响应。
- 可视化图片生成。

## 5. 一条命令跑端到端流程

端到端脚本会自动完成：读取图片、定位 ROI、调用 Qwen VLM、解析读数、打印识别结果、生成左上角读数可视化图。

标准仪样例：

```powershell
python scripts/run_e2e.py --image video1.webp --device-type standard_meter
```

亮屏测温枪样例：

```powershell
python scripts/run_e2e.py --image image2.jpg --device-type thermogun
```

如果当前终端没有配置 `DASHSCOPE_API_KEY`，脚本会提示输入。输入的密钥只在当前进程中使用，不会写入文件。

成功时会输出类似：

```json
{
  "status": "ok",
  "reading": 23.91,
  "unit": "°C",
  "device_type": "standard_meter",
  "confidence": 0.92,
  "roi_box": [67, 188, 289, 320],
  "output_image": "C:\\Users\\A\\Documents\\测温枪读数\\outputs\\video1_result.jpg"
}
```

失败时只输出失败原因、模型文本和 ROI 框，不生成伪造读数图。

## 6. 启动本地 API 服务

```powershell
uvicorn temp_reader.app:app --app-dir src --host 0.0.0.0 --port 8000
```

健康检查：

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
- `confidence`：模型或规则后的置信度。
- `raw_model_text`：模型输出文本或可见读数字符串。
- `roi_box`：原图中的裁剪区域 `[x1, y1, x2, y2]`。
- `raw_model_result`：模型原始响应。
- `debug`：ROI 定位调试信息，成功时返回。
- `error`：失败原因，仅失败时出现。

## 8. 使用脚本识别样例

不启动 API，也可以直接用脚本调用服务逻辑。

```powershell
python scripts/read_sample.py video1.webp --device-type standard_meter
python scripts/read_sample.py image2.jpg --device-type thermogun
```

## 9. 生成可视化输出图

识别成功后，可以生成一张在原图左上角标出读数的图片。

```powershell
python scripts/visualize_reading.py video1.webp --device-type standard_meter --output outputs/standard_meter_result.jpg
```

输出文件：

```text
outputs/standard_meter_result.jpg
```

## 10. 常见问题

### 未配置 DashScope 凭证

现象：

```text
Qwen VLM is not configured. Set DASHSCOPE_API_KEY.
```

处理：按第 3 步设置 `DASHSCOPE_API_KEY`。

### 测温枪暗屏样例识别失败

当前需求已收窄为亮屏 LCD 测温枪，不再兼容暗色 LCD 屏。现场采集时请保持屏幕背光开启、正对相机，并减少反光。
