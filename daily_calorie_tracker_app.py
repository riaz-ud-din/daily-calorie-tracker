"""Desi Calorie Tracker: Streamlit + Groq. Data is saved in the user's own browser."""
import json
import re
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from groq import Groq

st.set_page_config(page_title="Desi Calorie Tracker", page_icon="🍛")

st.markdown("""<style>
.stButton button, .stDownloadButton button {min-height:3.2rem; width:100%; border-radius:14px; font-weight:600}
button[kind="primary"] {background:#0f7b5f; border-color:#0f7b5f; color:#fff}
button[data-baseweb="tab"] {padding:0.8rem 1rem; font-size:1.1rem}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.3); border-radius:14px; padding:.7rem 1rem}
</style>""", unsafe_allow_html=True)

MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]
ACTIVITY = {
    "Sedentary (little exercise)": 1.2,
    "Light (exercise 1-3 days a week)": 1.375,
    "Moderate (3-5 days a week)": 1.55,
    "Very active (6-7 days a week)": 1.725,
    "Extra active (physical job + training)": 1.9,
}
GOALS = {"Maintain weight": 0, "Gradual loss": -500, "Gradual gain": 300}
FLOOR = {"Female": 1200, "Male": 1500}
# Models are tried in order, so the app keeps working if Groq retires one.
MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]

# name|portion|grams|kcal|protein|carbs|fat  (typical estimates for ONE portion)
FOOD_TABLE = """
Roti / chapati|1 medium|40|120|4|22|2
Tandoori roti|1 roti|90|235|8|46|2
Naan|1 naan|100|290|9|50|6
Plain paratha|1 paratha|80|260|5|32|12
Aloo paratha|1 paratha|130|330|7|44|14
Puri|1 puri|30|110|2|12|6
White bread|1 slice|30|80|3|15|1
Chawal (boiled rice)|1 cup|160|205|4|45|0.5
Chicken biryani|1 plate|300|500|25|55|20
Beef biryani|1 plate|300|560|27|55|26
Chicken pulao|1 plate|300|450|22|56|15
Zarda|1 cup|150|360|4|62|11
Khichri|1 cup|200|260|9|42|6
Daal masoor|1 katori|200|180|10|24|5
Daal chana|1 katori|200|260|13|32|9
Daal mash|1 katori|200|280|14|30|12
Chana (chickpea curry)|1 katori|200|270|12|33|10
Lobia|1 katori|200|230|12|32|6
Chicken salan|1 katori with 1 piece|200|290|25|6|18
Chicken karahi|1 katori|200|350|28|5|24
Chicken tikka|1 leg piece|150|260|33|2|13
Beef salan|1 katori|200|340|28|6|23
Mutton salan|1 katori|200|360|27|5|26
Nihari|1 bowl|250|425|30|10|29
Haleem|1 bowl|250|350|22|35|14
Seekh kebab|1 kebab|60|150|10|3|11
Shami kebab|1 kebab|60|130|9|8|7
Chapli kebab|1 kebab|120|360|20|8|28
Fried fish|1 piece|120|270|24|8|16
Boiled egg|1 egg|50|75|6|0.5|5
Fried egg / omelette|1 egg|60|110|6|1|9
Aloo salan|1 katori|200|220|4|28|10
Aloo gosht|1 bowl|250|350|22|18|21
Bhindi|1 katori|150|170|3|12|12
Palak / saag|1 katori|200|200|6|12|14
Mixed sabzi|1 katori|200|170|4|18|9
Dahi|1 cup|150|95|5|7|5
Raita|1/2 cup|100|60|3|5|3
Lassi (sweet)|1 glass|250|220|7|35|6
Lassi (salted)|1 glass|250|110|6|9|5
Milk (full cream)|1 glass|250|160|8|12|9
Chai with milk and sugar|1 cup|180|110|3|15|4
Chai without sugar|1 cup|180|65|3|5|3.5
Green tea (plain)|1 cup|240|2|0|0.5|0
Samosa|1 samosa|80|250|4|27|14
Pakora|4 pieces|80|250|6|22|15
Kheer|1 katori|150|230|6|34|8
Gulab jamun|1 piece|50|175|2|27|7
Jalebi|2 pieces|50|200|2|35|6
Banana|1 medium|120|105|1.3|27|0.4
Apple|1 medium|180|95|0.5|25|0.3
Mango|1 cup|165|100|1.4|25|0.6
Dates (khajoor)|3 pieces|24|67|0.6|18|0.1
Almonds (badam)|10 pieces|12|70|2.5|2.5|6
Kachumber salad|1 bowl|100|25|1|5|0.2
Ghee / oil|1 tsp|5|45|0|0|5
Sugar|1 tsp|4|16|0|4|0
"""
FOODS = {}
for line in FOOD_TABLE.strip().splitlines():
    name, portion, *nums = line.split("|")
    g, kcal, p, c, f = map(float, nums)
    FOODS[name] = dict(portion=portion, g=g, kcal=kcal, p=p, c=c, f=f)

