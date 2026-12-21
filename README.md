# 🍛 Desi Calorie Tracker

A simple, friendly calorie tracker for adults, built around **Pakistani meals and household portions** (roti, daal, chawal, biryani, chai and more). Set your profile, get a daily calorie target with the maths shown step by step, log your meals and watch your 7-day trend.

**👉 Live app: [daily-calorie-trackerr.streamlit.app](https://daily-calorie-trackerr.streamlit.app/)**

---

## Features

| Area | What it does |
| --- | --- |
| **Profile** | Age, sex, height (cm or ft/in), weight (kg), activity level and goal (maintain, gradual loss, gradual gain) |
| **Daily target** | Mifflin-St Jeor equation × activity factor, with every step shown on screen |
| **Food log** | Breakfast, lunch, dinner and snacks. Add, edit and delete entries for any past date |
| **Food database** | 57 common foods with portion, grams, calories, protein, carbs and fat |
| **Custom foods** | Add your own foods, or let the AI estimate the values and review them before saving |
| **Dashboard** | Calories eaten and remaining, macros, and a 7-day trend against your target |
| **AI meal ideas** | Short, kind meal suggestions from a free Groq model |
| **Design** | Large buttons, clean layout, light and dark mode |
| **Saved data** | Your data stays in your own browser after you close the app, with backup and restore |

## How the target is calculated

**1. BMR (Mifflin-St Jeor)**

- Men: `10 × weight (kg) + 6.25 × height (cm) − 5 × age + 5`
- Women: `10 × weight (kg) + 6.25 × height (cm) − 5 × age − 161`

**2. Daily energy use** = BMR × activity factor

| Activity level | Factor |
| --- | --- |
| Sedentary | 1.2 |
| Light (1-3 days a week) | 1.375 |
| Moderate (3-5 days a week) | 1.55 |
| Very active (6-7 days a week) | 1.725 |
| Extra active | 1.9 |

**3. Goal adjustment**: maintain `±0`, gradual loss `−500 kcal`, gradual gain `+300 kcal`.

**Example:** a 30-year-old woman, 165 cm, 65 kg, sedentary, maintaining weight:
BMR = 650 + 1031.25 − 150 − 161 = **1,370 kcal**, then × 1.2 = **1,644 kcal a day**.

## Safety rules built into the app

- **No targets for under-18s** or for anyone who is **pregnant or breastfeeding**. The app points them to a dietitian or doctor instead. They can still log food.
- **Safe minimum intake:** the target never drops below **1,200 kcal (women)** or **1,500 kcal (men)**.
- **Underweight protection:** if BMI is below 18.5, a weight-loss target is not offered.
- **No shaming language.** Going over the target gets a gentle message, and the AI is told never to judge food or suggest skipping meals.
- The app shows a reminder to see a dietitian first if you have a medical condition or a history of an eating disorder.

> ⚠️ This app gives general information only. It is **not medical advice**.

## Tech stack

- [Streamlit](https://streamlit.io): the user interface
- [Groq](https://groq.com) free-tier models: AI meal ideas and nutrition estimates
- [GitHub](https://github.com) for the code and [Streamlit Community Cloud](https://streamlit.io/cloud) for hosting

## Project structure

```
├── app.py             # The whole app
├── requirements.txt   # Python dependencies
└── README.md
```

## Run it locally

You need Python 3.10 or newer and a free Groq API key from [console.groq.com](https://console.groq.com).

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>

# 2. (Optional) create a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Add your Groq key
mkdir .streamlit
echo 'GROQ_API_KEY = "gsk_your_key_here"' > .streamlit/secrets.toml

# 5. Start the app
streamlit run app.py
```

> 🔒 Never commit `.streamlit/secrets.toml`. Add `.streamlit/secrets.toml` to a `.gitignore` file so your key stays private.

## Deploy your own copy

1. Fork or upload this project to your GitHub account.
2. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub and choose **Create app**.
3. Pick your repository, branch `main`, and main file `app.py`.
4. Open **Advanced settings → Secrets** and add:
   ```toml
   GROQ_API_KEY = "gsk_your_key_here"
   ```
5. Click **Deploy**.

For light or dark mode, open the **⋮ menu → Settings → Theme** in the running app.

## Where your data is stored

Your profile, food log and custom foods are saved in your **browser's local storage**. This means:

- Your data stays on your own device, and each person has a separate log.
- It does **not** sync between devices or browsers.
- Clearing your browser data will erase it.

Use **Profile → Download my data** to keep a backup, and **Restore from a backup** to load it again.

## Good to know

- **Food values are typical estimates** for one portion, not lab-tested figures. Oil and ghee vary a lot between kitchens, so your real intake may differ.
- **AI output can be wrong.** Always check AI-estimated nutrition values before saving a custom food.
- **Groq models change.** Groq has retired several free models during 2026. The app tries `openai/gpt-oss-20b`, then `openai/gpt-oss-120b`, then `qwen/qwen3.8-27b`. If all stop working, update the `MODELS` list near the top of `app.py`.

## Author

Built by **Riaz ud Din**.
Connect on [LinkedIn](https://www.linkedin.com/in/riaz-ud-din-0918a3271/).

If you find this project useful, please give it a ⭐ on GitHub.
