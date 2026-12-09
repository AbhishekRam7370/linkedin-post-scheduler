from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
def health():
    return {"status": "ok"}

# TODO: Add GET /, /home, /about, /contact-us, /enquiry, /privacy-policy, /terms here in Milestone 2
