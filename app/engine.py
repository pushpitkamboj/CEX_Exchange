from pydantic import BaseModel, Field, model_validator
from typing import Literal
from uuid import uuid4
import heapq
import time

SIDE = Literal["buy", "sell"]
ORDER_STATUS = Literal["open", "partially_filled", "filled", "cancelled"]
SYMBOLS = Literal["USD", "Solana", "Oil", "Gas"]
TYPE = Literal["limit", "market"]

class Order(BaseModel):
  user_id: str
  type: TYPE
  side: SIDE
  symbol: SYMBOLS
  price: int = Field(gt=0)
  qty: int = Field(gt=0)

class TradeDetails(BaseModel):
  fill_id: str
  symbol: SYMBOLS
  buy_order_id: str
  sell_order_id: str
  price: int = Field(gt=0)
  qty: int = Field(gt=0)
  
class OrderRecord(Order):
  order_status: ORDER_STATUS
  fills: list[TradeDetails] = Field(default_factory=list)
  created_at: float

class PriceLevel(BaseModel):
  price: int
  qty: int

class OrderBook(BaseModel):
  symbol: str
  buy: list[PriceLevel] | None = None #buy
  sell: list[PriceLevel] | None = None #sell
  
  @model_validator(mode="after")
  def validate_exactly_one_side(self):
    if (self.buy is None and self.sell is None) or (self.buy and self.sell):
      raise ValueError("Exactly one of bids or asks must be provided")
    return self

class AssetBalance(BaseModel):
  available: int = 0
  locked: int = 0

order_by_id: dict[str, OrderRecord] = {}
balance_by_user: dict[str, dict[str, AssetBalance]] = {} #eg 1234: {user1: {USDC: (available:100, lock:100)} }
# order_book_by_symbol: dict[str, OrderBook] = {}

class Balance(BaseModel):
  symbol: SYMBOLS
  available: int = Field(gt=0)
  locked: int = Field(gt=0)

heaps: dict[str, dict[str, any]] = {} # a nested dictionary, order_symbol and then for each order symbol min and max heap

def update_balance_before_place_order(order_id):
  current_order = order_by_id[order_id]
  user_id = current_order.user_id
  if current_order.side == "buy":
    balance_by_user[user_id]["USD"].available -= current_order.qty * current_order.price
    balance_by_user[user_id]["USD"].locked += current_order.qty * current_order.price
  elif current_order.side == "sell":
    balance_by_user[user_id][current_order.symbol].available -= current_order.qty
    balance_by_user[user_id][current_order.symbol].locked += current_order.qty

def current_order_possible(order_id):
  current_order = order_by_id[order_id]
  symbol = current_order.symbol

  if current_order.order_status == "filled":
    return False
  if current_order.side == "buy":
    sell_heap = heaps[symbol]["min_heap"]
    if not sell_heap:
      return False
    best_sell_price = sell_heap[0][0]
    return current_order.price >= best_sell_price
  elif current_order.side == "sell":
    buy_heap = heaps[symbol]["max_heap"]
    if not buy_heap:
      return False
    best_buy_price = -buy_heap[0][0]
    return current_order.price <= best_buy_price


def update_balance_and_fills_after_place_order(buy_order_id, sell_order_id, trade_qty, trade_price, symbol):
  buy_order = order_by_id[buy_order_id]
  sell_order = order_by_id[sell_order_id]

  buy_order_user_id = buy_order.user_id
  sell_order_user_id = sell_order.user_id

  balance_by_user[buy_order_user_id]["USD"].locked -= trade_qty*buy_order.price
  overpay=trade_qty*(buy_order.price - trade_price)
  balance_by_user[buy_order_user_id]["USD"].available += overpay
  balance_by_user[buy_order_user_id][symbol].available += trade_qty

  balance_by_user[sell_order_user_id][symbol].locked -= trade_qty
  balance_by_user[sell_order_user_id]["USD"].available += trade_qty*trade_price

  buy_order.qty -= trade_qty
  sell_order.qty -= trade_qty
  trade_details = TradeDetails(
      fill_id=str(uuid4()),
      symbol=symbol,
      buy_order_id=buy_order_id,
      sell_order_id=sell_order_id,
      price=trade_price,
      qty=trade_qty
    )
  buy_order.fills.append(trade_details)
  sell_order.fills.append(trade_details)

