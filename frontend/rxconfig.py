import reflex as rx
import os

config = rx.Config(
    app_name="hearu",
    api_url=os.getenv("REFLEX_API_URL", "http://localhost:8001"),
    deploy_url=os.getenv("REFLEX_DEPLOY_URL", "http://localhost:3000"),
    frontend_port=int(os.getenv("REFLEX_FRONTEND_PORT", "3000")),
    backend_port=int(os.getenv("REFLEX_BACKEND_PORT", "8001")),
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
    ]
)
