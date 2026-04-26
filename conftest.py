def get_market_price(symbol):
    return 4500.0       # pretend this calls a live API


def calculate_order_value(symbol, quantity):
    price = get_market_price(symbol)
    return price * quantity


def test_order_value(monkeypatch):
    monkeypatch.setattr(
        "__main__.get_market_price",  # replace this function
        lambda symbol: 100.0          # with this fake one
    )

    result = calculate_order_value("FESX", 10)
    assert result == 1000.0    # 100.0 * 10