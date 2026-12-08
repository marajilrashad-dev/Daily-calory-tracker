import json
import os
from datetime import date, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Calorie Tracker", page_icon="🍛", layout="centered")
DATA_FILE = "data.json"
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]
ACTIVITY = {
    "Sedentary (desk job, little exercise)": 1.2,
    "Light (exercise 1-3 days/week)": 1.375,
    "Moderate (exercise 3-5 days/week)": 1.55,
    "Active (hard exercise 6-7 days/week)": 1.725,
}
GOALS = {"Maintain weight": 0, "Gradual loss (about 0.5 kg/week)": -500, "Gradual gain (about 0.3 kg/week)": 300}
SAFE_MIN = {"Male": 1500, "Female": 1200}

# name | portion | grams | kcal | protein | carbs | fat  (approximate values)
FOOD_TEXT = """Roti|1 medium|40|120|3.5|22|2
Paratha (plain)|1 piece|80|260|5|32|12
Aloo paratha|1 piece|120|300|6|40|13
Naan|1 piece|90|260|8|48|4
Puri|1 piece|40|150|3|17|8
Chawal (boiled rice)|1 cup|180|240|4.5|53|0.5
Chicken biryani|1 plate|300|490|22|60|17
Pulao|1 plate|250|380|9|58|12
Khichdi|1 bowl|250|300|10|50|6
Daal masoor|1 bowl|200|220|12|28|6
Daal chana|1 bowl|200|260|13|34|8
Daal mash|1 bowl|200|240|12|30|8
Chicken salan|1 bowl|200|320|24|8|21
Chicken karahi|1 bowl|200|350|26|7|24
Chicken tikka|2 pieces|120|190|28|3|7
Seekh kebab|2 pieces|100|250|15|4|19
Shami kebab|2 pieces|100|220|12|12|14
Beef nihari|1 bowl|250|450|25|8|35
Mutton karahi|1 bowl|200|400|24|6|31
Haleem|1 bowl|250|330|20|28|15
Aloo gobi|1 bowl|200|180|4|22|9
Aloo sabzi|1 bowl|200|200|3|28|9
Bhindi (okra)|1 bowl|150|130|3|12|8
Palak paneer|1 bowl|200|280|12|10|22
Chana masala|1 bowl|200|270|12|38|8
Rajma|1 bowl|200|230|12|36|4
Karela|1 bowl|150|120|3|9|8
Mixed vegetables|1 bowl|200|160|4|18|8
Dahi (yogurt)|1 bowl|100|60|3.5|5|3
Raita|1 bowl|100|70|3|6|3.5
Lassi (sweet)|1 glass|250|200|6|30|6
Chai (milk and sugar)|1 cup|150|80|2|11|3
Chai (no sugar)|1 cup|150|45|2|4|2.5
Milk|1 glass|250|150|8|12|8
Boiled egg|1 egg|50|78|6|0.6|5
Omelette|1 egg|60|110|7|1|9
Chana chaat|1 bowl|150|200|8|30|5
Samosa|1 piece|60|170|3|17|10
Pakora|4 pieces|80|200|5|18|12
Fruit chaat|1 bowl|150|120|1|30|0.5
Banana|1 medium|120|105|1.3|27|0.4
Apple|1 medium|180|95|0.5|25|0.3
Orange|1 medium|130|62|1.2|15|0.2
Mango|1 cup|165|100|1.4|25|0.6
Dates (khajoor)|3 pieces|24|70|0.6|19|0.1
Almonds|10 pieces|12|70|2.5|2.5|6
Rusk|2 pieces|20|80|2|14|2
Biscuits|2 pieces|20|100|1.5|14|4.5
Rooh Afza sharbat|1 glass|250|100|0|25|0
Kheer|1 bowl|150|250|6|38|8
Gulab jamun|1 piece|50|150|2|22|6
Cucumber salad|1 bowl|100|15|0.7|3.6|0.1"""
FOODS = {}
for line in FOOD_TEXT.splitlines():
    n, port, g, k, p, c, f = line.split("|")
    FOODS[n] = dict(portion=port, grams=float(g), kcal=float(k), protein=float(p), carbs=float(c), fat=float(f))


# ---------- saving and loading ----------
def load():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"profile": {}, "log": {}}


def save():
    with open(DATA_FILE, "w") as f:
        json.dump(st.session_state.data, f)


if "data" not in st.session_state:
    st.session_state.data = load()
data = st.session_state.data


