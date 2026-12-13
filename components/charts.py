"""Plotly chart builders. Each function takes a DataFrame prepared by business_logic."""
import plotly.express as px
import plotly.graph_objects as go

import config

C = config.COLORS


def _style(fig, height=340, legend=True):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=10, r=10, t=40, b=10),
        font=dict(family="Inter, Segoe UI, sans-serif", color=C["charcoal"]),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        colorway=config.CHART_COLORS, hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E5E7EB")
    return fig


def sales_trend(df, title="Sales Trend"):
    fig = px.area(df, x="period", y="revenue", title=title, labels={"period": "", "revenue": f"Revenue ({config.CURRENCY})"})
    fig.update_traces(line_color=C["primary"], fillcolor="rgba(5,150,105,0.15)")
    return _style(fig, legend=False)


def revenue_vs_expense(df, title="Revenue vs Expenses"):
    fig = go.Figure()
    fig.add_bar(x=df["period"], y=df["revenue"], name="Revenue", marker_color=C["primary"])
    fig.add_bar(x=df["period"], y=df["expenses"], name="Expenses", marker_color=C["charcoal"])
    fig.update_layout(barmode="group", title=title)
    return _style(fig)


def profit_trend(df, title="Profit Trend"):
    fig = go.Figure()
    fig.add_scatter(x=df["period"], y=df["gross_profit"], name="Gross profit", mode="lines+markers", line=dict(color="#34D399"))
    fig.add_scatter(x=df["period"], y=df["net_profit"], name="Net profit", mode="lines+markers", line=dict(color=C["charcoal"]))
    fig.add_hline(y=0, line_dash="dot", line_color=C["muted"])
    fig.update_layout(title=title)
    return _style(fig)


def inventory_overview(df, title="Inventory Value by Category"):
    fig = px.bar(df, x="category", y="stock_value", title=title, text_auto=".2s",
                 labels={"category": "", "stock_value": f"Stock value ({config.CURRENCY})"})
    fig.update_traces(marker_color=C["primary"])
    return _style(fig, legend=False)


def stock_levels(df, title="Stock vs Reorder Level"):
    fig = go.Figure()
    fig.add_bar(x=df["name"], y=df["quantity"], name="In stock", marker_color=C["primary"])
    fig.add_scatter(x=df["name"], y=df["reorder_level"], name="Reorder level", mode="markers",
                    marker=dict(color=C["danger"], size=10, symbol="diamond"))
    fig.update_layout(title=title)
    return _style(fig, height=380)


def expense_pie(df, title="Expenses by Category"):
    fig = px.pie(df, names="category", values="amount", hole=0.5, title=title)
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return _style(fig, legend=False)


def top_products_chart(df, title="Top Products by Revenue"):
    d = df.sort_values("revenue")
    fig = px.bar(d, x="revenue", y="product_name", orientation="h", title=title,
                 labels={"revenue": f"Revenue ({config.CURRENCY})", "product_name": ""})
    fig.update_traces(marker_color=C["primary"])
    return _style(fig, legend=False)


def segment_chart(seg_counts, title="Customer Segments"):
    fig = px.pie(seg_counts, names="segment", values="customers", hole=0.5, title=title)
    fig.update_traces(textposition="inside", textinfo="label+value")
    return _style(fig, legend=False)
