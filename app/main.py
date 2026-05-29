from fastapi import FastAPI, HTTPException
from fastapi.concurrency import asynccontextmanager
from mongoengine import connect
from mongoengine.connection import get_connection

from app.auth.router import router as auth_router
from app.cache import cache_service
from app.config import MONGO_URI
from app.queue.rabbitmq import rabbit_service
from app.router import profile_router
from app.router import router as users_router
from app.storage.router import router as files_router

tags_metadata = [
    {
        "name": "Auth",
        "description": "Операции аутентификации. Включает классический логин (JWT) и OAuth2 (Яндекс). Управление сессиями.",
    },
    {
        "name": "Profile",
        "description": "Управление профилем текущего авторизованного пользователя.",
    },
    {
        "name": "Users",
        "description": "CRUD-операции над пользователями. Включает распределенную блокировку при создании.",
    },
    {
        "name": "Files",
        "description": "Взаимодействие с S3-совместимым хранилищем (MinIO). Загрузка, скачивание (стриминг) и удаление.",
    },
    {
        "name": "Health",
        "description": "Диагностические пробы для оркестратора (Kubernetes).",
    },
    {
        "name": "System",
        "description": "Базовые системные эндпоинты.",
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    connect(host=MONGO_URI)
    await rabbit_service.connect()
    await rabbit_service.start_consuming()
    yield
    await rabbit_service.disconnect()


app = FastAPI(
    title="CoreAPI Platform",
    description=(
        "🚀 **CoreAPI** — это масштабируемый backend для управления пользователями и медиафайлами.\n\n"
        "### Основные возможности:\n"
        "* **Аутентификация:** Access/Refresh токены (хранение сессий в БД), Яндекс OAuth.\n"
        "* **Хранилище:** Интеграция с MinIO для потоковой передачи файлов.\n"
        "* **Очереди:** Асинхронная отправка почты через RabbitMQ.\n"
        "* **Cloud-Native:** Полная совместимость с Kubernetes (probes, graceful shutdown)."
    ),
    version="1.0.0",
    openapi_tags=tags_metadata,
    contact={
        "name": "CoreAPI DevOps Team",
        "url": "https://github.com/your-org/core-api",
        "email": "devops@example.com",
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT",
    },
    lifespan=lifespan,
)


@app.get(
    "/health/live",
    tags=["Health"],
    summary="Проверка жизнеспособности (Liveness Probe)",
    description="Возвращает 200 OK. Используется Kubernetes для проверки того, что процесс не завис (deadlock).",
)
def health_live():
    return {"status": "alive"}


@app.get(
    "/health/ready",
    tags=["Health"],
    summary="Проверка готовности (Readiness Probe)",
    description="Проверяет доступность критических зависимостей (MongoDB, Redis). Если сервисы недоступны, возвращает 503 Service Unavailable, и Kubernetes временно отключает трафик на этот Pod.",
)
def health_ready():
    try:
        cache_service.client.ping()
        get_connection().admin.command("ping")
        return {"status": "ready"}
    except Exception as e:
        print(f"Readiness check failed: {e}")
        raise HTTPException(status_code=503, detail="Dependencies not ready")


@app.get(
    "/",
    tags=["System"],
    summary="Корневой эндпоинт",
    description="Показывает основную информацию о работающем API.",
)
def root_info():
    return {"service": "CoreAPI Platform", "version": "1.0.0", "docs": "/docs"}


app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(users_router)
app.include_router(files_router)
