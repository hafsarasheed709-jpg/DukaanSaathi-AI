"""Business calculations. Every number shown in the app comes from these functions.

Definitions (stated assumptions):
  Revenue       = sum of sale totals (quantity x selling price)
  COGS          = sum of quantity x unit cost recorded at the time of sale
  Gross Profit  = Revenue - COGS
  Net Profit    = Total Revenue - Total Expenses   (as required by the project brief)
  Expenses are operating expenses entered by the user. Stock purchases are tracked
  through COGS, so avoid also entering them as expenses to prevent double counting.
"""
from datetime import date

import numpy as np
import pandas as pd

import config
from config import fmt_money

PERIODS = {"Daily": "D", "Weekly": "W", "Monthly": "M"}

SEGMENT_RULES = {
    "VIP": "3+ purchase days, bought in the last 30 days, and total spend in the top 25% of buyers",
    "Loyal": "3+ purchase days and bought in the last 45 days",
    "New": "1-2 purchase days, last purchase within 30 days",
    "Occasional": "Buys now and then; does not match another segment",
    "At Risk": "2+ purchase days but nothing bought for more than 45 days",
    "Dormant": "Only one purchase, more than 45 days ago",
    "Prospect": "Registered customer with no purchases yet",
}


# ------------------------------------------------------------------ filters
def filter_by_date(df, column, start=None, end=None):
    if df.empty or column not in df.columns:
        return df
    mask = pd.Series(True, index=df.index)
    if start is not None:
        mask &= df[column] >= pd.Timestamp(start)
    if end is not None:
        mask &= df[column] <= pd.Timestamp(end)
    return df[mask]


# --------------------------------------------------------------------- KPIs
def compute_kpis(sales, expenses, products, customers) -> dict:
    revenue = float(sales["total"].sum()) if not sales.empty else 0.0
    cogs = float(sales["cogs"].sum()) if not sales.empty else 0.0
    total_expenses = float(expenses["amount"].sum()) if not expenses.empty else 0.0
    net = revenue - total_expenses
    low = int((products["quantity"] <= products["reorder_level"]).sum()) if not products.empty else 0
    return {
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": revenue - cogs,
        "expenses": total_expenses,
        "net_profit": net,
        "margin_pct": (net / revenue * 100) if revenue else 0.0,
        "transactions": int(len(sales)),
        "units_sold": int(sales["quantity"].sum()) if not sales.empty else 0,
        "avg_sale": (revenue / len(sales)) if len(sales) else 0.0,
        "products": int(len(products)),
        "low_stock": low,
        "customers": int(len(customers)),
        "inventory_value_retail": float((products["quantity"] * products["unit_price"]).sum()) if not products.empty else 0.0,
        "inventory_value_cost": float((products["quantity"] * products["cost_price"]).sum()) if not products.empty else 0.0,
    }


# ------------------------------------------------------------------- trends
def aggregate_period(df, date_col, value_col, freq="D"):
    if df.empty:
        return pd.DataFrame(columns=["period", value_col])
    tmp = df[[date_col, value_col]].copy()
    tmp["period"] = tmp[date_col].dt.to_period(freq).dt.start_time
    return tmp.groupby("period", as_index=False)[value_col].sum()


def financial_trend(sales, expenses, freq="M") -> pd.DataFrame:
    """Per-period revenue, COGS, expenses, gross profit and net profit."""
    rev = aggregate_period(sales, "sale_date", "total", freq).rename(columns={"total": "revenue"})
    cogs = aggregate_period(sales, "sale_date", "cogs", freq)
    exp = aggregate_period(expenses, "expense_date", "amount", freq).rename(columns={"amount": "expenses"})
    df = rev.merge(cogs, on="period", how="outer").merge(exp, on="period", how="outer")
    for col in ("revenue", "cogs", "expenses"):
        if col not in df:
            df[col] = 0.0
    df = df.fillna(0.0).sort_values("period").reset_index(drop=True)
    df["gross_profit"] = df["revenue"] - df["cogs"]
    df["net_profit"] = df["revenue"] - df["expenses"]
    return df


