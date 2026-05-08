from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from restauro_api.routers import (
    auth,
    bom,
    calendar,
    health,
    inventory,
    menu,
    payments,
    pos,
    procurement,
    public_menu,
    receiving,
    restaurants,
    shifts,
    websocket,
)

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
app.include_router(calendar.router)
app.include_router(procurement.router)
app.include_router(receiving.router)
app.include_router(inventory.router)
app.include_router(pos.router)
app.include_router(payments.router)
app.include_router(shifts.router)
app.include_router(restaurants.router)
app.include_router(websocket.router)
app.include_router(public_menu.router)
