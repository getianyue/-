from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from temp_reader.schemas import DeviceType
from temp_reader.service import TemperatureReadingService
from temp_reader.visualization import render_reading_label


def analyze_video_samples(
    video_path: Path,
    sample_count: int,
    device_type: DeviceType,
    output_dir: Path,
) -> dict[str, object]:
    frame_dir = output_dir / "frames"
    result_dir = output_dir / "results"
    frame_dir.mkdir(parents=True, exist_ok=True)
    result_dir.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    indices = _sample_indices(frame_count, sample_count)
    service = TemperatureReadingService()
    results: list[dict[str, object]] = []

    for index in indices:
        capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = capture.read()
        if not ok:
            results.append(
                {
                    "frame_index": index,
                    "time_seconds": round(index / fps, 3) if fps else None,
                    "status": "failed",
                    "error": "failed to read frame",
                }
            )
            continue

        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        frame_path = frame_dir / f"frame_{index:06d}.jpg"
        image.save(frame_path, quality=95)

        result = service.read_temperature(frame_path.read_bytes(), device_type)
        item: dict[str, object] = {
            "frame_index": index,
            "time_seconds": round(index / fps, 3) if fps else None,
            "frame_image": str(frame_path),
            "status": result.get("status"),
            "reading": result.get("reading"),
            "unit": result.get("unit"),
            "device_type": result.get("device_type"),
            "confidence": result.get("confidence"),
            "roi_box": result.get("roi_box"),
            "raw_model_text": result.get("raw_model_text"),
            "error": result.get("error"),
            "result_image": None,
        }
        if result.get("status") == "ok" and result.get("reading") is not None:
            labeled = render_reading_label(
                image,
                float(result["reading"]),
                str(result.get("unit") or "\u00b0C"),
            )
            result_path = result_dir / f"frame_{index:06d}_result.jpg"
            labeled.save(result_path, quality=95)
            item["result_image"] = str(result_path)
        results.append(item)

    capture.release()
    success_count = sum(1 for item in results if item.get("status") == "ok")
    summary: dict[str, object] = {
        "video": str(video_path),
        "frame_count": frame_count,
        "fps": fps,
        "duration_seconds": round(frame_count / fps, 3) if fps else None,
        "sample_count": len(results),
        "success_count": success_count,
        "success_rate": success_count / len(results) if results else 0,
        "results": results,
    }
    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _sample_indices(frame_count: int, sample_count: int) -> list[int]:
    if frame_count <= 0:
        return []
    sample_count = min(sample_count, frame_count)
    if sample_count == 1:
        return [0]
    return sorted({round(i * (frame_count - 1) / (sample_count - 1)) for i in range(sample_count)})


def main() -> None:
    parser = argparse.ArgumentParser(description="Sample video frames and read temperatures with Qwen VLM.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument(
        "--device-type",
        choices=[item.value for item in DeviceType],
        default=DeviceType.AUTO.value,
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "qwen_output_mp4")
    args = parser.parse_args()

    summary = analyze_video_samples(
        args.video,
        max(1, args.samples),
        DeviceType(args.device_type),
        args.output_dir,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
