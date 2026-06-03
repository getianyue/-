from __future__ import annotations

from fastapi import FastAPI, File, Form, UploadFile

from .schemas import DeviceType
from .service import TemperatureReadingService

app = FastAPI(title="Temperature Gun Reading API", version="0.1.0")
service = TemperatureReadingService()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/readings/temperature")
async def read_temperature(
    file: UploadFile = File(...),
    device_type: DeviceType = Form(DeviceType.AUTO),
) -> dict[str, object]:
    image_bytes = await file.read()
    return service.read_temperature(image_bytes, device_type)