def top_products(sales, n=10) -> pd.DataFrame:
    if sales.empty:
        return pd.DataFrame(columns=["product_name", "units", "revenue", "profit"])
    g = sales.groupby("product_name").agg(units=("quantity", "sum"), revenue=("total", "sum"), cogs=("cogs", "sum")).reset_index()
    g["profit"] = g["revenue"] - g["cogs"]
    return g.sort_values("revenue", ascending=False).head(n).drop(columns="cogs").reset_index(drop=True)


def expense_breakdown(expenses) -> pd.DataFrame:
    if expenses.empty:
        return pd.DataFrame(columns=["category", "amount"])
    return expenses.groupby("category", as_index=False)["amount"].sum().sort_values("amount", ascending=False)


def category_revenue(sales) -> pd.DataFrame:
    if sales.empty:
        return pd.DataFrame(columns=["category", "revenue"])
    return sales.groupby("category", as_index=False)["total"].sum().rename(columns={"total": "revenue"}).sort_values("revenue", ascending=False)


# ---------------------------------------------------------------- inventory
def inventory_by_category(products) -> pd.DataFrame:
    if products.empty:
        return pd.DataFrame(columns=["category", "items", "units", "stock_value"])
    p = products.assign(stock_value=products["quantity"] * products["unit_price"])
    return p.groupby("category").agg(items=("id", "count"), units=("quantity", "sum"), stock_value=("stock_value", "sum")).reset_index()


def low_stock(products) -> pd.DataFrame:
    if products.empty:
        return products
    low = products[products["quantity"] <= products["reorder_level"]].copy()
    low["shortfall"] = low["reorder_level"] - low["quantity"]
    return low.sort_values("shortfall", ascending=False)


def stock_analysis(sales, products, today=None, days=30) -> pd.DataFrame:
    """Units sold in the last `days` days, daily sales rate and days of stock left."""
    today = pd.Timestamp(today or date.today())
    df = products.copy()
    if df.empty:
        return df.assign(units_sold_recent=[], daily_rate=[], days_of_stock=[])
    recent = sales[sales["sale_date"] > today - pd.Timedelta(days=days)] if not sales.empty else sales
    sold = recent.groupby("product_id")["quantity"].sum() if not recent.empty else pd.Series(dtype=float)
    df["units_sold_recent"] = df["id"].map(sold).fillna(0).astype(int)
    df["daily_rate"] = df["units_sold_recent"] / days
    df["days_of_stock"] = np.where(df["daily_rate"] > 0, df["quantity"] / df["daily_rate"].replace(0, np.nan), np.inf)
    return df


# --------------------------------------------------------------- customers
def customer_segments(customers, sales, today=None) -> pd.DataFrame:
    """Segment customers using ACTUAL purchase records (recency, frequency, spend)."""
    today = pd.Timestamp(today or date.today())
    out = customers.copy()
    buyers = sales[sales["customer_id"].notna()] if not sales.empty else sales
    if buyers is not None and not buyers.empty:
        agg = buyers.groupby("customer_id").agg(
            visits=("sale_date", "nunique"), total_spent=("total", "sum"),
            last_purchase=("sale_date", "max")).reset_index()
        out = out.merge(agg, left_on="id", right_on="customer_id", how="left").drop(columns="customer_id")
    else:
        out["visits"], out["total_spent"], out["last_purchase"] = 0, 0.0, pd.NaT
    out["visits"] = out["visits"].fillna(0).astype(int)
    out["total_spent"] = out["total_spent"].fillna(0.0)
    out["days_since_last"] = (today - pd.to_datetime(out["last_purchase"])).dt.days
    spenders = out.loc[out["visits"] > 0, "total_spent"]
    vip_cut = float(spenders.quantile(0.75)) if len(spenders) else 0.0

    def seg(r):
        if r.visits == 0:
            return "Prospect"
        if r.visits >= 3 and r.days_since_last <= 30 and r.total_spent >= vip_cut:
            return "VIP"
        if r.visits >= 3 and r.days_since_last <= 45:
            return "Loyal"
        if r.visits >= 2 and r.days_since_last > 45:
            return "At Risk"
        if r.visits == 1 and r.days_since_last > 45:
            return "Dormant"
        if r.days_since_last <= 30 and r.visits <= 2:
            return "New"
        return "Occasional"

    out["segment"] = [seg(r) for r in out.itertuples()] if len(out) else []
    return out