def update_order_status(current_order_id, existing_order_id):
  existing_order = order_by_id[existing_order_id]
  current_order = order_by_id[current_order_id]

  if existing_order.qty == 0:
    if existing_order.side == "buy":
      heapq.heappop(
        heaps[existing_order.symbol]["max_heap"]
      )
    elif existing_order.side == "sell":
      heapq.heappop(
        heaps[existing_order.symbol]["min_heap"]
      )
    existing_order.order_status = "filled"
  elif existing_order.qty != 0:
    existing_order.order_status = "partially_filled"

  if current_order.qty == 0:
    current_order.order_status = "filled"
  elif current_order.qty != 0:
    current_order.order_status = "partially_filled"



def update_existing_order_book_status(buy_order_id, sell_order_id):
  buy_order = order_by_id[buy_order_id]
  sell_order = order_by_id[sell_order_id]

  if buy_order.qty == 0:
    buy_order.order_status = "filled"
    heapq.heappop(
      heaps[buy_order.symbol]["max_heap"]
    )
  else:
    buy_order.order_status = "partially_filled"

  if sell_order.qty == 0:
    sell_order.order_status = "filled"
    heapq.heappop(
      heaps[sell_order.symbol]["min_heap"]
    )
  else:
    sell_order.order_status = "partially_filled"


def execute_current_order(order_id):
  current_order = order_by_id[order_id]
  if current_order.side == "buy":
    best_sell_price, sell_dt, sell_order_id = heaps[current_order.symbol]["min_heap"][0]
    sell_order = order_by_id[sell_order_id]
    while sell_order.order_status == "cancelled":
      heapq.heappop(heaps[current_order.symbol]["min_heap"])
    trade_price = best_sell_price
    trade_qty = min(current_order.qty, sell_order.qty)
    update_balance_and_fills_after_place_order(order_id, sell_order_id, trade_qty, trade_price, current_order.symbol)
    update_order_status(order_id, sell_order_id)
  elif current_order.side == "sell":
    neg_best_buy_price, buy_dt, buy_order_id = heaps[current_order.symbol]["max_heap"][0]
    buy_order = order_by_id[buy_order_id]
    while buy_order.order_status == "cancelled":
      heapq.heappop(heaps[current_order.symbol]["max_heap"])
    best_buy_price = -neg_best_buy_price
    trade_price = best_buy_price
    trade_qty = min(current_order.qty, buy_order.qty)
    update_balance_and_fills_after_place_order(buy_order_id, order_id, trade_qty, trade_price, current_order.symbol)  
    update_order_status(order_id, buy_order_id)

def place_current_order(order_id):
  current_order = order_by_id[order_id]

  if current_order.side == "buy":
    heapq.heappush(
      heaps[current_order.symbol]["max_heap"], (-current_order.price, current_order.created_at, order_id)
    )
  elif current_order.side == "sell":
    heapq.heappush(
      heaps[current_order.symbol]["min_heap"], (current_order.price, current_order.created_at, order_id)
    )

def execute_order_book(symbol):
  buy_book = heaps[symbol]["max_heap"]
  sell_book = heaps[symbol]["min_heap"]

  best_sell_price, sell_dt, sell_order_id = sell_book[0]
  neg_best_buy_price, buy_dt, buy_order_id = buy_book[0]
  best_buy_price = -neg_best_buy_price

  buy_order = order_by_id[buy_order_id]
  sell_order = order_by_id[sell_order_id]

  
  trade_qty = min(buy_order.qty, sell_order.qty)
  trade_price = None
  if buy_order.created_at >= sell_order.created_at:
    trade_price = sell_order.price
  elif buy_order.created_at < sell_order.created_at:
    trade_price = buy_order.price
  
  update_balance_and_fills_after_place_order(buy_order_id, sell_order_id, trade_qty, trade_price, symbol)
  update_existing_order_book_status(buy_order_id, sell_order_id)


