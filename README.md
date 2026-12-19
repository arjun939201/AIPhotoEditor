# PixelCraft AI — Autonomous Photo Editing & Auto-Collage Agent

Full-stack, lightweight FastAPI + HTML5 Studio agent for autonomous photo cleansing, skin/noise smoothing, CLAHE-style tonal enhancement, smart subject isolation, edge-preserving artistic filters, and multi-layout auto-collage generation.

Built to run cleanly on Render's Free Tier (512 MB RAM) using pure NumPy + Pillow computer-vision pipelines with optional Groq/OpenAI-compatible natural-language command orchestration.

## Project Structure
```text
├── app/
│   ├── main.py                    # FastAPI entrypoint & static files
│   ├── core/
│   │   └── config.py              # Pydantic settings
│   ├── models/
│   │   └── schemas.py             # Strict ActionPlan & EditResponse schemas
│   ├── services/
│   │   ├── vision_service.py      # Cleansing, denoise, auto-tone, bg-cutout, collage engine
│   │   └── planner_service.py     # Natural-language AI planner + deterministic NLP parser
│   └── api/
│       └── routes.py              # /api/agent/edit, /api/collage, /api/download, /health
├── static/
│   ├── index.html                 # Dark-Glass Photo Studio Workspace
│   ├── css/style.css              # Modern Creator UI styling
│   └── js/app.js                  # Before/After comparison slider, batch uploader, studio state
├── render.yaml                    # One-click Render Web Service Blueprint
└── requirements.txt
```

## Deploy on Render (Web Service)
1. Push extracted files to a GitHub repository.
2. On Render: **New + → Web Service** (or **Blueprint** via `render.yaml`).
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
