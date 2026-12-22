import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ..db import get_db, SessionLocal
from ..models import Restaurant, Preview, Order
from ..schemas import PlaceOrderIn, OrderOut
from ..deps import get_current_user, get_profile
from ..guardrails import compute_eta
from .cart import _get_or_create_open_cart, _cart_view, cart_hash

router = APIRouter(prefix="/api/orders", tags=["orders"])
STATES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

def _advance_status(order: Order) -> None:
    elapsed = (datetime.utcnow() - order.placed_at).total_seconds()
    schedule = [0, 10, 25, 45, 70]
    idx = 0
    for i, t in enumerate(schedule):
        if elapsed >= t:
            idx = i
    new_status = STATES[idx]
    if new_status != order.status:
        order.timeline = list(order.timeline or []) + [
            {"status": new_status, "at": datetime.utcnow().isoformat()}]
        order.status = new_status

@router.post("/place", response_model=OrderOut)
def place_order(body: PlaceOrderIn, db: Session = Depends(get_db),
                user=Depends(get_current_user), profile=Depends(get_profile)):
    p = db.get(Preview, body.confirmation_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "invalid confirmation id")
    if p.expires_at < datetime.utcnow():
        raise HTTPException(410, "confirmation expired")
    if p.consumed_at is not None:
        raise HTTPException(409, "confirmation already used")
    if p.requires_confirmation and not body.acknowledge_high_value:
        raise HTTPException(402, "high value order requires acknowledgement")
    c = _get_or_create_open_cart(db, user.id)
    view = _cart_view(db, c)
    if cart_hash(view) != p.cart_hash:
        raise HTTPException(409, "cart changed since preview - re-preview required")
    r = db.get(Restaurant, c.restaurant_id)
    if not r or r.is_closed:
        raise HTTPException(409, "restaurant is closed")
    p.consumed_at = datetime.utcnow()
    c.status = "checked_out"
    eta = compute_eta(r, profile)
    order = Order(user_id=user.id, restaurant_id=r.id, preview_id=p.id,
                  status="PLACED", total=p.total,
                  items_snapshot=[i.model_dump() for i in view.items],
                  timeline=[{"status": "PLACED", "at": datetime.utcnow().isoformat()}],
                  eta_minutes=eta)
    db.add(order); db.commit(); db.refresh(order)
    return OrderOut(order_id=order.id, status=order.status, total=order.total,
                    restaurant_id=order.restaurant_id, eta_minutes=order.eta_minutes)

@router.get("/{oid}", response_model=OrderOut)
def track_order(oid: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "order not found")
    _advance_status(o); db.commit()
    return OrderOut(order_id=o.id, status=o.status, total=o.total,
                    restaurant_id=o.restaurant_id, eta_minutes=o.eta_minutes)

@router.post("/{oid}/cancel")
def cancel_order(oid: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "order not found")
    _advance_status(o)
    if o.status in ("OUT_FOR_DELIVERY", "DELIVERED"):
        raise HTTPException(409, f"cannot cancel in state {o.status}")
    o.status = "CANCELLED"
    o.timeline = list(o.timeline or []) + [
        {"status": "CANCELLED", "at": datetime.utcnow().isoformat()}]
    db.commit()
    return {"ok": True}

@router.get("/{oid}/stream")
async def stream_order(oid: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    o = db.get(Order, oid)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "order not found")

    async def gen():
        last = None
        for _ in range(45):
            sdb = SessionLocal()
            try:
                oo = sdb.get(Order, oid)
                _advance_status(oo)
                sdb.commit()
                if oo.status != last:
                    last = oo.status
                    payload = '{"status": "%s", "eta_minutes": %d}' % (oo.status, oo.eta_minutes)
                    yield f"data: {payload}\n\n"
                if oo.status in ("DELIVERED", "CANCELLED"):
                    break
            finally:
                sdb.close()
            await asyncio.sleep(2)
    return StreamingResponse(gen(), media_type="text/event-stream")
