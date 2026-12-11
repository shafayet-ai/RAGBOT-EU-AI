from fastapi import APIRouter

from .endpoints import (
    academic,
    admin,
    admission,
    auth,
    campus,
    documents,
    productivity,
    tools,
    tuition,
)

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(admin.router)
router.include_router(tuition.router)
router.include_router(academic.router)
router.include_router(admission.router)
router.include_router(documents.router)
router.include_router(tools.router)
router.include_router(campus.router)
router.include_router(productivity.router)