# ---------- Saving: browser localStorage, using Streamlit's built-in components ----------
store = st.components.v2.component("store", js="""
export default function({ data, setStateValue }) {
  const KEY = "desi_calorie_v1";
  try {
    if (data.save) localStorage.setItem(KEY, data.save);
    else setStateValue("saved", localStorage.getItem(KEY) || "");
  } catch (e) { setStateValue("saved", ""); }
}
""")

if "db" not in st.session_state:
    raw = getattr(store(data={"save": None}, key="load", on_saved_change=lambda: None), "saved", None)
    if raw is None:
        st.info("Loading your saved data…")
        st.stop()
    empty = {"profile": None, "log": {}, "custom": {}}
    try:
        st.session_state.db = {**empty, **json.loads(raw)} if raw else empty
    except json.JSONDecodeError:
        st.session_state.db = empty

db = st.session_state.db
ss = st.session_state
try:
    today = datetime.now(ZoneInfo(st.context.timezone or "Asia/Karachi")).date()
except Exception:
    today = datetime.now(ZoneInfo("Asia/Karachi")).date()
foods = {**FOODS, **db["custom"]}


# ---------- Calculations ----------
def target(pr):
    """Return (target kcal or None, explanation)."""
    if pr is None:
        return None, "Add your details in the Profile tab to see a daily target."
    if pr["age"] < 18:
        return None, "We don't set calorie targets for anyone under 18. A doctor or dietitian can guide you."
    if pr["pregnant"]:
        return None, ("We don't set targets during pregnancy or breastfeeding. "
                      "Please speak with a dietitian or your doctor.")
    sex_term = 5 if pr["sex"] == "Male" else -161
    bmr = 10 * pr["weight"] + 6.25 * pr["height"] - 5 * pr["age"] + sex_term
    factor = ACTIVITY[pr["activity"]]
    tdee = bmr * factor
    adjust = GOALS[pr["goal"]]
    notes = []
    if adjust < 0 and pr["weight"] / (pr["height"] / 100) ** 2 < 18.5:
        adjust = 0
        notes.append("Your BMI is below 18.5, so a loss target isn't offered. Please check with a dietitian.")
    result = tdee + adjust
    floor = FLOOR[pr["sex"]]
    if result < floor:
        result = floor
        notes.append(f"Raised to the minimum of {floor} kcal used by this app.")
    steps = (
        f"**1. BMR (Mifflin-St Jeor)**  \n10 × {pr['weight']:.1f} kg + 6.25 × {pr['height']:.1f} cm "
        f"− 5 × {pr['age']} years {'+ 5' if sex_term > 0 else '− 161'} = **{bmr:.0f} kcal**\n\n"
        f"**2. Daily energy use**  \n{bmr:.0f} × {factor} = **{tdee:.0f} kcal**\n\n"
        f"**3. Goal adjustment**  \n{tdee:.0f} {'+' if adjust >= 0 else '−'} {abs(adjust)} "
        f"→ **{result:.0f} kcal a day**"
    )
    return round(result), "\n\n".join([steps] + notes)


def totals(day):
    items = db["log"].get(str(day), [])
    return {k: sum(i[k] * i["qty"] for i in items) for k in ("kcal", "p", "c", "f")}


