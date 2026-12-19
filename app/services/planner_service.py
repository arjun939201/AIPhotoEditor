import json
import httpx
from fastapi import HTTPException
from app.models.schemas import EditActionPlan


def deterministic_intent_planner(prompt: str) -> EditActionPlan:
    """Offline natural-language intent parser that maps user instructions to CV operations."""
    p = prompt.lower()
    plan = EditActionPlan(prompt_summary=prompt.strip() or "Auto studio enhancement")

    if any(k in p for k in ["cleanse", "clean", "smooth", "skin", "blemish", "acne", "denoise", "grain", "retouch"]):
        plan.auto_cleanse = True
        plan.cleanse_strength = 0.78 if "strong" in p or "heavy" in p else 0.58

    if any(k in p for k in ["enhance", "hdr", "bright", "tone", "light", "vivid", "contrast", "fix", "auto"]):
        plan.auto_tone_hdr = True

    if any(k in p for k in ["sharp", "crisp", "detail", "hd", "clarity"]):
        plan.sharpen_details = True

    if any(k in p for k in ["background", "backdrop", "cutout", "transparent", "remove bg", "isolate", "white bg"]):
        plan.remove_backdrop = True
        if "white" in p or "passport" in p or "linkedin" in p:
            plan.backdrop_mode = "studio_white"
        elif "gradient" in p or "studio" in p:
            plan.backdrop_mode = "gradient_indigo"
        else:
            plan.backdrop_mode = "transparent"

    if any(k in p for k in ["warm", "golden", "sunset", "cinema"]):
        plan.color_grade = "warm_cinema"
    elif any(k in p for k in ["teal", "moody", "cyber", "cool"]):
        plan.color_grade = "moody_teal"
    elif any(k in p for k in ["black and white", "b&w", "bw", "noir", "monochrome"]):
        plan.color_grade = "bw_noir"

    if any(k in p for k in ["square", "instagram post", "1:1"]):
        plan.resize_preset = "ig_square"
    elif any(k in p for k in ["portrait", "story", "4:5"]):
        plan.resize_preset = "ig_portrait"
    elif any(k in p for k in ["youtube", "thumbnail", "16:9", "banner"]):
        plan.resize_preset = "youtube_thumb"

    if not any([plan.auto_cleanse, plan.auto_tone_hdr, plan.sharpen_details, plan.remove_backdrop, plan.color_grade != "natural"]):
        plan.auto_cleanse = True
        plan.auto_tone_hdr = True
        plan.sharpen_details = True

    return plan


async def llm_intent_planner(
    prompt: str,
    api_key: str,
    base_url: str,
    model: str,
) -> EditActionPlan:
    system_prompt = (
        "You are PixelCraft AI, an autonomous photo editing planner agent. "
        "Translate the user's natural language photo editing request into a strict JSON EditActionPlan.\n"
        "Fields:\n"
        "- prompt_summary: short description\n"
        "- auto_cleanse: bool (skin smoothing, blemish removal, sensor denoise)\n"
        "- cleanse_strength: float 0.0 to 1.0\n"
        "- auto_tone_hdr: bool (auto white-balance, exposure, color pop)\n"
        "- sharpen_details: bool\n"
        "- remove_backdrop: bool (subject cutout / background replacement)\n"
        "- backdrop_mode: 'transparent' | 'studio_white' | 'gradient_indigo'\n"
        "- color_grade: 'natural' | 'warm_cinema' | 'moody_teal' | 'bw_noir'\n"
        "- resize_preset: 'original' | 'ig_square' | 'ig_portrait' | 'youtube_thumb'\n"
        "Return ONLY valid JSON."
    )

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload)
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"LLM Planner Error ({resp.status_code}): {resp.text[:250]}")
        parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
        return EditActionPlan(**parsed)
