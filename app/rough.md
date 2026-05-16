
order_by_id: dict[str, Order] = {}
balance_by_user: dict[str, int] = {}
order_book_by_symbol: dict[str, Book] = {}
fills: list[Fill]

Order - ok
order_book_by_symbol[order_id][buy] = 