# -------------------------------------------------------------------- facts
def build_facts(sales, expenses, products, customers, today=None) -> dict:
    """Calculated, verifiable facts used by the dashboard, AI prompts and the demo advisor."""
    today = pd.Timestamp(today or date.today())
    k = compute_kpis(sales, expenses, products, customers)
    f = {"kpis": k, "has_data": bool(len(sales) or len(products))}

    tp = top_products(sales, 3)
    f["top_products"] = tp.to_dict("records")
    cr = category_revenue(sales)
    f["top_category"] = cr.iloc[0].to_dict() if not cr.empty else None

    last = sales[sales["sale_date"] > today - pd.Timedelta(days=30)]["total"].sum() if not sales.empty else 0.0
    prev = sales[(sales["sale_date"] <= today - pd.Timedelta(days=30)) & (sales["sale_date"] > today - pd.Timedelta(days=60))]["total"].sum() if not sales.empty else 0.0
    f["revenue_last_30"], f["revenue_prev_30"] = float(last), float(prev)
    f["revenue_growth_pct"] = float((last - prev) / prev * 100) if prev else None

    if not sales.empty:
        by_day = sales.groupby(sales["sale_date"].dt.day_name())["total"].sum()
        f["best_weekday"], f["worst_weekday"] = by_day.idxmax(), by_day.idxmin()
    else:
        f["best_weekday"] = f["worst_weekday"] = None

    eb = expense_breakdown(expenses)
    f["top_expense"] = eb.iloc[0].to_dict() if not eb.empty else None
    f["top_expense_share_pct"] = float(eb.iloc[0]["amount"] / k["expenses"] * 100) if not eb.empty and k["expenses"] else None
    f["expense_to_revenue_pct"] = float(k["expenses"] / k["revenue"] * 100) if k["revenue"] else None

    sa = stock_analysis(sales, products, today)
    f["low_stock_items"] = low_stock(products)["name"].tolist() if not products.empty else []
    risky = sa[(sa["daily_rate"] > 0) & (sa["days_of_stock"] <= 10)] if not sa.empty else sa
    f["stockout_risk"] = risky.sort_values("days_of_stock")[["name", "quantity", "days_of_stock"]].to_dict("records") if not sa.empty else []
    dead = sa[(sa["units_sold_recent"] == 0) & (sa["quantity"] > 0)] if not sa.empty else sa
    f["dead_stock"] = dead["name"].tolist() if not sa.empty else []
    f["dead_stock_value"] = float((dead["quantity"] * dead["cost_price"]).sum()) if not sa.empty else 0.0

    seg = customer_segments(customers, sales, today)
    f["segments"] = seg["segment"].value_counts().to_dict() if not seg.empty else {}
    f["at_risk_customers"] = seg[seg["segment"] == "At Risk"]["name"].tolist() if not seg.empty else []
    f["prospects"] = int((seg["segment"] == "Prospect").sum()) if not seg.empty else 0
    f["top_customers"] = seg.sort_values("total_spent", ascending=False).head(3)[["name", "total_spent"]].to_dict("records") if not seg.empty else []
    return f


