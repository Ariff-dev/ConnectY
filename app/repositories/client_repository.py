from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client


class ClientRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, data: dict) -> Client:
        client = Client(**data)
        self.db.add(client)
        await self.db.commit()
        await self.db.refresh(client)
        return client

    async def get_all(self) -> list[Client]:
        result = await self.db.execute(select(Client).order_by(Client.created_at.desc()))
        return list(result.scalars().all())
