from datetime import date

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class HardwareAsset(Base):
    __tablename__ = "hardware_assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(30))
    brand_model: Mapped[str | None] = mapped_column(String(150))
    serial_or_tag: Mapped[str | None] = mapped_column(String(100))
    acquisition: Mapped[str] = mapped_column(String(15))
    vendor: Mapped[str | None] = mapped_column(String(150))
    assigned_to: Mapped[str | None] = mapped_column(String(150))
    purchase_date: Mapped[date | None]
    rental_start_date: Mapped[date | None]
    rental_return_date: Mapped[date | None]
