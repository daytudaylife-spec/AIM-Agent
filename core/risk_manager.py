def calculate_position_size(available_cash, risk_percent, entry_price, stop_loss_price):
    if not entry_price or not stop_loss_price or entry_price <= stop_loss_price:
        return 0, 0.0, 0.0
    if available_cash <= 0:
        return 0, 0.0, 0.0

    risk_amount = available_cash * (risk_percent / 100.0)
    loss_per_share = entry_price - stop_loss_price
    if loss_per_share <= 0:
        return 0, 0.0, 0.0

    quantity = int(risk_amount / loss_per_share)
    if quantity <= 0:
        return 0, 0.0, 0.0

    investment = round(quantity * entry_price, 2)
    return quantity, investment, round(risk_amount, 2)


def check_exposure(current_position_value, new_investment, total_portfolio_value, max_percent=20.0):
    if total_portfolio_value <= 0:
        return False, 0.0
    new_total = current_position_value + new_investment
    exposure = (new_total / total_portfolio_value) * 100.0
    return exposure <= max_percent, round(exposure, 2)