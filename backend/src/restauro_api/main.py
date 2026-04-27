from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from restauro_api.routers import auth, bom, health, menu, public_menu

app = FastAPI(
    title="Restauro API",
    version="0.1.0",
    description="Backend API for the Restauro restaurant management platform.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tightened per-environment in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(menu.router)
app.include_router(bom.router)
app.include_router(public_menu.router)
