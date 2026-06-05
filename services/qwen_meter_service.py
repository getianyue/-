from pathlib import Path
from typing import Any

from configs.model_config import DEFAULT_PROMPT
from utils.image_io import validate_input_image


class QwenMeterService:
    def __init__(
        self,
        base_model: str,
        lora_model: str,
        device_map: str | dict[str, Any] = "auto",
        torch_dtype: str = "auto",
        prompt: str = DEFAULT_PROMPT,
        max_new_tokens: int = 64,
    ) -> None:
        self.base_model = base_model
        self.lora_model = lora_model
        self.device_map = device_map
        self.torch_dtype = torch_dtype
        self.prompt = prompt
        self.max_new_tokens = max_new_tokens

        self.model = None
        self.processor = None

    def load_model(self) -> None:
        base_path = Path(self.base_model)
        lora_path = Path(self.lora_model)
        if not base_path.exists():
            raise FileNotFoundError(f"Base model path does not exist: {base_path}")
        if not lora_path.exists():
            raise FileNotFoundError(f"LoRA model path does not exist: {lora_path}")

        try:
            from peft import PeftModel
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        except ImportError as exc:
            raise ImportError(
                "Failed to import Qwen2.5-VL dependencies. Check transformers, peft, "
                "accelerate, torch, and qwen-vl-utils installation."
            ) from exc

        self.processor = AutoProcessor.from_pretrained(
            self.base_model,
            trust_remote_code=True,
        )
        base = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            self.base_model,
            torch_dtype=self.torch_dtype,
            device_map=self.device_map,
            trust_remote_code=True,
        )
        self.model = PeftModel.from_pretrained(base, self.lora_model)
        self.model.eval()

    def predict(self, image_path: str) -> str:
        validate_input_image(image_path)

        if self.model is None or self.processor is None:
            self.load_model()

        try:
            from qwen_vl_utils import process_vision_info
        except ImportError as exc:
            raise ImportError("qwen-vl-utils is required for Qwen2.5-VL image inputs.") from exc

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": str(Path(image_path).expanduser())},
                    {"type": "text", "text": self.prompt},
                ],
            }
        ]

        text = self.processor.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        image_inputs, video_inputs = process_vision_info(messages)
        inputs = self.processor(
            text=[text],
            images=image_inputs,
            videos=video_inputs,
            padding=True,
            return_tensors="pt",
        )

        target_device = getattr(self.model, "device", None)
        if target_device is None:
            try:
                target_device = next(self.model.parameters()).device
            except StopIteration:
                target_device = None
        if target_device is not None:
            inputs = inputs.to(target_device)

        generated_ids = self.model.generate(
            **inputs,
            max_new_tokens=self.max_new_tokens,
        )
        generated_ids_trimmed = [
            output_ids[len(input_ids) :]
            for input_ids, output_ids in zip(inputs.input_ids, generated_ids)
        ]
        output_text = self.processor.batch_decode(
            generated_ids_trimmed,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )
        return output_text[0].strip() if output_text else ""