def calculated_insights(f) -> list:
    """Plain-language statements that are direct results of calculations (no AI involved)."""
    if not f["has_data"]:
        return ["No business records yet. Add products and record sales to see insights."]
    k, out = f["kpis"], []
    out.append(f"Net profit is {fmt_money(k['net_profit'])} ({k['margin_pct']:.1f}% of revenue); gross profit is {fmt_money(k['gross_profit'])}.")
    if f["revenue_growth_pct"] is not None:
        direction = "up" if f["revenue_growth_pct"] >= 0 else "down"
        out.append(f"Revenue in the last 30 days is {direction} {abs(f['revenue_growth_pct']):.1f}% compared with the 30 days before.")
    if f["top_products"]:
        t = f["top_products"][0]
        out.append(f"Best seller by revenue: {t['product_name']} ({fmt_money(t['revenue'])}).")
    if f["low_stock_items"]:
        out.append(f"{len(f['low_stock_items'])} product(s) are at or below reorder level: {', '.join(f['low_stock_items'][:4])}{'...' if len(f['low_stock_items']) > 4 else ''}.")
    if f["stockout_risk"]:
        names = ", ".join(r["name"] for r in f["stockout_risk"][:3])
        out.append(f"At the current sales pace these may run out within 10 days: {names}.")
    if f["dead_stock"]:
        out.append(f"{len(f['dead_stock'])} product(s) had no sales in 30 days, tying up {fmt_money(f['dead_stock_value'])} of stock at cost.")
    if f["top_expense"]:
        out.append(f"Largest expense category: {f['top_expense']['category']} ({f['top_expense_share_pct']:.0f}% of all expenses).")
    if f["at_risk_customers"]:
        out.append(f"{len(f['at_risk_customers'])} customer(s) are 'At Risk' (no purchase for 45+ days).")
    return out


def facts_to_text(f) -> str:
    """Compact text version of the facts, injected into AI prompts as grounding data."""
    if not f["has_data"]:
        return "The business has no records yet."
    k = f["kpis"]
    lines = [
        f"Currency: {config.CURRENCY}",
        f"Total revenue: {k['revenue']:.0f}; COGS: {k['cogs']:.0f}; gross profit: {k['gross_profit']:.0f}; "
        f"total expenses: {k['expenses']:.0f}; net profit (revenue - expenses): {k['net_profit']:.0f}; net margin: {k['margin_pct']:.1f}%",
        f"Products: {k['products']}; low-stock products: {k['low_stock']}; customers: {k['customers']}; sales transactions: {k['transactions']}",
        f"Inventory value at selling price: {k['inventory_value_retail']:.0f}; at cost: {k['inventory_value_cost']:.0f}",
    ]
    if f["revenue_growth_pct"] is not None:
        lines.append(f"Revenue last 30 days: {f['revenue_last_30']:.0f} vs previous 30 days: {f['revenue_prev_30']:.0f} ({f['revenue_growth_pct']:+.1f}%)")
    if f["top_products"]:
        lines.append("Top products by revenue: " + "; ".join(f"{t['product_name']} ({t['revenue']:.0f}, {int(t['units'])} units, profit {t['profit']:.0f})" for t in f["top_products"]))
    if f["top_category"]:
        lines.append(f"Top category: {f['top_category']['category']} ({f['top_category']['revenue']:.0f})")
    if f["best_weekday"]:
        lines.append(f"Best weekday: {f['best_weekday']}; weakest weekday: {f['worst_weekday']}")
    if f["top_expense"]:
        lines.append(f"Largest expense: {f['top_expense']['category']} ({f['top_expense']['amount']:.0f}, {f['top_expense_share_pct']:.0f}% of expenses)")
    if f["low_stock_items"]:
        lines.append("Low stock: " + ", ".join(f["low_stock_items"]))
    if f["stockout_risk"]:
        lines.append("Stock-out risk (<=10 days of stock): " + ", ".join(f"{r['name']} ({r['quantity']} left, {r['days_of_stock']:.1f} days)" for r in f["stockout_risk"]))
    if f["dead_stock"]:
        lines.append(f"No sales in 30 days: {', '.join(f['dead_stock'])} (stock at cost {f['dead_stock_value']:.0f})")
    if f["segments"]:
        lines.append("Customer segments: " + ", ".join(f"{k_}: {v}" for k_, v in f["segments"].items()))
    if f["at_risk_customers"]:
        lines.append("At-risk customers: " + ", ".join(f["at_risk_customers"]))
    return "\n".join(lines)


def load_all(db):
    """Convenience loader used by pages: returns (sales, expenses, products, customers)."""
    return db.list_sales(), db.list_expenses(), db.list_products(), db.list_customers()
