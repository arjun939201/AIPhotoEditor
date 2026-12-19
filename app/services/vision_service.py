import io
import math
from typing import List, Tuple
import numpy as np
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageDraw
from app.models.schemas import EditActionPlan


def _box_blur_np(arr: np.ndarray, radius: int) -> np.ndarray:
    """Fast separable box blur using cumulative sums in pure NumPy."""
    if radius <= 0:
        return arr
    k = 2 * radius + 1
    pad_h = np.pad(arr, ((radius, radius), (0, 0), (0, 0)), mode="edge")
    csum_h = np.cumsum(pad_h, axis=0, dtype=np.float64)
    blur_h = (csum_h[k:] - csum_h[:-k]) / k if csum_h.shape[0] > k else arr

    # Fix exact slice alignment
    csum_h = np.vstack([np.zeros((1, arr.shape[1], arr.shape[2])), np.cumsum(pad_h, axis=0, dtype=np.float64)])
    blur_h = (csum_h[k:] - csum_h[:-k]) / k

    pad_w = np.pad(blur_h, ((0, 0), (radius, radius), (0, 0)), mode="edge")
    csum_w = np.hstack([np.zeros((arr.shape[0], 1, arr.shape[2])), np.cumsum(pad_w, axis=1, dtype=np.float64)])
    blur_hw = (csum_w[:, k:] - csum_w[:, :-k]) / k
    return blur_hw.astype(np.float32)


def edge_preserving_cleanse(img: Image.Image, strength: float = 0.6) -> Image.Image:
    """
    Frequency-separation skin/surface cleansing & sensor denoise:
    Smooths low-contrast blemishes & grain while locking high-contrast edges (eyes, hair, text).
    """
    rgb = img.convert("RGB")
    arr = np.asarray(rgb, dtype=np.float32)
    radius = max(2, int(round(3 + strength * 5)))
    smooth = _box_blur_np(arr, radius)

    diff = np.abs(arr - smooth).mean(axis=2, keepdims=True)
    edge_threshold = 14.0 + strength * 18.0
    # Weight = 1.0 in flat/blemish areas, drops to 0.0 near sharp edges
    blend_mask = np.clip(1.0 - (diff / edge_threshold) ** 1.6, 0.0, 1.0) * (0.45 + 0.45 * strength)
    cleaned = arr * (1.0 - blend_mask) + smooth * blend_mask
    out = Image.fromarray(np.clip(cleaned, 0, 255).astype(np.uint8), mode="RGB")
    # Subtle micro-detail restoration
    out = out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=35, threshold=4))
    return out


def auto_tone_and_hdr(img: Image.Image) -> Image.Image:
    """Auto white-balance percentile stretch + local contrast punch."""
    rgb = img.convert("RGB")
    balanced = ImageOps.autocontrast(rgb, cutoff=1)
    balanced = ImageEnhance.Color(balanced).enhance(1.12)
    balanced = ImageEnhance.Contrast(balanced).enhance(1.08)
    return balanced


def smart_subject_isolation(img: Image.Image, mode: str = "transparent") -> Image.Image:
    """
    Border-sampled GrabCut-style color/luminance saliency segmentation.
    Estimates background distribution from outer frame borders and isolates foreground subject.
    """
    rgb = img.convert("RGB")
    w, h = rgb.size
    arr = np.asarray(rgb, dtype=np.float32)

    border = max(6, int(min(w, h) * 0.06))
    top = arr[:border, :, :].reshape(-1, 3)
    bottom = arr[-border:, :, :].reshape(-1, 3)
    left = arr[:, :border, :].reshape(-1, 3)
    right = arr[:, -border:, :].reshape(-1, 3)
    border_pixels = np.vstack([top, bottom, left, right])

    bg_median = np.median(border_pixels, axis=0)
    bg_std = np.std(border_pixels, axis=0) + 18.0

    # Normalized color distance from background + center spatial prior
    dist = np.linalg.norm((arr - bg_median) / bg_std, axis=2)

    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx - w / 2.0) / (w / 2.0)
    ny = (yy - h / 2.0) / (h / 2.0)
    center_prior = np.exp(-(nx ** 2 + ny ** 2) * 0.85)

    saliency = dist * (0.65 + 0.55 * center_prior)
    thresh = np.percentile(saliency, 38)
    alpha_f = np.clip((saliency - thresh * 0.72) / max(thresh * 0.55, 0.25), 0.0, 1.0)

    alpha_img = Image.fromarray((alpha_f * 255).astype(np.uint8), mode="L")
    alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=1.5))

    if mode == "transparent":
        rgba = rgb.convert("RGBA")
        rgba.putalpha(alpha_img)
        return rgba
    elif mode == "studio_white":
        bg = Image.new("RGB", (w, h), (248, 250, 252))
        return Image.composite(rgb, bg, alpha_img)
    else:  # gradient_indigo
        grad = np.zeros((h, w, 3), dtype=np.uint8)
        for y in range(h):
            t = y / max(h - 1, 1)
            grad[y, :, 0] = int(15 + t * 35)
            grad[y, :, 1] = int(23 + t * 30)
            grad[y, :, 2] = int(42 + t * 88)
        bg = Image.fromarray(grad, mode="RGB")
        return Image.composite(rgb, bg, alpha_img)


