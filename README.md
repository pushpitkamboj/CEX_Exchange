## project initialization
uv init
uv add "fastapi"
mkdir -p app/routers

## create db through docker image
container up - docker compose up -d

## get inside the container
docker compose exec postgres bash
means - execute bash command inside the container of the postgres service. Each container has its own isolated file system.

## enter to execute sql queries
docker compose exec postgres psql -U cex_user -d cex_db
psql - postgreSQL command line client
-U cex_user means connect as a user named cex_user
-d cex_db means connect to database cex_db


## create order function
i have order id, user id, order schema
check the balance if order can be placed or not: 
    if buy order:
        if not check available.balance.USD > order.qty*order.price
            return false
    
    if sell order:
        if not check available.balance.order-symbol > order.qty*order.price
            return false
    
    update_balance_before_place_order(order_id)
    if current_order_possible(order_id):
        execute_current_order(order_id)
    else:
        place_current_order(order_id)

    while buy_book[current_order.symbol][0] >= sell_book[current_order.symbol][0]:
        execute_order_book(current_order.symbol)


update_balance_before_place_order(order_id)
    current_order = order_by_id(order_id)
    if current_order.type == buy:
        current_user_account.balance.usd.available -= current_order.qty * current_order.price
        current_user_account.balance.usd.locked += current-order.qty * current_order.price
    
    elif current_order.type == sell:
        current_user_account.balance.current_order.symbol.available -= current_order.qty
        current_user_account.balance.current_order.symbol.locked += current_order.qty
    

current_order_possible(order_id):
    current_order = order_by_id(order_id)
    if current_order.type == "buy":
        if current_order.price >= sell_book[current_order.symbol][0]:
            return True
        else return False
    elif current_order.type == "sell":
        if buy_book[current_order.symbol][0] >= current_order.price:
            return True
        else return False

place_current_order(order_id)
    current_order = order_by_id(order_id)
    if current_order.type == "buy":
        buy_book.add([current_order.symbol][0])
    elif current_order.type == "sell":
        sell_book.add([current_order.symbol][0])


execute_current_order(order_id)
    current_order = order_by_id(order_id)
    if current_order.type == "buy":
        best_sell_price, sell_dt, sell_order_id = heaps[current_order.symbol]["min_heap"]
        trade_price = best_sell_price
        sell_order = order_by_id(sell_order_id)
        trade_qty = min(current_order.qty, sell_order.qty)
        update_balance_after_place_order(current_order_id, sell_order_id, trade_qty, trade_price)
    
    elif current_order.type == "sell":
        neg_best_buy_price, buy_dt, buy_order_id = heaps[current_order.symbol]["max_heap"]
        best_buy_price = -neg_best_buy_price
        trade_price = best_buy_price
        buy_order = order_by_id(buy_order_id)
        trade_qty = min(current_order.qty, buy_order.qty)
        update_balance_after_place_order(buy_order_id, sell_order_id, trade_qty, trade_price, current_order.symbol)


execute_order_book(symbol):
    buy_book = heaps[symbol]["max_heap"]
    sell_book = heaps[symbol]["min_heap"]

    best_sell_price, sell_dt, sell_order_id = sell_heap[0]
    neg_best_buy_price, buy_dt, buy_order_id = buy_heap[0]
    best_buy_price = -neg_best_buy_price

    buy_oder = order_by_id(buy_order_id)
    sell_order = order_by_id(sell_oder_id)

    if best_sell_price > best_buy_price
        return False
    
    trade_qty = min(buy_order.qty, sell_order.qty)
    trade_price = None
    if buy_dt > sell_dt:
        trade_price = sell_dt
    elif buy_dt < sell_dt:
        trade_price = buy_dt
    else:
        trade_price = buy_order.price
    
    update_balance_after_place_order(buy_order_id, sell_order_id, trade_qty, trade_price, symbol)
    

update_balance_after_place_order(buy_order_id, sell_order_id, trade_qty, trade_price, symbol)
    buy_order = order_by_id(buy_order_id)
    sell_rder = order_by_id(sell_order_id)

    buy_order_user_id = buy_order.user_id
    sell_order_user_id = sell_order.user_id

    buy_order_user_id["USD"].locked -= trade_qty*trade_price
    buy_order_user_id[symbol].available += trade_qty

    buy_order.qty -= trade_qty
    sell_order.qty -= trade_qty
    if buy_order_qty == 0:
        trade_details = TradeDetails(
            symbol=symbol,
            buy_order_id=buy_order_id,
            sell_order_id=sell_order_id,
            price=trade_price,
            qty=trade_qty
        )
        buy_order.fills.append(trade_details)
        sell_order.fills.append(trade_details)
        buy_order.order_status="filled"
        sell_order.order_status="partially_filled"
        heapq.heappop(heaps[symbol]["max_heap"])
    elif sell_order_qty == 0:
        heapq.heappop(heaps[symbol]["min_heap"])
        trade_details = TradeDetails(
            symbol=symbol,
            buy_order_id=buy_order_id,
            sell_order_id=sell_order_id,
            price=trade_price,
            qty=trade_qty
        )
        buy_order.fills.append(trade_details)
        sell_order.fills.append(trade_details)
        buy_order.order_status="filled"
        sell_order.order_status="partially_filled"

        