# ---------- Groq ----------
def ask_ai(system, user):
    try:
        client = Groq(api_key=st.secrets["GROQ_API_KEY"])
    except Exception:
        st.error("Groq key missing. Add GROQ_API_KEY in the app's Secrets.")
        return None
    error = None
    for model in MODELS:
        extra = {"reasoning_effort": "low"} if "gpt-oss" in model else {}
        try:
            reply = client.chat.completions.create(
                model=model, max_completion_tokens=1500, **extra,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
            if reply.choices[0].message.content:
                return reply.choices[0].message.content
        except Exception as e:
            error = e
    st.error(f"The AI service is not available right now. ({type(error).__name__})")
    return None


# ---------- Button actions ----------
def add_food():
    food = foods[ss.add_name]
    entry = {"id": uuid.uuid4().hex, "name": ss.add_name, "qty": ss.add_qty,
             **{k: food[k] for k in ("portion", "g", "kcal", "p", "c", "f")}}
    db["log"].setdefault(str(ss.log_date), []).append({**entry, "meal": ss.add_meal})
    st.toast(f"Added {ss.add_name}")


def update_entry(item):
    item["qty"], item["meal"] = ss[f"q_{item['id']}"], ss[f"m_{item['id']}"]


def delete_entry(day, item):
    db["log"][day].remove(item)


def estimate():
    if not ss.cf_name.strip():
        st.toast("Type a food name first.")
        return
    text = ask_ai(
        "You estimate nutrition for Pakistani and common foods. Reply ONLY with JSON with numeric keys "
        "g, kcal, p, c, f (grams weight, calories, protein g, carbs g, fat g) for exactly one portion.",
        f"Food: {ss.cf_name}. Portion: {ss.cf_portion or '1 serving'}.")
    if text:
        try:
            data = json.loads(re.search(r"\{.*\}", text, re.S).group())
            values = {k: min(max(float(data[k]), 0.0), 3000.0) for k in ("g", "kcal", "p", "c", "f")}
            for k, v in values.items():
                ss[f"cf_{k}"] = v
            st.toast("AI estimate filled in. Please check it before saving.")
        except Exception:
            st.toast("Could not read the AI reply. Please try again.")


def save_food():
    name = ss.cf_name.strip()
    if not name or name in FOODS or ss.cf_g <= 0:
        st.toast("Enter a new, unique name and a weight above 0.")
        return
    db["custom"][name] = {"portion": ss.cf_portion or "1 serving",
                          **{k: ss[f"cf_{k}"] for k in ("g", "kcal", "p", "c", "f")}}
    st.toast(f"Saved {name}")


def restore():
    try:
        data = json.loads(ss.backup.getvalue())
        assert isinstance(data["log"], dict) and isinstance(data["custom"], dict)
        ss.db = {"profile": data.get("profile"), "log": data["log"], "custom": data["custom"]}
        st.toast("Backup restored")
    except Exception:
        st.toast("That file is not a valid backup.")


# ---------- Screens ----------
st.title("🍛 Desi Calorie Tracker")
dash, log, custom, profile = st.tabs(["Today", "Food log", "My foods", "Profile"])
pr = db["profile"]
goal_kcal, explanation = target(pr)

with dash:
    eaten = totals(today)
    cols = st.columns(3)
    cols[0].metric("Eaten", f"{eaten['kcal']:.0f} kcal")
    if goal_kcal:
        left = goal_kcal - eaten["kcal"]
        cols[1].metric("Target", f"{goal_kcal} kcal")
        cols[2].metric("Remaining" if left >= 0 else "Above target", f"{abs(left):.0f} kcal")
        st.progress(min(eaten["kcal"] / goal_kcal, 1.0))
        if left < 0:
            st.info("You're above today's target. One day is only one part of the bigger picture.")
    else:
        st.info(explanation)

    st.subheader("Macros")
    macro_kcal = eaten["p"] * 4 + eaten["c"] * 4 + eaten["f"] * 9
    for col, (label, key, per_g) in zip(st.columns(3), [("Protein", "p", 4), ("Carbs", "c", 4), ("Fat", "f", 9)]):
        share = eaten[key] * per_g / macro_kcal if macro_kcal else 0
        col.metric(label, f"{eaten[key]:.0f} g")
        col.caption(f"{share:.0%} of macro calories")

    st.subheader("Last 7 days")
    days = [today - timedelta(days=n) for n in range(6, -1, -1)]
    chart = pd.DataFrame({"Eaten": [totals(d)["kcal"] for d in days]},
                         index=pd.Index([d.strftime("%m-%d %a") for d in days], name="Day"))
    if goal_kcal:
        chart["Target"] = goal_kcal
    st.line_chart(chart)
    st.caption("Days with nothing logged show as 0.")

    if goal_kcal and st.button("✨ Get AI meal ideas", type="primary"):
        eaten_list = ", ".join(i["name"] for i in db["log"].get(str(today), [])) or "nothing yet"
        with st.spinner("Thinking…"):
            tips = ask_ai(
                "You are a kind nutrition helper for adults in Pakistan. Suggest 2-3 balanced meal or snack "
                "ideas in household portions, under 120 words. Never shame, never call food good or bad, "
                "never suggest skipping meals, fasting, or eating below the daily target. No medical advice.",
                f"Daily target {goal_kcal} kcal. Eaten today {eaten['kcal']:.0f} kcal: {eaten_list}. "
                f"Protein {eaten['p']:.0f} g.")
        if tips:
            st.write(tips)
            st.caption("AI suggestions can be wrong. Check them against your own needs and allergies.")

with log:
    day = str(st.date_input("Date", today, max_value=today, key="log_date"))
    st.selectbox("Food (type to search)", sorted(foods), key="add_name")
    food = foods[ss.add_name]
    st.caption(f"1 portion = {food['portion']} ({food['g']:.0f} g): {food['kcal']:.0f} kcal, "
               f"protein {food['p']} g, carbs {food['c']} g, fat {food['f']} g")
    a, b = st.columns(2)
    a.number_input("Portions", 0.25, 20.0, 1.0, 0.25, key="add_qty")
    b.selectbox("Meal", MEALS, key="add_meal")
    st.button("➕ Add to log", type="primary", on_click=add_food)

    for meal in MEALS:
        items = [i for i in db["log"].get(day, []) if i["meal"] == meal]
        st.subheader(f"{meal}: {sum(i['kcal'] * i['qty'] for i in items):.0f} kcal")
        for item in items:
            i = item["id"]
            with st.expander(f"{item['name']} × {item['qty']:g} ({item['kcal'] * item['qty']:.0f} kcal)"):
                st.number_input("Portions", 0.25, 20.0, float(item["qty"]), 0.25, key=f"q_{i}")
                st.selectbox("Meal", MEALS, MEALS.index(meal), key=f"m_{i}")
                x, y = st.columns(2)
                x.button("Save change", key=f"s_{i}", on_click=update_entry, args=(item,))
                y.button("Delete", key=f"d_{i}", on_click=delete_entry, args=(day, item))

with custom:
    st.text_input("Food name", key="cf_name")
    st.text_input("Portion (for example: 1 katori)", key="cf_portion")
    st.button("✨ Estimate with AI", on_click=estimate)
    for key, label in [("g", "Grams"), ("kcal", "Calories"), ("p", "Protein (g)"),
                       ("c", "Carbs (g)"), ("f", "Fat (g)")]:
        ss.setdefault(f"cf_{key}", 0.0)
        st.number_input(label, min_value=0.0, max_value=3000.0, key=f"cf_{key}")
    from_macros = 4 * ss.cf_p + 4 * ss.cf_c + 9 * ss.cf_f
    if abs(from_macros - ss.cf_kcal) > max(30, 0.25 * ss.cf_kcal):
        st.warning(f"The macros add up to about {from_macros:.0f} kcal. Please check the numbers.")
    st.button("Save food", type="primary", on_click=save_food)
    for name in list(db["custom"]):
        st.button(f"Delete “{name}”", key=f"del_{name}", on_click=db["custom"].pop, args=(name,))

with profile:
    old = pr or {}
    age = st.number_input("Age", 5, 100, old.get("age", 30))
    sex = st.radio("Sex", ["Female", "Male"], ["Female", "Male"].index(old.get("sex", "Female")), horizontal=True)
    height = float(old.get("height", 165.0))
    if st.radio("Height unit", ["cm", "ft/in"], horizontal=True) == "cm":
        height = st.number_input("Height (cm)", 90.0, 245.0, height)
    else:
        total_in = round(height / 2.54)
        a, b = st.columns(2)
        feet = a.number_input("Feet", 3, 7, min(max(total_in // 12, 3), 7))
        inches = b.number_input("Inches", 0, 11, total_in % 12)
        height = (feet * 12 + inches) * 2.54
    weight = st.number_input("Weight (kg)", 30.0, 300.0, float(old.get("weight", 65.0)))
    activity = st.selectbox("Activity level", list(ACTIVITY),
                            list(ACTIVITY).index(old.get("activity", list(ACTIVITY)[0])))
    goal = st.selectbox("Goal", list(GOALS), list(GOALS).index(old.get("goal", "Maintain weight")))
    pregnant = sex == "Female" and st.checkbox("I am pregnant or breastfeeding", old.get("pregnant", False))
    new = dict(age=age, sex=sex, height=height, weight=weight, activity=activity, goal=goal, pregnant=pregnant)
    st.button("Save profile", type="primary", on_click=db.update, kwargs={"profile": new})
    if pr:
        st.subheader("How your target is calculated")
        st.markdown(explanation)
    st.caption("Estimates for general information, not medical advice. If you have diabetes, kidney "
               "disease, another condition or a history of an eating disorder, see a dietitian first.")

    st.subheader("Backup")
    st.download_button("Download my data", json.dumps(db), f"calories-{date.today()}.json", "application/json")
    if st.file_uploader("Restore from a backup", type="json", key="backup"):
        st.button("Restore this backup", on_click=restore)

# Save everything to this browser (runs after every change).
store(data={"save": json.dumps(ss.db)}, key="save")