# ---------- look and feel ----------
dark = st.sidebar.toggle("Dark mode", value=True)
bg, fg, card = ("#0e1117", "#fafafa", "#1c2030") if dark else ("#ffffff", "#1a1a1a", "#f2f4f8")
st.markdown(
    f"""<style>
    .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp span, .stApp div[data-testid="stMetricValue"],
    .stApp div[data-testid="stMetricLabel"] {{ color:{fg}; }}
    .stApp {{ background:{bg}; }}
    section[data-testid="stSidebar"] {{ background:{card}; }}
    .stButton>button {{ width:100%; padding:0.8rem; font-size:1.1rem; border-radius:12px; background:#2e8b57; color:white; border:none; }}
    div[data-testid="stMetric"] {{ background:{card}; padding:1rem; border-radius:12px; }}
    </style>""",
    unsafe_allow_html=True,
)
st.title("🍛 Calorie Tracker")
st.caption("Made for Pakistani meals and household portions.")


# ---------- calculations ----------
def calc_target(p):
    """Returns (target, steps) or (None, message) if we should not give a target."""
    if p.get("age", 0) < 18:
        return None, "Calorie targets are not given for people under 18. Please talk to a doctor or dietitian."
    if p.get("pregnant"):
        return None, "Calorie targets are not given during pregnancy or breastfeeding. Please see a dietitian."
    w, h, a = p["weight"], p["height"], p["age"]
    bmr = 10 * w + 6.25 * h - 5 * a + (5 if p["sex"] == "Male" else -161)
    factor = ACTIVITY[p["activity"]]
    tdee = bmr * factor
    adj = GOALS[p["goal"]]
    target = tdee + adj
    floor = SAFE_MIN[p["sex"]]
    steps = [
        f"BMR (Mifflin-St Jeor) = 10 x {w} + 6.25 x {h:.0f} - 5 x {a} {'+ 5' if p['sex'] == 'Male' else '- 161'} = **{bmr:.0f} kcal**",
        f"Daily burn = BMR x activity factor {factor} = **{tdee:.0f} kcal**",
        f"Goal adjustment: **{adj:+d} kcal**",
    ]
    if target < floor:
        steps.append(f"Your result was below the safe minimum, so we use **{floor} kcal**.")
        target = floor
    return round(target), steps


def day_entries(d):
    return data["log"].get(str(d), [])


def totals(entries):
    t = dict(kcal=0.0, protein=0.0, carbs=0.0, fat=0.0)
    for e in entries:
        for k in t:
            t[k] += e[k]
    return t


tab1, tab2, tab3, tab4 = st.tabs(["👤 Profile", "🍽️ Food Log", "📊 Dashboard", "🤖 AI Ideas"])

# ---------- profile ----------
with tab1:
    p = data["profile"]
    age = st.number_input("Age", 1, 100, int(p.get("age", 25)))
    sex = st.radio("Sex", ["Male", "Female"], index=["Male", "Female"].index(p.get("sex", "Male")), horizontal=True)
    unit = st.radio("Height unit", ["cm", "ft/in"], horizontal=True)
    if unit == "cm":
        height = st.number_input("Height (cm)", 100.0, 250.0, float(p.get("height", 170.0)))
    else:
        c1, c2 = st.columns(2)
        ft = c1.number_input("Feet", 3, 7, 5)
        inch = c2.number_input("Inches", 0, 11, 7)
        height = (ft * 12 + inch) * 2.54
    weight = st.number_input("Weight (kg)", 30.0, 250.0, float(p.get("weight", 70.0)))
    act_list = list(ACTIVITY)
    activity = st.selectbox("Activity level", act_list, index=act_list.index(p.get("activity", act_list[0])))
    goal_list = list(GOALS)
    goal = st.selectbox("Goal", goal_list, index=goal_list.index(p.get("goal", goal_list[0])))
    pregnant = st.checkbox("I am pregnant or breastfeeding", value=p.get("pregnant", False))
    if st.button("Save profile"):
        data["profile"] = dict(age=age, sex=sex, height=height, weight=weight, activity=activity, goal=goal, pregnant=pregnant)
        save()
        st.success("Profile saved.")
    if data["profile"]:
        target, info = calc_target(data["profile"])
        if target is None:
            st.warning(info)
        else:
            st.subheader(f"Your daily target: {target} kcal")
            for s in info:
                st.markdown("- " + s)

target = None
if data["profile"]:
    target, _ = calc_target(data["profile"])

