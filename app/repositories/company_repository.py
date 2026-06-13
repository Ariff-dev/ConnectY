"""
CompanyRepository — operaciones de base de datos para Company y CompanyContact.
Recibe dicts normalizados desde el scraper y los persiste dentro de un job.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.company import Company
from app.models.company_contact import CompanyContact


class CompanyRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_with_contacts(self, job_id: UUID, data: dict) -> Company:
        """
        Crea una Company con sus contactos en una sola transacción.
        'data' debe tener la forma de CompanyCreate.
        """
        contacts_data = data.pop("contacts", [])

        company = Company(job_id=job_id, **data)
        self.db.add(company)
        await self.db.flush()  # genera el UUID del company antes de usarlo en los contactos

        for contact_data in contacts_data:
            contact = CompanyContact(company_id=company.id, **contact_data)
            self.db.add(contact)

        await self.db.commit()
        await self.db.refresh(company)
        return company

    async def get_by_job(self, job_id: UUID) -> list[Company]:
        """Retorna todos los prospectos de un job, incluyendo sus contactos."""
        result = await self.db.execute(
            select(Company)
            .where(Company.job_id == job_id)
            .options(selectinload(Company.contacts))
            .order_by(Company.scraped_at.desc())
        )
        return list(result.scalars().all())
