import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ....core.database import get_db
from ....core.security import get_current_user
from ....models import SupportTicket, UniversityNotice, User

router = APIRouter(prefix="/campus", tags=["campus-services"])

VERIFIED_CAMPUS_LOCATIONS = [
    {
        "name": "Eastern University Permanent Campus",
        "category": "Campus",
        "location": "Road 6, Block B, Ashulia Model Town, Savar, Dhaka-1345, Bangladesh",
        "details": "Main campus housing academic faculties, laboratories, library, and administrative offices.",
        "source_url": "https://www.easternuni.edu.bd/about",
    },
    {
        "name": "Admission Office",
        "category": "Administration",
        "location": "Eastern University Campus, Ashulia Model Town, Savar, Dhaka-1345",
        "details": "Handles undergraduate/graduate applications, admission test schedules, document verification, and fee inquiries.",
        "source_url": "https://www.easternuni.edu.bd/admission/contact",
    },
    {
        "name": "Department of Computer Science and Engineering (CSE)",
        "category": "Department",
        "location": "Faculty of Engineering & Technology, EU Permanent Campus, Ashulia",
        "details": "B.Sc. in CSE program office, computing labs, and faculty rooms.",
        "source_url": "https://www.easternuni.edu.bd/department-of-cse",
    },
    {
        "name": "Career Services & International Office (CSIO)",
        "category": "Student Services",
        "location": "EU Permanent Campus, Ashulia Model Town, Savar, Dhaka",
        "details": "Career counseling, internship placement support, workshops, and international student services.",
        "source_url": "https://www.easternuni.edu.bd/career-services",
    },
    {
        "name": "Office of Student Affairs (OSA), Hostels & Transport",
        "category": "Student Services",
        "location": "EU Permanent Campus, Ashulia Model Town, Savar, Dhaka",
        "details": "Student clubs, co-curricular activities, campus bus routes, medical services, and hostel guidance.",
        "source_url": "https://www.easternuni.edu.bd/student-affairs",
    },
]


class CreateTicketRequest(BaseModel):
    category: Literal[
        "admission",
        "academic_advising",
        "tuition_accounts",
        "it_portal",
        "exam_records",
        "student_services",
        "other",
    ] = "academic_advising"
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=4000)


@router.get("/notices")
async def list_notices(
    session: Annotated[AsyncSession, Depends(get_db)],
    category: Annotated[str | None, Query()] = None,
) -> dict:
    stmt = select(UniversityNotice).order_by(UniversityNotice.created_at.desc())
    if category:
        stmt = stmt.where(UniversityNotice.category == category)
    rows = (await session.scalars(stmt.limit(50))).all()
    return {
        "notices": [
            {
                "id": str(n.id),
                "title": n.title,
                "category": n.category,
                "body": n.body,
                "published_date": n.published_date,
                "event_date": n.event_date,
                "source_url": n.source_url,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
        "official_links": [
            {"title": "EU Main Website", "url": "https://www.easternuni.edu.bd/"},
            {"title": "CSE Department Notices", "url": "https://www.easternuni.edu.bd/department-of-cse/notices"},
            {"title": "EU Upcoming Events", "url": "https://www.easternuni.edu.bd/department-of-cse/upcoming-events"},
        ],
        "note": "Only verified administrator-published notices and calendar dates are displayed here. Dates are never fabricated.",
    }


@router.get("/locations")
async def get_campus_locations() -> dict:
    return {
        "campus_address": "Road 6, Block B, Ashulia Model Town, Savar, Dhaka-1345, Bangladesh",
        "locations": VERIFIED_CAMPUS_LOCATIONS,
    }


@router.get("/tickets")
async def list_my_tickets(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    rows = (
        await session.scalars(
            select(SupportTicket)
            .where(SupportTicket.user_id == current_user.id)
            .order_by(SupportTicket.created_at.desc())
        )
    ).all()
    return {
        "tickets": [
            {
                "id": str(t.id),
                "ticket_code": t.ticket_code,
                "category": t.category,
                "subject": t.subject,
                "description": t.description,
                "status": t.status,
                "admin_response": t.admin_response,
                "created_at": t.created_at.isoformat(),
                "updated_at": t.updated_at.isoformat(),
            }
            for t in rows
        ]
    }


@router.post("/tickets", status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: CreateTicketRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    ticket_code = f"EU-TKT-{secrets.token_hex(3).upper()}"
    ticket = SupportTicket(
        ticket_code=ticket_code,
        user_id=current_user.id,
        category=payload.category,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        status="open",
    )
    session.add(ticket)
    await session.commit()
    await session.refresh(ticket)
    return {
        "id": str(ticket.id),
        "ticket_code": ticket.ticket_code,
        "category": ticket.category,
        "subject": ticket.subject,
        "description": ticket.description,
        "status": ticket.status,
        "admin_response": ticket.admin_response,
        "created_at": ticket.created_at.isoformat(),
        "office_contact": "For urgent issues, contact the Eastern University Admission / Registrar Office at https://www.easternuni.edu.bd/contact-us.",
    }
