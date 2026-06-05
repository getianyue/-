# Qwen Thermometer Reader

本项目是一个全新的本地命令行图片推理工程，用于基于 `Qwen2.5-VL-7B-Instruct` 和 LoRA 微调权重识别测温枪屏幕温度读数，并把识别结果绘制到原图左上角后保存为新图片。

当前本机没有实际模型文件时，请只运行 `dry_run` 流程，不要运行真实推理命令。

## 项目结构

```text
qwen_thermometer_reader/
├── main.py
├── requirements.txt
├── README.md
├── configs/
│   └── model_config.py
├── services/
│   ├── __init__.py
│   └── qwen_meter_service.py
├── utils/
│   ├── __init__.py
│   ├── image_io.py
│   ├── visualization.py
│   └── text_parser.py
├── data/
│   └── .gitkeep
└── outputs/
    └── .gitkeep
```

## 安装依赖

```bash
cd qwen_thermometer_reader
pip install -r requirements.txt
```

如当前环境没有网络或没有模型文件，不要尝试下载模型。请先确认本地模型和 LoRA 权重已经存在。

建议使用独立 Python 环境，例如：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 模型路径

默认路径定义在 `configs/model_config.py`：

```python
BASE_MODEL = "/home/models/Qwen2.5-VL-7B-Instruct"
LORA_MODEL = "/home/outputs/qwen_vl_meter_lora_stage2"
```

## Dry Run 测试

`dry_run` 是默认模式，不加载模型，不执行真实推理，只模拟识别结果 `36.5℃`，用于验证图片输入、输出目录创建和可视化绘制流程。

```bash
python main.py --image data/test.jpg --output outputs/result.jpg
```

或显式指定：

```bash
python main.py --image data/test.jpg --output outputs/result.jpg --dry_run
```

输入和输出都是图片。输入支持 `jpg`、`jpeg`、`png`，输出也支持这些格式。

## 连续处理 10 张抽帧图片

如果已经把视频抽帧图片放在 `data/video_frames/`，可以连续处理所有 `frame_*.jpg`：

```bash
mkdir -p outputs/video_frames

for img in data/video_frames/frame_*.jpg; do
  name=$(basename "$img" .jpg)
  python main.py \
    --image "$img" \
    --output "outputs/video_frames/${name}_result.jpg" \
    --base_model /home/models/Qwen2.5-VL-7B-Instruct \
    --lora_model /home/outputs/qwen_vl_meter_lora_stage2 \
    --no_dry_run
done
```

注意：当前 CLI 是单图入口，上述循环会每张图启动一次 Python 进程并重新加载模型，速度较慢，但命令简单可靠。如果需要高效批处理，可以后续改造成一次加载模型、多图循环推理。

## 真实模型推理命令

仅在本地模型文件和 LoRA 权重都存在、依赖安装完成、显存足够时运行：

```bash
python main.py \
  --image data/test.jpg \
  --output outputs/result.jpg \
  --base_model /home/models/Qwen2.5-VL-7B-Instruct \
  --lora_model /home/outputs/qwen_vl_meter_lora_stage2 \
  --no_dry_run
```

真实推理流程会加载 `Qwen2_5_VLForConditionalGeneration`、`AutoProcessor`、`PeftModel`，并通过 `qwen-vl-utils` 的 `process_vision_info` 处理图像输入。

## 服务器部署示例

上传项目到服务器后：

```bash
cd /home/qwen_thermometer_reader
pip install -r requirements.txt
python main.py --image data/test.jpg --output outputs/result.jpg
```

当前仓库默认不提交 `data/` 下的图片、视频和 `outputs/` 下的结果文件，只保留 `.gitkeep`。这是为了避免把大文件或测试数据推送到 GitHub。

## GitHub 推送

初始化并推送到远程仓库：

```bash
git init
git add .
git commit -m "Initial qwen thermometer reader project"
git branch -M main
git remote add origin https://github.com/getianyue/-.git
git push -u origin main
```

## 潜在报错与解决方法

### 模型路径不存在

报错示例：

```text
FileNotFoundError: Base model path does not exist: /home/models/Qwen2.5-VL-7B-Instruct
```

解决方法：确认 `--base_model` 指向真实存在的 Qwen2.5-VL 本地模型目录。不要让程序联网自动下载。

### LoRA 权重路径不存在

报错示例：

```text
FileNotFoundError: LoRA model path does not exist: /home/outputs/qwen_vl_meter_lora_stage2
```

解决方法：确认 `--lora_model` 指向真实存在的 PEFT/LoRA 权重目录，目录中通常应包含 adapter 配置和权重文件。

### CUDA 显存不足

报错示例：

```text
torch.cuda.OutOfMemoryError
```

解决方法：释放显存、降低输入图片分辨率、使用更大的 GPU、尝试量化加载，或调整 `device_map`。当前代码默认使用 `device_map="auto"`。

### qwen-vl-utils 未安装

报错示例：

```text
ImportError: qwen-vl-utils is required for Qwen2.5-VL image inputs.
```

解决方法：

```bash
pip install qwen-vl-utils
```

### transformers 版本不兼容

报错示例：

```text
ImportError: cannot import name 'Qwen2_5_VLForConditionalGeneration'
```

解决方法：升级到支持 Qwen2.5-VL 的 `transformers` 版本，并确认安装环境没有旧版本包冲突。

### Qwen2_5_VLForConditionalGeneration import 失败

可能原因包括 `transformers` 版本过旧、包安装不完整、Python 环境不是当前项目使用的环境。解决方法是检查：

```bash
python -c "import transformers; print(transformers.__version__)"
```

然后安装兼容版本。

### 图像路径不存在

报错示例：

```text
FileNotFoundError: Input image does not exist: data/test.jpg
```

解决方法：确认 `--image` 指向真实存在的 `jpg`、`jpeg` 或 `png` 文件。

### OpenCV 中文绘制乱码

本项目可视化使用 PIL 绘制英文前缀 `result: xxx`，避免 OpenCV 默认字体无法绘制中文的问题。如果需要绘制中文，请指定支持中文的字体，如 Noto Sans CJK。

### Windows 和 Linux 路径差异

默认模型路径是 Linux 绝对路径。Windows 下需要显式传入 Windows 风格路径，例如：

```bash
python main.py --image data/test.jpg --output outputs/result.jpg --base_model D:\models\Qwen2.5-VL-7B-Instruct --lora_model D:\outputs\qwen_vl_meter_lora_stage2 --no_dry_run
```

建议在 Windows 命令行中使用引号包裹包含空格的路径。

## 静态检查结论

- `main.py` 默认走 `dry_run`，不会加载模型。
- `QwenMeterService.predict()` 会在真实推理路径中延迟调用 `load_model()`。
- 输入图片路径会先检查存在性、文件类型和扩展名。
- 输出目录会自动创建。
- 可视化逻辑使用 PIL，文字绘制在左上角深色背景矩形上，避免结果看不清。
- 当前没有模型文件时，只能验证 dry_run 图片输入输出链路，不能验证真实模型输出质量。