def apply_color_grade(img: Image.Image, grade: str) -> Image.Image:
    if grade == "natural":
        return img
    has_alpha = img.mode == "RGBA"
    alpha = img.getchannel("A") if has_alpha else None
    rgb = img.convert("RGB")
    arr = np.asarray(rgb, dtype=np.float32)

    if grade == "warm_cinema":
        arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.08 + 6, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.02 + 2, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.90, 0, 255)
    elif grade == "moody_teal":
        arr[:, :, 0] = np.clip(arr[:, :, 0] * 0.91, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.03 + 3, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 1.10 + 7, 0, 255)
    elif grade == "bw_noir":
        gray = ImageOps.grayscale(rgb)
        gray = ImageEnhance.Contrast(gray).enhance(1.28)
        out = gray.convert("RGB")
        if has_alpha and alpha:
            out = out.convert("RGBA")
            out.putalpha(alpha)
        return out

    out = Image.fromarray(arr.astype(np.uint8), mode="RGB")
    if has_alpha and alpha:
        out = out.convert("RGBA")
        out.putalpha(alpha)
    return out


def apply_resize_preset(img: Image.Image, preset: str) -> Image.Image:
    presets = {
        "ig_square": (1080, 1080),
        "ig_portrait": (1080, 1350),
        "youtube_thumb": (1280, 720),
    }
    if preset not in presets:
        return img
    target_size = presets[preset]
    return ImageOps.fit(img, target_size, method=Image.Resampling.LANCZOS)


def execute_edit_plan(file_bytes: bytes, plan: EditActionPlan) -> Tuple[bytes, str]:
    img = Image.open(io.BytesIO(file_bytes))
    img = ImageOps.exif_transpose(img)

    # Cap max dimension at 1800px to keep latency & Render RAM usage fast
    max_dim = 1800
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    steps = []
    if plan.auto_cleanse:
        img = edge_preserving_cleanse(img, strength=plan.cleanse_strength)
        steps.append(f"Edge-preserving skin & noise cleanse ({int(plan.cleanse_strength * 100)}%)")

    if plan.auto_tone_hdr:
        img = auto_tone_and_hdr(img)
        steps.append("Auto white-balance & tonal HDR enhancement")

    if plan.sharpen_details:
        has_alpha = img.mode == "RGBA"
        alpha = img.getchannel("A") if has_alpha else None
        rgb = img.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.5, percent=70, threshold=3))
        if has_alpha and alpha:
            img = rgb.convert("RGBA")
            img.putalpha(alpha)
        else:
            img = rgb
        steps.append("Adaptive micro-detail sharpening")

    if plan.color_grade != "natural":
        img = apply_color_grade(img, plan.color_grade)
        steps.append(f"Color grade applied: {plan.color_grade}")

    if plan.remove_backdrop:
        img = smart_subject_isolation(img, mode=plan.backdrop_mode)
        steps.append(f"Subject isolation ({plan.backdrop_mode})")

    if plan.resize_preset != "original":
        img = apply_resize_preset(img, plan.resize_preset)
        steps.append(f"Smart aspect crop: {plan.resize_preset}")

    if not steps:
        img = auto_tone_and_hdr(img)
        steps.append("Balanced auto-tone polish")

    plan.applied_steps = steps

    buf = io.BytesIO()
    if img.mode == "RGBA":
        img.save(buf, format="PNG", optimize=True)
        ext = "png"
    else:
        img.convert("RGB").save(buf, format="JPEG", quality=92, optimize=True)
        ext = "jpg"
    return buf.getvalue(), ext


