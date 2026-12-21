with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the Trade History page section
old = '''elif page == "Trade History":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📊 Trade Journal & Analytics")
    st.markdown('</div>', unsafe_allow_html=True)
    engine = st.session_state.engine
    trades = engine.get_trade_history()
    stats = engine.get_performance_stats()'''

new = '''elif page == "Trade History":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📊 Agent Performance & Trade Journal")
    st.markdown('</div>', unsafe_allow_html=True)
    engine = st.session_state.engine
    analytics = engine.get_performance_analytics()
    decisions = engine.get_decision_log()
    trades = engine.get_trade_history()'''

content = content.replace(old, new)

# Replace the first metric_card call
old2 = '''        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            render_metric_card("Total Trades", str(stats["total_trades"]), "", "Total buy + sell trades")
        with col2:
            wr_class = "success" if stats["win_rate"] >= 50 else "danger"
            render_metric_card("Win Rate", f"{stats['win_rate']}%", wr_class, f"{stats['winning_trades']}W / {stats['losing_trades']}L")
        with col3:
            pnl_class = "success" if stats["total_pnl"] >= 0 else "danger"
            render_metric_card("Net P&L", f"₹{stats['total_pnl']:,.2f}", pnl_class, f"Gross Profit: ₹{stats['gross_profit']:,.2f}")
        with col4:
            render_metric_card("Profit Factor", f"{stats['profit_factor']:.2f}", "", "Gross Profit / Gross Loss")
        with col5:
            render_metric_card("Max Drawdown", f"{stats['max_loss']:,.2f}", "danger", "Worst single trade loss")'''

new2 = '''        col1, col2, col3, col4 = st.columns(4)
        with col1:
            render_metric_card("Agent Efficiency", f"{analytics['efficiency_score']}/100", grade_color, grade)
        with col2:
            render_metric_card("Total Trades", str(analytics["total_trades"]), "", f"Open positions: {analytics['open_positions']}")
        with col3:
            wr_class = "success" if analytics["win_rate"] >= 50 else "danger"
            render_metric_card("Win Rate", f"{analytics['win_rate']}%", wr_class, f"{analytics['winning_trades']}W / {analytics['losing_trades']}L")
        with col4:
            pnl_class = "success" if analytics["total_pnl"] >= 0 else "danger"
            render_metric_card("Net P&L", f"₹{analytics['net_profit']:,.2f}", pnl_class, f"Profit Factor: {analytics['profit_factor']:.2f}")'''

content = content.replace(old2, new2)

# Replace symbol_perf reference
old3 = '''symbol_perf = stats.get("symbol_performance", {})'''
new3 = '''symbol_perf = analytics.get("symbol_performance", {})'''

content = content.replace(old3, new3)

# Replace monthly_pnl reference
old4 = '''monthly_pnl = stats.get("monthly_pnl", {})'''
new4 = '''monthly_pnl = analytics.get("monthly_pnl", {})'''

content = content.replace(old4, new4)

# Replace risk metric references
old5 = '''render_metric_card("Max Win", f"₹{stats['max_win']:,.2f}", "success", "Best single trade")
        with risk_col2:
            render_metric_card("Max Loss", f"₹{stats['max_loss']:,.2f}", "danger", "Worst single trade")
        with risk_col3:
            render_metric_card("Avg Win", f"₹{stats['avg_win']:,.2f}", "success", "Average winning trade")
        with risk_col4:
            render_metric_card("Avg Loss", f"₹{stats['avg_loss']:,.2f}", "danger", "Average losing trade")'''

new5 = '''render_metric_card("Max Win", f"₹{analytics['max_win']:,.2f}", "success", "Best single trade")
        with risk_col2:
            render_metric_card("Max Loss", f"₹{analytics['max_loss']:,.2f}", "danger", "Worst single trade")
        with risk_col3:
            render_metric_card("Avg Win", f"₹{analytics['avg_win']:,.2f}", "success", "Average winning trade")
        with risk_col4:
            render_metric_card("Avg Loss", f"₹{analytics['avg_loss']:,.2f}", "danger", "Average losing trade")'''

content = content.replace(old5, new5)

# Add agent recommendation and decision log before CSV export
old5b = '''        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            csv_trades = engine.export_trades_csv()'''

new5b = '''        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            csv_trades = engine.export_trades_csv()

# ===== DECISION LOG =====
        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">🧠 Decision Log — Why Each Trade Was Taken</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
        st.caption("See exactly what indicators triggered each trade. Review weekly to improve signal quality.")

        if decisions:
            for i, d in enumerate(decisions[::-1]):
                actual_idx = len(trades) - 1 - i
                pnl_val = d.get("pnl", 0)
                pnl_color = "var(--success)" if pnl_val > 0 else ("var(--danger)" if pnl_val < 0 else "var(--text-muted)")

                sc = d.get("signal_context", {})
                ec = d.get("exit_context", {})

                with st.expander(f"{d['type']} {d['symbol']} @ ₹{d['price']} - {d.get('date', '')[:10]}", expanded=False):
                    col_d1, col_d2 = st.columns([5, 1])
                    with col_d1:
                        st.markdown(f"""
                        <div style="margin-bottom: 0.5rem;">
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Type:</span> <b>{d['type']}</b> &nbsp;
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Price:</span> <b>₹{d['price']}</b> &nbsp;
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Qty:</span> <b>{d['quantity']}</b> &nbsp;
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Date:</span> <b>{d['date'][:10]}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem;">
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Reason:</span> <b>{d.get('reason', 'N/A')}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem;">
                            <span style="color: var(--text-muted); font-size: 0.875rem;">P&L:</span> <b style="color: {pnl_color};">₹{pnl_val:,.2f}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem; font-size: 0.85rem; color: var(--text-muted);">
                            <b>Signal Context:</b> RSI={sc.get('rsi','N/A')} | EMA20={sc.get('ema20','N/A')} | EMA50={sc.get('ema50','N/A')} | MACD={sc.get('macd_signal','N/A')} | Volume={sc.get('volume_confirmed','N/A')} | Geo Score={sc.get('geo_score','N/A')}
                        </div>
                        """, unsafe_allow_html=True)

                        existing_notes = d.get("notes", "")
                        new_notes = st.text_area(
                            "Trade Notes",
                            value=existing_notes,
                            key=f"journal_notes_{actual_idx}",
                            placeholder="Why did you take this trade? What was your thesis? What did you learn?",
                            height=80,
                            label_visibility="collapsed"
                        )
                    with col_d2:
                        st.write("")
                        st.write("")
                        if st.button("💾 Save", key=f"save_journal_{actual_idx}", width='stretch', type="primary"):
                            ok, msg = engine.update_trade_notes(actual_idx, new_notes)
                            if ok:
                                st.success("Saved!")
                                st.rerun()
                            else:
                                st.error(msg)

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # ===== CSV EXPORT ==='''

content = content.replace(old5b, new5b)

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("app.py updated successfully")
