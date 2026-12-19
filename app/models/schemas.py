from typing import List, Optional
from pydantic import BaseModel, Field


class EditActionPlan(BaseModel):
    prompt_summary: str
    auto_cleanse: bool = False
    cleanse_strength: float = Field(default=0.55, ge=0.0, le=1.0)
    auto_tone_hdr: bool = False
    sharpen_details: bool = False
    remove_backdrop: bool = False
    backdrop_mode: str = "transparent"  # transparent | studio_white | gradient_indigo
    color_grade: str = "natural"        # natural | warm_cinema | moody_teal | bw_noir
    resize_preset: str = "original"     # original | ig_square | ig_portrait | youtube_thumb
    applied_steps: List[str] = []
