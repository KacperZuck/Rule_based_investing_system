import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


def render_portfolio_components(table_header, table_placeholder, wallet_header, wallet_chart,
                                comp_header, comp_table_placeholder, comp_chart_placeholder):
    portfolio = st.session_state.portfolio
    trades_df = portfolio.get_history_df()
    val_df = portfolio.get_value_history_df()
    raw_comp_df = portfolio.get_comparison_df()

    if st.session_state.in_simulation_mode:
        summary = portfolio.get_period_summary()

        with comp_header.container():
            st.subheader("📊 Analiza porównawcza: Benchmark (Buy & Hold) vs. Strategia")
            if summary:
                diff_usd = round(summary["final_strat"] - summary["final_bh"], 2)
                mdd_diff = round(summary["mdd_strat"] - summary["mdd_bh"], 2)
                cash_pct = round(100.0 - summary["exposure_pct"], 1)

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "ROI Strategii (koniec okresu)",
                    f"{summary['roi_strat']:+.2f}%",
                    f"{summary['alpha_pp']:+.2f} p.p. vs B&H",
                )
                c1.caption(f"B&H ROI: {summary['roi_bh']:+.2f}%")

                c2.metric(
                    "MDD Strategii (cały okres)",
                    f"{summary['mdd_strat']:.2f}%",
                    f"{mdd_diff:+.2f} p.p. vs B&H",
                )
                c2.caption(f"B&H MDD: {summary['mdd_bh']:.2f}%")

                exposure_diff = round(summary["exposure_pct"] - 100.0, 1)
                cash_pct = round(100.0 - summary["exposure_pct"], 1)

                c3.metric(
                    "Ekspozycja na rynku",
                    f"{summary['exposure_pct']:.1f}%",
                    f"{exposure_diff:+.1f} p.p. vs B&H",
                    delta_color="off",
                )
                c3.caption(f"Gotówka: {cash_pct:.1f}% (B&H: 0.0%)")

                c4.metric(
                    "Wartość końcowa",
                    f"${summary['final_strat']:,.2f}".replace(",", " "),
                    f"{diff_usd:+.2f} USD vs B&H",
                )
                c4.caption(f"B&H: ${summary['final_bh']:,.2f}".replace(",", " "))

        if not raw_comp_df.empty:
            styled_comp_df = portfolio.get_styled_comparison_df()
            comp_table_placeholder.dataframe(styled_comp_df, use_container_width=True)
        else:
            comp_table_placeholder.info("Brak zawartych transakcji w bieżącym oknie symulacji.")

        if not val_df.empty:
            fig_comp = px.line(
                val_df, x='Reposietories', y=['Wartość B&H', 'Wartość Portfela'],
                template='plotly_dark',
                color_discrete_map={
                    'Wartość B&H': '#00bfff',       # Niebieski (Benchmark)
                    'Wartość Portfela': '#00ff00'   # Zielony (Strategia)
                }
            )
            fig_comp.add_hline(
                y=portfolio.initial_cash, line_dash="dash", line_color="gray", opacity=0.7
            )
            fig_comp.update_layout(
                height=350,
                margin=dict(l=0, r=0, t=10, b=0),
                legend_title_text='',
                xaxis_title='Data',
                yaxis_title='Wartość Inwestycji ($)'
            )
            comp_chart_placeholder.plotly_chart(fig_comp, use_container_width=True)

        table_header.subheader("📝 Szczegółowy rejestr zleceń strategii")
        if not trades_df.empty:
            display_trades_df = trades_df.drop(columns=['Reposietories'], errors='ignore')
            table_placeholder.dataframe(display_trades_df, use_container_width=True, hide_index=True)
        else:
            table_placeholder.info("Brak historii transakcji w tym cyklu.")

        if not val_df.empty:
            wallet_header.subheader("💰 Wartość kapitału dla strategii (Krzywa PnL)")

            fig_val = px.line(val_df, x='Reposietories', y='Wartość Portfela', template='plotly_dark')
            fig_val.add_hline(
                y=portfolio.initial_cash, line_dash="dash", line_color="gray", opacity=0.7
            )

            if not trades_df.empty:
                merged = val_df.merge(trades_df, on='Reposietories', how='inner')
                buys = merged[merged['Akcja'].isin(['BUY', 'KUPNO', 'KUPNO (BUY)'])]
                sells = merged[merged['Akcja'].isin(['SELL', 'SPRZEDAŻ', 'SPRZEDAŻ (SELL)'])]

                if not buys.empty:
                    fig_val.add_trace(go.Scatter(
                        x=buys['Reposietories'], y=buys['Wartość Portfela'],
                        mode='markers', marker=dict(color='#00ff00', size=10, symbol='circle'), name='Kupno'
                    ))
                if not sells.empty:
                    fig_val.add_trace(go.Scatter(
                        x=sells['Reposietories'], y=sells['Wartość Portfela'],
                        mode='markers', marker=dict(color='#ff0000', size=10, symbol='circle'), name='Sprzedaż'
                    ))

            fig_val.update_layout(
                height=300,
                margin=dict(l=0, r=0, t=10, b=0),
                showlegend=True,
                xaxis_title='Data',
                yaxis_title='Wartość Portfela ($)'
            )
            wallet_chart.plotly_chart(fig_val, use_container_width=True)

    else:
        table_header.empty()
        table_placeholder.empty()
        wallet_header.empty()
        wallet_chart.empty()
        comp_header.empty()
        comp_table_placeholder.empty()
        comp_chart_placeholder.empty()