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


def calculate_conviction_allocation(
    base_debit,
    available_cash,
    score,
    signal_strength,
    entry_price,
    stop_loss_price,
    max_risk_pct=0.5,
    max_exposure_pct=20.0,
    total_portfolio=0.0,
):
    """
    Scale paper allocation around *base_debit* by signal conviction and risk guardrails:
      - Score >= 5 or strength >= 85 -> 1.5x base_debit
      - Score == 4 or strength >= 75 -> 1.2x base_debit
      - Otherwise -> 1.0x base_debit
    Respects max_exposure_pct once portfolio >= 5 * base_debit, and caps by available_cash.
    """
    base = float(base_debit or 500.0)
    cash = float(available_cash or 0.0)
    if cash <= 0 or base <= 0:
        return 0.0

    if int(score or 0) >= 5 or int(signal_strength or 0) >= 85:
        multiplier = 1.5
    elif int(score or 0) >= 4 or int(signal_strength or 0) >= 75:
        multiplier = 1.2
    else:
        multiplier = 1.0

    target_alloc = round(base * multiplier, 2)

    # Enforce exposure ceiling once account is large enough to diversify across >= 5 trades
    if total_portfolio >= base * 5 and max_exposure_pct > 0:
        max_pos_cap = round(total_portfolio * (float(max_exposure_pct) / 100.0), 2)
        target_alloc = min(target_alloc, max_pos_cap)

    # Also apply soft risk-based ceiling when portfolio is scaled
    if (
        entry_price
        and stop_loss_price
        and entry_price > stop_loss_price
        and total_portfolio >= base * 10
        and max_risk_pct > 0
    ):
        risk_budget = total_portfolio * (float(max_risk_pct) / 100.0)
        risk_per_unit = entry_price - stop_loss_price
        risk_cap_alloc = (risk_budget / risk_per_unit) * entry_price
        if risk_cap_alloc >= base * 0.5:
            target_alloc = min(target_alloc, round(risk_cap_alloc, 2))

    # Leave small txn fee cushion
    return round(max(0.0, min(target_alloc, cash * 0.995)), 2)
