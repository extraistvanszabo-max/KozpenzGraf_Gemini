"""Fő API router — összes végpont regisztrálása."""

from fastapi import APIRouter

from app.api import entity, graph

api_router = APIRouter()

api_router.include_router(graph.router, prefix="/graph", tags=["graph"])
api_router.include_router(entity.router, prefix="/entity", tags=["entity"])
