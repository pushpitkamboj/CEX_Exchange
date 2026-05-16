from fastapi import APIRouter, Depends, Path, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.security import require_auth
from app.engine import (
    create_order, 
    Order,
    SIDE, 
    SYMBOLS, 
    get_symbol_depth, 
    get_current_user_balance, 
    get_order,
    delete_order
    )
from pydantic import BaseModel, Field
router = APIRouter(tags=["exchange"])

class OrderRequest(BaseModel):
  type: str
  side: SIDE
  symbol: SYMBOLS
  price: float = Field(gt=0)
  qty: int = Field(gt=0)

@router.post("/order")
def create_order_route(
    payload: OrderRequest,
    user_id: str = Depends(require_auth)
):
    order= Order(
        user_id=user_id,
        type=payload.type,
        side=payload.side,
        symbol=payload.symbol,
        price=payload.price,
        qty=payload.qty
    )
    engine_response = create_order(order)
    return engine_response

@router.get("/depth/{symbol}")
async def get_depth(
    symbol: str = Path(),
    user_id: str = Depends(require_auth),
):
    engine_response = get_symbol_depth(symbol)
    return engine_response


@router.get("/balance")
async def get_balance(user_id: str = Depends(require_auth)):
    engine_response = get_current_user_balance(user_id)
    return engine_response

@router.get("/order/{order_id}")
async def get_order_details(
    order_id: str = Path(min_length=1),
    user_id: str = Depends(require_auth),
):
    engine_response = get_order(order_id)
    return engine_response


@router.delete("/order/{order_id}")
async def cancel_order(
    order_id: str = Path(min_length=1),
    user_id: str = Depends(require_auth),
):
    engine_response = delete_order(order_id, user_id)
    return engine_response