# ---------- food log ----------
with tab2:
    day = st.date_input("Date", date.today())
    st.subheader("Add food")
    meal = st.selectbox("Meal", MEALS)
    food = st.selectbox("Food", list(FOODS), format_func=lambda n: f"{n} ({FOODS[n]['portion']}, {FOODS[n]['kcal']:.0f} kcal)")
    qty = st.number_input("Number of portions", 0.25, 20.0, 1.0, step=0.25)
    if st.button("➕ Add"):
        f = FOODS[food]
        entry = dict(meal=meal, food=food, qty=qty, portion=f["portion"])
        for k in ("kcal", "protein", "carbs", "fat"):
            entry[k] = round(f[k] * qty, 1)
        data["log"].setdefault(str(day), []).append(entry)
        save()
        st.rerun()

    st.subheader("Today's entries" if day == date.today() else f"Entries for {day}")
    entries = day_entries(day)
    if not entries:
        st.info("Nothing logged yet. Every meal you add helps you understand your day.")
    for meal_name in MEALS:
        rows = [(i, e) for i, e in enumerate(entries) if e["meal"] == meal_name]
        if rows:
            st.markdown(f"**{meal_name}**")
        for i, e in rows:
            base = FOODS[e["food"]]
            c1, c2, c3, c4 = st.columns([3, 2, 1, 1])
            c1.write(f"{e['food']} ({e['kcal']:.0f} kcal)")
            new_qty = c2.number_input("Portions", 0.25, 20.0, float(e["qty"]), 0.25, key=f"q{day}{i}", label_visibility="collapsed")
            if c3.button("💾", key=f"s{day}{i}", help="Save change"):
                e["qty"] = new_qty
                for k in ("kcal", "protein", "carbs", "fat"):
                    e[k] = round(base[k] * new_qty, 1)
                save()
                st.rerun()
            if c4.button("🗑️", key=f"d{day}{i}", help="Delete"):
                entries.pop(i)
                save()
                st.rerun()

# ---------- dashboard ----------
with tab3:
    t = totals(day_entries(date.today()))
    if target:
        left = target - t["kcal"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Eaten", f"{t['kcal']:.0f}")
        c2.metric("Target", f"{target}")
        c3.metric("Remaining", f"{max(left, 0):.0f}")
        st.progress(min(t["kcal"] / target, 1.0))
        if left < 0:
            st.info("You are a little over today's target. That is okay. Tomorrow is a fresh start.")
    else:
        st.metric("Eaten today", f"{t['kcal']:.0f} kcal")
        st.info("Save your profile to see your target and calories remaining.")
    st.subheader("Macros today (grams)")
    st.bar_chart(pd.DataFrame({"grams": [t["protein"], t["carbs"], t["fat"]]}, index=["Protein", "Carbs", "Fat"]))
    st.subheader("Last 7 days (kcal)")
    days = [date.today() - timedelta(days=i) for i in range(6, -1, -1)]
    trend = pd.DataFrame({"kcal": [totals(day_entries(d))["kcal"] for d in days]}, index=[d.strftime("%d %b") for d in days])
    st.line_chart(trend)

# ---------- AI ideas (Groq) ----------
with tab4:
    st.write("Get simple meal ideas for the rest of your day, using Pakistani foods.")
    if not target:
        st.info("Save your profile first so ideas can match your target.")
    elif st.button("✨ Suggest meals"):
        try:
            from groq import Groq

            t = totals(day_entries(date.today()))
            client = Groq(api_key=st.secrets["GROQ_API_KEY"])
            prompt = (
                f"I am an adult in Pakistan. My daily target is {target} kcal. Today I ate {t['kcal']:.0f} kcal, "
                f"{t['protein']:.0f}g protein, {t['carbs']:.0f}g carbs, {t['fat']:.0f}g fat. "
                "Suggest 3 simple Pakistani meal or snack ideas for the rest of today with household portions and approximate calories. "
                "Be kind and encouraging. Never shame me. Keep it short."
            )
            with st.spinner("Thinking..."):
                r = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": "You are a friendly nutrition helper. You are not a doctor. Use positive language only."},
                        {"role": "user", "content": prompt},
                    ],
                )
            st.markdown(r.choices[0].message.content)
            st.caption("General ideas only, not medical advice.")
        except Exception as ex:
            st.error(f"Could not get ideas. Check your GROQ_API_KEY in Secrets. ({ex})")
