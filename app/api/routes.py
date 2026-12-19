import os
import uuid
from typing import List
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from app.core.config import settings
from app.models.schemas import EditActionPlan
from app.services.planner_service import deterministic_intent_planner, llm_intent_planner
from app.services.vision_service import execute_edit_plan, build_auto_collage

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "healthy", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@router.post("/api/agent/edit")
async def autonomous_photo_edit(
    image: UploadFile = File(...),
    prompt: str = Form("Auto cleanse skin, enhance lighting, and sharpen details"),
    auto_cleanse: str = Form("auto"),
    auto_tone_hdr: str = Form("auto"),
    remove_backdrop: str = Form("auto"),
    backdrop_mode: str = Form("transparent"),
    color_grade: str = Form("auto"),
    resize_preset: str = Form("original"),
    api_key: str = Form(""),
    base_url: str = Form(settings.DEFAULT_BASE_URL),
    model: str = Form(settings.DEFAULT_MODEL),
):
    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    effective_key = api_key.strip() or settings.GROQ_API_KEY.strip()
    if effective_key:
        plan = await llm_intent_planner(
            prompt=prompt,
            api_key=effective_key,
            base_url=base_url.strip() or settings.DEFAULT_BASE_URL,
            model=model.strip() or settings.DEFAULT_MODEL,
        )
        planner_mode = "LLM Autonomous Planner"
    else:
        plan = deterministic_intent_planner(prompt)
        planner_mode = "Offline Vision Intent Engine"

    # Explicit UI toggle overrides if user forces ON/OFF
    if auto_cleanse == "on":
        plan.auto_cleanse = True
    elif auto_cleanse == "off":
        plan.auto_cleanse = False

    if auto_tone_hdr == "on":
        plan.auto_tone_hdr = True
    elif auto_tone_hdr == "off":
        plan.auto_tone_hdr = False

    if remove_backdrop == "on":
        plan.remove_backdrop = True
        plan.backdrop_mode = backdrop_mode
    elif remove_backdrop == "off":
        plan.remove_backdrop = False

    if color_grade != "auto":
        plan.color_grade = color_grade

    if resize_preset != "original":
        plan.resize_preset = resize_preset

    out_bytes, ext = execute_edit_plan(raw_bytes, plan)
    filename = f"pixelcraft_edit_{uuid.uuid4().hex[:8]}.{ext}"
    out_path = os.path.join(settings.OUTPUT_DIR, filename)
    with open(out_path, "wb") as f:
        f.write(out_bytes)

    return {
        "planner_mode": planner_mode,
        "image_url": f"/api/download/{filename}",
        "filename": filename,
        "plan": plan.model_dump(),
    }


@router.post("/api/collage")
async def create_auto_collage(
    images: List[UploadFile] = File(...),
    layout: str = Form("smart_grid"),
    aspect: str = Form("square"),
    gap: int = Form(18),
    bg_hex: str = Form("#0f172a"),
    corner_radius: int = Form(24),
    auto_enhance_tiles: bool = Form(True),
):
    if not images:
        raise HTTPException(status_code=400, detail="Please upload 1 to 9 images for the collage.")

    raw_list = []
    for img_file in images[:9]:
        data = await img_file.read()
        if data:
            raw_list.append(data)

    if not raw_list:
        raise HTTPException(status_code=400, detail="No valid image files provided.")

    size_map = {
        "square": (1400, 1400),
        "portrait": (1200, 1500),
        "landscape": (1600, 1000),
    }
    canvas_size = size_map.get(aspect, (1400, 1400))

    collage_bytes = build_auto_collage(
        image_bytes_list=raw_list,
        layout=layout,
        canvas_size=canvas_size,
        gap=max(0, min(60, gap)),
        bg_hex=bg_hex,
        corner_radius=max(0, min(80, corner_radius)),
        auto_enhance_tiles=auto_enhance_tiles,
    )

    filename = f"pixelcraft_collage_{layout}_{uuid.uuid4().hex[:8]}.jpg"
    out_path = os.path.join(settings.OUTPUT_DIR, filename)
    with open(out_path, "wb") as f:
        f.write(collage_bytes)

    return {
        "image_url": f"/api/download/{filename}",
        "filename": filename,
        "tile_count": len(raw_list),
        "layout": layout,
    }


@router.get("/api/download/{filename}")
async def download_output(filename: str):
    safe_name = os.path.basename(filename)
    path = os.path.join(settings.OUTPUT_DIR, safe_name)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Output image not found.")
    media = "image/png" if safe_name.endswith(".png") else "image/jpeg"
    return FileResponse(path, media_type=media, filename=safe_name)