def create_order(order: Order): #NOTE: currently the create order only implements 
  if order.symbol not in heaps: #create the empty hear
    heaps[order.symbol] = {
      "max_heap": [],
      "min_heap": []
    }
  order_id = str(uuid4())
  order_status = "open"
  if order.user_id not in balance_by_user:
    balance_by_user[order.user_id] = {
      "USD": AssetBalance(available=1000),
      "Solana": AssetBalance(available=1000),
      "Oil": AssetBalance(available=1000),
      "Gas": AssetBalance(available=1000)
    }  
  
  if order.side == "buy":
    if  balance_by_user[order.user_id]["USD"].available < order.qty*order.price:
      return {
        "message": "cannot place because you don't have enough balance of USD"
      }
  elif order.side == "sell":
    if balance_by_user[order.user_id][order.symbol].available < order.qty:
      return {
        "message": f"cannot place because you don't have enough balance of {order.symbol}"
      }
  order_by_id[order_id] = OrderRecord(
    user_id=order.user_id,
    type=order.type,
    side=order.side,
    symbol=order.symbol,
    price=order.price,
    qty=order.qty,
    order_status=order_status,
    created_at=time.time()
  )
  qty_before_execute_order = order.qty
  update_balance_before_place_order(order_id) #locks and balances
  while current_order_possible(order_id):
    execute_current_order(order_id)
  
  if order_by_id[order_id].order_status != "filled": #if the order qty is still left but not able to execute
    place_current_order(order_id)

  current_order = order_by_id[order_id]
  qty_after_execute_order = current_order.qty
  filled_qty = qty_before_execute_order - qty_after_execute_order
  return {
    "orderId": order_id,
    "status": current_order.order_status,
    "filledQty":  filled_qty,
    "avgPrice": sum(avg.price*avg.qty for avg in current_order.fills) / filled_qty if filled_qty else 0,
    "fills": [
      {
        "fillId": f.fill_id,
        "symbol": f.symbol,
        "price": f.price,
        "qty": f.qty,
        "buyOrderId": f.buy_order_id,
        "SellOrderid": f.sell_order_id,
      } for f in current_order.fills
    ]
  }

def get_symbol_depth(symbol: SYMBOLS):
  bids = []
  buys_order_book = heaps[symbol]["max_heap"]
  if not buys_order_book:
    return {
      "symbol": symbol,
      "bids": [],
      "asks": []
    }
  for buys_price, buys_dt, buys_order_id in buys_order_book:
    buys_order = order_by_id[buys_order_id]
    buys_qty = buys_order.qty
    if buys_order.order_status != "cancelled":
      bids.append({
        "price": -buys_price,
        "qty": buys_qty
      })

  asks = []
  sell_order_book = heaps[symbol]["min_heap"]
  if not sell_order_book:
    return {
      "symbol": symbol,
      "bids": [],
      "asks": []
    }
  for sell_price, sell_dt, sell_order_id in sell_order_book:
    sell_order = order_by_id[sell_order_id]
    sell_qty = sell_order.qty
    if sell_order.order_status != "cancelled":
      asks.append(
        {
          "price": sell_price,
          "qty": sell_qty
        }
      )

  return {
    "symbol": symbol,
    "bids": bids,
    "asks": asks
  }

def get_order(order_id: str):
  return order_by_id.get(order_id, {})

def get_current_user_balance(user_id: str):
  balance = balance_by_user[user_id]
  return balance

def delete_order(order_id: str, user_id: str):
  order_to_delete = order_by_id[order_id]
  account = balance_by_user[user_id][order_to_delete.symbol]
  account.locked -= (order_to_delete.price * order_to_delete.qty)
  account.available += (order_to_delete.price * order_to_delete.qty)
  order_to_delete.order_status = "cancelled"