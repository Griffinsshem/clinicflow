"""The tenant boundary. Every other record hangs off a clinic."""

from sqlalchemy import Boolean, Index, String, false, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class Clinic(BaseModel):
    __tablename__ = "clinics"

    name: Mapped[str] = mapped_column(String(120), nullable=False)

    # A throwaway clinic behind "Explore the demo". Deleted, with
    # everything in it, once nobody can open it any more (see
    # demo_service.delete_expired_demo_clinics). Real clinics are never
    # touched by that clean-up.
    is_demo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    __table_args__ = (
        # The clean-up looks up old demo clinics by age.
        Index(
            "ix_clinics_demo_created_at",
            "created_at",
            postgresql_where=text("is_demo"),
        ),
    )

    users: Mapped[list["User"]] = relationship(
        back_populates="clinic", cascade="all, delete-orphan", passive_deletes=True
    )
    patients: Mapped[list["Patient"]] = relationship(
        back_populates="clinic", cascade="all, delete-orphan", passive_deletes=True
    )

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name}
