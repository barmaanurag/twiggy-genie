from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .db import Base, engine, SessionLocal
from .routes import auth, eval_token, profile, catalog, cart, orders
from .seed import seed

app = FastAPI(title="Twiggy Commerce API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        from .models import Restaurant
        if not db.query(Restaurant).first():
            print("Seeding database from dataset...")
            print(seed(db))
    finally:
        db.close()

app.include_router(auth.router)
app.include_router(eval_token.router)
app.include_router(profile.router)
app.include_router(catalog.router)
app.include_router(cart.router)
app.include_router(orders.router)

@app.get("/health")
def health():
    return {"ok": True}
