import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta
import random

fake = Faker("en_IN")   # Indian locale for realistic city/company names
np.random.seed(42)
random.seed(42)

NUM_SELLERS = 50
NUM_ORDERS  = 2000

REGIONS       = ["North", "South", "East", "West"]
PAYMENT_MODES = ["COD", "Prepaid"]
COURIERS      = ["Delhivery", "BlueDart", "XpressBees", "EcomExpress"]
CATEGORIES    = ["Electronics", "Fashion", "Home & Kitchen", "Books", "Sports"]

# ─────────────────────── SELLERS ─────────────────────── #
sellers = []
for i in range(1, NUM_SELLERS + 1):
    sellers.append({
        "seller_id":     i,
        "seller_name":   fake.company(),
        "seller_rating": round(random.uniform(2.5, 5.0), 1),
        "city":          fake.city(),
        "region":        random.choice(REGIONS),          # FIX: sellers now have a home region
        "category":      random.choice(CATEGORIES)        # ADD: product category
    })

seller_df = pd.DataFrame(sellers)

# ─────────────────────── ORDERS ──────────────────────── #
orders = []
for i in range(1, NUM_ORDERS + 1):
    order_date = datetime(2024, 1, 1) + timedelta(days=random.randint(0, 90))

    payment = random.choice(PAYMENT_MODES)
    region  = random.choice(REGIONS)
    seller  = random.choice(sellers)

    # ── Status logic with realistic bias ──
    rto_prob = 0.30 if payment == "COD" else 0.08     # FIX: prepaid also has small RTO chance
    cancel_prob = 0.08

    rand = random.random()
    if rand < cancel_prob:
        status        = "Cancelled"
        dispatch_date = None
        delivery_date = None
    elif rand < cancel_prob + rto_prob:
        # RTO: dispatched but returned before delivery
        dispatch_delay = random.randint(2, 72)
        dispatch_date  = order_date + timedelta(hours=dispatch_delay)
        delivery_date  = None
        status         = "RTO"
    else:
        dispatch_delay = random.randint(2, 72)
        dispatch_date  = order_date + timedelta(hours=dispatch_delay)
        delivery_delay = random.randint(24, 120)
        delivery_date  = dispatch_date + timedelta(hours=delivery_delay)
        status         = "Delivered"

    # ── Dispatch delay bucket (pre-computed for easy SQL verification) ──
    dispatch_hrs = None
    if dispatch_date:
        dispatch_hrs = round((dispatch_date - order_date).total_seconds() / 3600, 2)

    orders.append({
        "order_id":        i,
        "customer_id":     random.randint(1000, 5000),
        "seller_id":       seller["seller_id"],
        "order_date":      order_date,
        "dispatch_date":   dispatch_date,
        "delivery_date":   delivery_date,
        "dispatch_hrs":    dispatch_hrs,      # ADD: avoids recomputing TIMESTAMPDIFF every time
        "status":          status,
        "payment_mode":    payment,
        "courier_partner": random.choice(COURIERS),
        "region":          region,
        "order_value":     random.randint(500, 8000),
        "category":        seller["category"]  # ADD: propagated from seller
    })

orders_df = pd.DataFrame(orders)

# ─────────────────────── SAVE ────────────────────────── #
seller_df.to_csv("sellers.csv", index=False)
orders_df.to_csv("orders.csv",  index=False)

# ─── Quick sanity check ───
total   = len(orders_df)
rto     = (orders_df["status"] == "RTO").sum()
cancel  = (orders_df["status"] == "Cancelled").sum()
deliver = (orders_df["status"] == "Delivered").sum()

print("=" * 45)
print(f"  Dataset Generated → {NUM_ORDERS} orders, {NUM_SELLERS} sellers")
print(f"  Delivered  : {deliver} ({deliver/total*100:.1f}%)")
print(f"  RTO        : {rto}  ({rto/total*100:.1f}%)")
print(f"  Cancelled  : {cancel}   ({cancel/total*100:.1f}%)")
print("=" * 45)