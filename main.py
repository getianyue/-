import argparse

from configs.model_config import BASE_MODEL, LORA_MODEL
from services.qwen_meter_service import QwenMeterService
from utils.image_io import ensure_output_dir, validate_input_image
from utils.text_parser import parse_temperature
from utils.visualization import draw_result_on_image


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Qwen2.5-VL thermometer image reader")
    parser.add_argument("--image", required=True, help="Input thermometer image path")
    parser.add_argument("--output", required=True, help="Output image path")
    parser.add_argument("--base_model", default=BASE_MODEL, help="Base Qwen2.5-VL model path")
    parser.add_argument("--lora_model", default=LORA_MODEL, help="LoRA fine-tuned model path")

    dry_run_group = parser.add_mutually_exclusive_group()
    dry_run_group.add_argument(
        "--dry_run",
        action="store_true",
        default=True,
        help="Run without loading model. This is the default.",
    )
    dry_run_group.add_argument(
        "--no_dry_run",
        dest="dry_run",
        action="store_false",
        help="Load model and run real inference.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    image_path = validate_input_image(args.image)
    output_path = ensure_output_dir(args.output)

    if args.dry_run:
        raw_text = "36.5℃"
    else:
        service = QwenMeterService(
            base_model=args.base_model,
            lora_model=args.lora_model,
            device_map="auto",
        )
        raw_text = service.predict(str(image_path))

    result = parse_temperature(raw_text)
    draw_result_on_image(str(image_path), str(output_path), result)
    print(f"Saved result image to: {output_path}")


if __name__ == "__main__":
    main()
