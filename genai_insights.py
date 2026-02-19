"""
GenAI Insights Engine — pulls live metrics from MySQL,
builds a structured prompt, and calls Claude (Anthropic API).

pip install anthropic sqlalchemy pymysql pandas python-dotenv
"""

import pandas as pd
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from groq import Groq

# Load environment variables from .env file
load_dotenv()

# ── Config ──────────────────────────────────────────────
DB_USER     = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST     = os.getenv("DB_HOST")
DB_NAME     = os.getenv("DB_NAME")
GROQ_KEY    = os.getenv("GROQ_KEY")

engine = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"
)

# ── Pull live metrics from DB ────────────────────────────
def query(sql):
    return pd.read_sql(sql, engine)

region_rto = query("""
    SELECT region, payment_mode,
           COUNT(*) AS orders,
           ROUND(SUM(status='RTO')*100.0/COUNT(*),1) AS rto_rate
    FROM orders GROUP BY region, payment_mode
    ORDER BY rto_rate DESC LIMIT 6
""")

courier_perf = query("""
    SELECT courier_partner,
           ROUND(SUM(status='RTO')*100.0/COUNT(*),1) AS rto_rate,
           ROUND(AVG(CASE WHEN delivery_date IS NOT NULL
                     THEN TIMESTAMPDIFF(HOUR,dispatch_date,delivery_date) END),1) AS avg_hrs
    FROM orders WHERE dispatch_date IS NOT NULL
    GROUP BY courier_partner ORDER BY rto_rate DESC
""")

top_leaky = query("""
    SELECT s.seller_name,
           ROUND(SUM(CASE WHEN o.status IN ('RTO','Cancelled')
                     THEN o.order_value ELSE 0 END),0) AS leakage
    FROM orders o JOIN sellers s ON o.seller_id=s.seller_id
    GROUP BY s.seller_name ORDER BY leakage DESC LIMIT 5
""")

dispatch_rto = query("""
    SELECT CASE
        WHEN TIMESTAMPDIFF(HOUR,order_date,dispatch_date)<=24 THEN '0-24h'
        WHEN TIMESTAMPDIFF(HOUR,order_date,dispatch_date)<=48 THEN '24-48h'
        ELSE '48h+' END AS bucket,
        ROUND(SUM(status='RTO')*100.0/COUNT(*),1) AS rto_rate
    FROM orders WHERE dispatch_date IS NOT NULL
    GROUP BY bucket
""")

# ── Build structured summary ────────────────────────────
summary = f"""
=== OPERATIONAL DATA SUMMARY ===

1. RTO by Region & Payment Mode (top 6):
{region_rto.to_string(index=False)}

2. Courier Partner RTO Rate & Avg Delivery Time:
{courier_perf.to_string(index=False)}

3. Top 5 Sellers by Revenue Leakage (INR):
{top_leaky.to_string(index=False)}

4. Dispatch Delay Bucket vs RTO Rate:
{dispatch_rto.to_string(index=False)}
"""

print(summary)

# ── Prompt ──────────────────────────────────────────────
prompt = f"""
You are a senior e-commerce operations analyst specialising in logistics and seller health.

Analyse the following real operational metrics from an Order Lifecycle & RTO Analytics Engine:

{summary}

Provide a structured executive report with:
1. **Key Observations** – 3 data-backed findings
2. **Root Cause Analysis** – Why are these patterns occurring?
3. **Business Impact** – Quantify the risk in plain language
4. **5 Operational Recommendations** – Prioritised, specific, and actionable
5. **Quick Wins (this week)** – 2 things that can be done immediately
"""

# ── Call Groq API ───────────────────────────────────────
client = Groq(api_key=GROQ_KEY)

print("\n" + "="*55)
print("  GENAI EXECUTIVE INSIGHTS")
print("="*55 + "\n")

message = client.chat.completions.create(
    model="llama-3.3-70b-versatile",   # free, fast & very capable
    max_tokens=1024,
    messages=[{"role": "user", "content": prompt}]
)

print(message.choices[0].message.content)

# ── Optional: save to file ──────────────────────────────
with open("Executive_Insights.txt", "w", encoding="utf-8") as f:
    f.write(message.choices[0].message.content)
print("\n✓ Insights saved → Executive_Insights.txt")