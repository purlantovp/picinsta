from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    comfyui_url: str = "http://comfyui:8187"
    database_url: str = "sqlite+aiosqlite:///./sessions/picinsta.db"
    allowed_origins: list[str] = ["http://localhost:3000"]
    auth_username: str = "admin"
    auth_password: str = "changeme"
    jwt_secret: str = "change-me-in-production"

    class Config:
        env_file = ".env"


settings = Settings()

_db_url = settings.database_url
if _db_url.startswith("sqlite://") and not _db_url.startswith("sqlite+aiosqlite://"):
    _db_url = "sqlite+aiosqlite://" + _db_url[len("sqlite://"):]

engine = create_async_engine(_db_url, echo=False)

AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
