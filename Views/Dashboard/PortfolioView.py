import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


def render_portfolio_components(table_header, table_placeholder, wallet_header, wallet_chart,
                                comp_header, comp_table_placeholder, comp_chart_placeholder):
    trades_df = st.session_state.portfolio.get_history_df()

    if st.session_state.in_simulation_mode:
        table_header.subheader("📝 Historia Transakcji")
        if not trades_df.empty:
            table_placeholder.dataframe(trades_df, use_container_width=True)
        else:
            table_placeholder.info("Brak historii transakcji w tym cyklu.")

        val_df = st.session_state.portfolio.get_value_history_df()
        if not val_df.empty:
            wallet_header.subheader("💰 Wartość Kapitału dla strategii (Krzywa PnL)")

            fig_val = px.line(val_df, x='Data', y='Wartość Portfela', template='plotly_dark')
            fig_val.add_hline(y=st.session_state.portfolio.initial_cash, line_dash="dash", line_color="gray",
                              opacity=0.7)

            if not trades_df.empty:
                merged = val_df.merge(trades_df, on='Data', how='inner')
                buys = merged[merged['Akcja'] == 'KUPNO']
                sells = merged[merged['Akcja'] == 'SPRZEDAŻ']

                if not buys.empty:
                    fig_val.add_trace(go.Scatter(
                        x=buys['Data'], y=buys['Wartość Portfela'],
                        mode='markers', marker=dict(color='#00ff00', size=10, symbol='circle'), name='Kupno'
                    ))
                if not sells.empty:
                    fig_val.add_trace(go.Scatter(
                        x=sells['Data'], y=sells['Wartość Portfela'],
                        mode='markers', marker=dict(color='#ff0000', size=10, symbol='circle'), name='Sprzedaż'
                    ))

            fig_val.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), showlegend=False)
            wallet_chart.plotly_chart(fig_val, use_container_width=True)

        comp_header.subheader("Porównanie - Strategia vs Buy and Hold")

        comp_df = st.session_state.portfolio.get_comparison_df()
        if not comp_df.empty:
            comp_table_placeholder.dataframe(comp_df, use_container_width=True)
        else:
            comp_table_placeholder.info("Brak transakcji do wyświetlenia kalkulacji porównawczych.")

        if not val_df.empty:
            fig_comp = px.line(
                val_df, x='Data', y=['Wartość Portfela', 'Wartość B&H'],
                template='plotly_dark',
                color_discrete_map={
                    'Wartość Portfela': '#00ff00',
                    'Wartość B&H': '#00bfff'
                }
            )
            fig_comp.add_hline(y=st.session_state.portfolio.initial_cash, line_dash="dash", line_color="gray",
                               opacity=0.7)
            fig_comp.update_layout(height=350, margin=dict(l=0, r=0, t=10, b=0), legend_title_text='')
            comp_chart_placeholder.plotly_chart(fig_comp, use_container_width=True)

    else:
        table_header.empty()
        table_placeholder.empty()
        wallet_header.empty()
        wallet_chart.empty()
        comp_header.empty()
        comp_table_placeholder.empty()
        comp_chart_placeholder.empty()