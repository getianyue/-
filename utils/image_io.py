from pathlib import Path


SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def validate_input_image(image_path: str) -> Path:
    path = Path(image_path).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"Input image does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Input image path is not a file: {path}")
    if path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_IMAGE_EXTENSIONS))
        raise ValueError(f"Unsupported image format '{path.suffix}'. Supported formats: {supported}")
    return path


def ensure_output_dir(output_path: str) -> Path:
    path = Path(output_path).expanduser()
    if path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_IMAGE_EXTENSIONS))
        raise ValueError(f"Unsupported output image format '{path.suffix}'. Supported formats: {supported}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
