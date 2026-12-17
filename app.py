"""SportRadar Event Explorer - Streamlit app.  Run: streamlit run app.py
Run `python etl.py` (or `python etl.py --json sample_competitions.json`) first."""
import os
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="SportRadar Event Explorer", page_icon="🎾", layout="wide")
DB = os.path.join(os.path.dirname(os.path.abspath("\\Users\\rucha\\Downloads\\1AugDA-BA-batch\\SportsRadar\\etl.py")), "sportradar.db")


@st.cache_data
def q(sql, params=()):
    con = sqlite3.connect(DB)
    try:
        return pd.read_sql(sql, con, params=params)
    finally:
        con.close()


def db_ready():
    if not os.path.exists(DB):
        return False
    con = sqlite3.connect(DB)
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        return {"Categories", "Competitions"} <= names and con.execute("SELECT COUNT(*) FROM Competitions").fetchone()[0] > 0
    finally:
        con.close()


if not db_ready():
    st.error(f"No data found in {DB}. Run `python etl.py` (or `python etl.py --json sample_competitions.json`) "
             "from the project folder first, then refresh this page.")
    st.stop()

df = q("""SELECT co.competition_id, co.competition_name, co.parent_id, co.type, co.gender,
                 co.category_id, ca.category_name
          FROM Competitions co JOIN Categories ca ON ca.category_id = co.category_id""")
df["type"] = df["type"].fillna("group")
df["gender"] = df["gender"].fillna("group")
df["level"] = df["parent_id"].isna().map({True: "Parent (tournament)", False: "Event (child)"})

st.title("🎾 SportRadar Event Explorer")
st.caption("Competition hierarchy, types and categories loaded from the Sportradar Tennis API")

# ---------------- sidebar filters
st.sidebar.header("Filters")
cats = st.sidebar.multiselect("Category", sorted(df.category_name.unique()))
types = st.sidebar.multiselect("Type", sorted(df["type"].unique()))
genders = st.sidebar.multiselect("Gender", sorted(df.gender.unique()))
search = st.sidebar.text_input("Search competition name")
f = df.copy()
if cats:
    f = f[f.category_name.isin(cats)]
if types:
    f = f[f["type"].isin(types)]
if genders:
    f = f[f.gender.isin(genders)]
if search:
    f = f[f.competition_name.str.contains(search, case=False, na=False)]

tab1, tab2, tab3, tab4 = st.tabs(["Dashboard", "Hierarchy explorer", "Category analysis", "Data & SQL"])

# ---------------- Dashboard
with tab1:
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Competitions", f"{len(f):,}")
    k2.metric("Categories", f.category_name.nunique())
    k3.metric("Parent tournaments", int(f.parent_id.isna().sum()))
    k4.metric("Child events", int(f.parent_id.notna().sum()))
    a, b = st.columns(2)
    t = f["type"].value_counts().reset_index()
    a.plotly_chart(px.pie(t, names="type", values="count", hole=.4, title="Events by type"))
    g = f["gender"].value_counts().reset_index()
    b.plotly_chart(px.pie(g, names="gender", values="count", hole=.4, title="Events by gender"))
    c = f.groupby("category_name").size().reset_index(name="competitions").sort_values("competitions")
    st.plotly_chart(px.bar(c, x="competitions", y="category_name", orientation="h", title="Competitions per category"))

# ---------------- Hierarchy explorer
with tab2:
    st.subheader("Navigate tournament → events")
    parents = df[df.parent_id.isna()].sort_values("competition_name")
    pcat = st.selectbox("Category", ["All"] + sorted(parents.category_name.unique()))
    if pcat != "All":
        parents = parents[parents.category_name == pcat]
    if parents.empty:
        st.info("No tournaments for this selection.")
    else:
        choice = st.selectbox("Tournament", parents.competition_name)
        pid = parents.loc[parents.competition_name == choice, "competition_id"].iloc[0]
        kids = df[df.parent_id == pid][["competition_id", "competition_name", "type", "gender"]]
        st.write(f"**{choice}**  ·  ID `{pid}`  ·  {len(kids)} events")
        st.dataframe(kids, hide_index=True)
    st.subheader("Events by tournament")
    sizes = (df[df.parent_id.notna()].groupby("parent_id").size().rename("events").reset_index()
             .merge(df[["competition_id", "competition_name"]], left_on="parent_id", right_on="competition_id"))
    st.plotly_chart(px.bar(sizes.sort_values("events", ascending=False).head(15), x="competition_name", y="events",
                           title="Tournaments with the most events"))

# ---------------- Category analysis
with tab3:
    st.subheader("Type × gender by category")
    m = f[f["type"] != "group"].groupby(["category_name", "gender", "type"]).size().reset_index(name="n")
    if m.empty:
        st.info("No data for the current filters.")
    else:
        st.plotly_chart(px.bar(m, x="category_name", y="n", color="type", facet_col="gender",
                               title="Singles / doubles / mixed events"))
        heat = m.pivot_table(index="category_name", columns="type", values="n", aggfunc="sum", fill_value=0)
        st.plotly_chart(px.imshow(heat, text_auto=True, aspect="auto", color_continuous_scale="Blues",
                                  title="Heatmap: category vs event type"))

# ---------------- Data & SQL
with tab4:
    st.subheader("Filtered data")
    st.dataframe(f.drop(columns=["level"]), hide_index=True)
    st.download_button("Download CSV", f.to_csv(index=False), "competitions_filtered.csv", "text/csv")
    st.subheader("Run a read-only SQL query")
    sql = st.text_area("SQL", "SELECT category_id, category_name FROM Categories LIMIT 10")
    if st.button("Run"):
        if sql.strip().lower().startswith("select"):
            try:
                st.dataframe(q(sql))
            except Exception as e:
                st.error(str(e))
        else:
            st.warning("Only SELECT statements are allowed.")