def build_auto_collage(
    image_bytes_list: List[bytes],
    layout: str = "smart_grid",
    canvas_size: Tuple[int, int] = (1400, 1400),
    gap: int = 18,
    bg_hex: str = "#0f172a",
    corner_radius: int = 24,
    auto_enhance_tiles: bool = True,
) -> bytes:
    """
    Autonomous multi-photo collage engine supporting:
    - smart_grid: Adaptive 1 to 9 photo grid
    - hero_split: 1 large feature tile + vertical stack on right
    - polaroid_strip: Horizontal/vertical editorial frame strip
    - magazine_mosaic: Asymmetric editorial tiles
    """
    imgs = []
    for raw in image_bytes_list[:9]:
        im = Image.open(io.BytesIO(raw))
        im = ImageOps.exif_transpose(im).convert("RGB")
        if auto_enhance_tiles:
            im = auto_tone_and_hdr(im)
        imgs.append(im)

    n = len(imgs)
    W, H = canvas_size
    canvas = Image.new("RGB", (W, H), bg_hex)

    boxes: List[Tuple[int, int, int, int]] = []

    if n == 1:
        boxes = [(gap, gap, W - gap, H - gap)]
    elif layout == "hero_split" and n >= 2:
        hero_w = int((W - 3 * gap) * 0.60)
        side_w = W - 3 * gap - hero_w
        boxes.append((gap, gap, gap + hero_w, H - gap))
        side_count = n - 1
        tile_h = (H - (side_count + 1) * gap) // side_count
        for i in range(side_count):
            y0 = gap + i * (tile_h + gap)
            boxes.append((2 * gap + hero_w, y0, W - gap, y0 + tile_h))
    elif layout == "polaroid_strip":
        cols = n
        tile_w = (W - (cols + 1) * gap) // cols
        top_pad = int(H * 0.14)
        bot_pad = int(H * 0.18)
        for i in range(cols):
            x0 = gap + i * (tile_w + gap)
            boxes.append((x0, top_pad, x0 + tile_w, H - bot_pad))
    elif layout == "magazine_mosaic" and n >= 3:
        top_h = int((H - 3 * gap) * 0.56)
        bot_h = H - 3 * gap - top_h
        left_w = int((W - 3 * gap) * 0.55)
        right_w = W - 3 * gap - left_w
        boxes.append((gap, gap, gap + left_w, gap + top_h))
        boxes.append((2 * gap + left_w, gap, W - gap, gap + top_h))
        rem = n - 2
        bw = (W - (rem + 1) * gap) // rem
        for i in range(rem):
            x0 = gap + i * (bw + gap)
            boxes.append((x0, 2 * gap + top_h, x0 + bw, H - gap))
    else:
        # smart_grid
        cols = math.ceil(math.sqrt(n))
        rows = math.ceil(n / cols)
        tile_h = (H - (rows + 1) * gap) // rows
        idx = 0
        for r in range(rows):
            items_in_row = cols if r < rows - 1 else (n - idx)
            tile_w = (W - (items_in_row + 1) * gap) // items_in_row
            for c in range(items_in_row):
                x0 = gap + c * (tile_w + gap)
                y0 = gap + r * (tile_h + gap)
                boxes.append((x0, y0, x0 + tile_w, y0 + tile_h))
                idx += 1

    for im, (x0, y0, x1, y1) in zip(imgs, boxes):
        tw, th = max(10, x1 - x0), max(10, y1 - y0)
        fitted = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS)

        if corner_radius > 0:
            mask = Image.new("L", (tw, th), 0)
            draw = ImageDraw.Draw(mask)
            draw.rounded_rectangle((0, 0, tw, th), radius=corner_radius, fill=255)
            canvas.paste(fitted, (x0, y0), mask)
        else:
            canvas.paste(fitted, (x0, y0))

    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=93, optimize=True)
    return out.getvalue()
