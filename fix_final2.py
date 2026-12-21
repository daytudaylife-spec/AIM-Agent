with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the Trade History section start and end
start_line = None
end_line = None
for i, line in enumerate(lines):
    if i >= 1475 and i < 1725 and line.strip() == 'elif page == "Trade History":':
        start_line = i
        break

if start_line is None:
    print("Could not find Trade History page start")
    exit(1)

# Find the end - next elif page == after line 1476
end_line = None
for i in range(start_line + 1, len(lines)):
    if lines[i].strip().startswith('elif page =="'):
        end_line = i
        break

if end_line is None:
    print("Could not find end of Trade History page")
    exit(1)

print(f"Replacing lines {start_line+1} to {end_line}")

new_section = '''elif page == "Trade History":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📊 Agent Performance & Trade Journal")
    st.markdown('</div>', unsafe_allow_html=True)

    engine = st.session_state.engine
    analytics = engine.get_performance_analytics()
    decisions = engine.get_decision_log()
    trades = engine.get_trade_history()

    if not trades:
        st.markdown('<div class="empty-state"><span class="empty-state-icon">📭</span>No trades yet. Start paper trading to build your journal.</div>', unsafe_allow_html=True)
    else:
        # Performance Summary Cards
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📈 Performance Summary</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            render_metric_card("Agent Efficiency", f"{analytics['efficiency_score']}/100", grade_color, grade)
        with col2:
            render_metric_card("Total Trades", str(analytics["total_trades"]), "", f"Open positions: {analytics['open_positions']}")
        with col3:
            wr_class = "success" if analytics["win_rate"] >= 50 else "danger"
            render_metric_card("Win Rate", f"{analytics['win_rate']}%", wr_class, f"{analytics['winning_trades']}W / {analytics['losing_trades']}L")
        with col4:
            pnl_class = "success" if analytics["net_profit"] >= 0 else "danger"
            render_metric_card("Net P&L", f"₹{analytics['net_profit']:,.2f}", pnl_class, f"Profit Factor: {analytics['profit_factor']:.2f}")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Monthly P&L Chart
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📊 Monthly P&L</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        monthly_pnl = analytics.get("monthly_pnl", {})
        if monthly_pnl:
            months = sorted(monthly_pnl.keys())
            monthly_values = [monthly_pnl[m] for m in months]
            fig_monthly = go.Figure(data=[go.Bar(
                x=months,
                y=monthly_values,
                marker_color=['#22c55e' if v >= 0 else '#ef4444' for v in monthly_values],
                text=[f"₹{v:,.0f}" for v in monthly_values],
                textposition='auto'
            )])
            fig_monthly.update_layout(
                title="Monthly Realized P&L",
                xaxis_title="Month",
                yaxis_title="P&L (₹)",
                height=300,
                margin=dict(t=40, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#94a3b8")
            )
            st.plotly_chart(fig_monthly, width='stretch')
        else:
            st.info("No completed trades yet for monthly chart.")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Performance by Symbol
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📋 Performance by Symbol</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        symbol_perf = analytics.get("symbol_performance", {})
        if symbol_perf:
            sym_data = []
            for sym, s in sorted(symbol_perf.items(), key=lambda x: x[1]["total_pnl"], reverse=True):
                sym_data.append({
                    "Symbol": sym,
                    "Trades": s["trades"],
                    "Win Rate %": f"{s['win_rate']:.1f}%",
                    "Total P&L": f"₹{s['total_pnl']:,.2f}",
                    "Avg P&L": f"₹{s['avg_pnl']:,.2f}",
                })
            st.dataframe(pd.DataFrame(sym_data), width='stretch')
        else:
            st.info("No symbol data available.")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Risk Metrics
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">⚠️ Risk Metrics</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        risk_col1, risk_col2, risk_col3, risk_col4 = st.columns(4)
        with risk_col1:
            render_metric_card("Max Win", f"₹{analytics['max_win']:,.2f}", "success", "Best single trade")
        with risk_col2:
            render_metric_card("Max Loss", f"₹{analytics['max_loss']:,.2f}", "danger", "Worst single trade")
        with risk_col3:
            render_metric_card("Avg Win", f"₹{analytics['avg_win']:,.2f}", "success", "Average winning trade")
        with risk_col4:
            render_metric_card("Avg Loss", f"₹{analytics['avg_loss']:,.2f}", "danger", "Average losing trade")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Decision Log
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
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Date:</span> <b>{d.get('date', '')[:10]}</b>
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

        # CSV Export
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📥 Export Data</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            csv_trades = engine.export_trades_csv()
            st.download_button(
                label="📊 Download Trades CSV",
                data=csv_trades,
                file_name=f"aim_agent_trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                width='stretch'
            )
        with col_exp2:
            csv_positions = engine.export_positions_csv()
            st.download_button(
                label="📈 Download Positions CSV",
                data=csv_positions,
                file_name=f"aim_agent_positions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                width='stretch'
            )
'''

new_lines = lines[:start_line] + [new_section] + lines[end_line:]

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Fixed Trade History page!")
