"""Answers the four project questions from the loaded database and writes findings.md.
Run AFTER `python etl.py` (with your real API data):   python findings.py"""
import os
import sqlite3

import pandas as pd

HERE = os.path.dirname(os.path.abspath("https://api.sportradar.com/tennis/{trial}/v3/{eng}/competitions.json"))
DB = os.path.join(HERE, "sportradar.db")
if not os.path.exists(DB):
    raise SystemExit("sportradar.db not found. Run `python etl.py` first.")

con = sqlite3.connect(DB)
q = lambda s: pd.read_sql(s, con)
total = q("SELECT COUNT(*) n FROM Competitions").n[0]
if total == 0:
    raise SystemExit("Competitions table is empty. Run `python etl.py` first.")
pct = lambda a, b: f"{100 * a / b:.1f}%"
out = []

# ---------------------------------------------------------------- Q1 categories
cat = q("""SELECT ca.category_name, COUNT(*) n FROM Competitions co
           JOIN Categories ca ON ca.category_id = co.category_id
           GROUP BY ca.category_name ORDER BY n DESC""")
top = cat.head(5)
out.append("## 1. Which categories have the most competitions?")
out.append(f"The database holds {total:,} competitions across {len(cat)} categories. "
           f"The largest category is {cat.category_name[0]} with {cat.n[0]:,} competitions "
           f"({pct(cat.n[0], total)} of all). The top five are: "
           + ", ".join(f"{r.category_name} ({r.n:,})" for r in top.itertuples())
           + f", which together account for {pct(top.n.sum(), total)} of competitions. "
           f"The smallest category is {cat.category_name.iloc[-1]} with {cat.n.iloc[-1]:,}.")

# ---------------------------------------------------------------- Q2 type / gender
typ = q("SELECT COALESCE(type,'(none)') k, COUNT(*) n FROM Competitions GROUP BY type ORDER BY n DESC")
gen = q("SELECT COALESCE(gender,'(none)') k, COUNT(*) n FROM Competitions GROUP BY gender ORDER BY n DESC")
ev = q("SELECT type, gender FROM Competitions WHERE type IS NOT NULL AND gender IS NOT NULL")
out.append("\n## 2. Split between singles, doubles and mixed, and between men and women")
out.append("By type (all rows): " + ", ".join(f"{r.k} {r.n:,} ({pct(r.n, total)})" for r in typ.itertuples()) + ".")
out.append("By gender (all rows): " + ", ".join(f"{r.k} {r.n:,} ({pct(r.n, total)})" for r in gen.itertuples()) + ".")
if len(ev):
    ct = pd.crosstab(ev.gender, ev.type)
    out.append(f"Considering only the {len(ev):,} events that have both a type and a gender "
               "(parent tournaments have neither), the cross-tabulation is:\n\n" + ct.to_markdown())
    if "singles" in ct.columns and "doubles" in ct.columns:
        s, d = ct["singles"].sum(), ct["doubles"].sum()
        out.append(f"\nSingles events outnumber doubles events {s:,} to {d:,}." if s > d else
                   f"\nDoubles events ({d:,}) are at least as common as singles events ({s:,}).")
    if "men" in ct.index and "women" in ct.index:
        m, w = ct.loc["men"].sum(), ct.loc["women"].sum()
        out.append(f"Men's events total {m:,} versus {w:,} women's events ({pct(w, m + w)} women).")

# ---------------------------------------------------------------- Q3 tournaments
par = q("""SELECT p.competition_name, COUNT(ch.competition_id) events FROM Competitions p
           LEFT JOIN Competitions ch ON ch.parent_id = p.competition_id
           WHERE p.parent_id IS NULL GROUP BY p.competition_id, p.competition_name
           ORDER BY events DESC, p.competition_name""")
out.append("\n## 3. Which tournaments have the most events?")
if par.empty:
    out.append("No top-level tournaments were found.")
else:
    with_kids = par[par.events > 0]
    out.append(f"There are {len(par):,} top-level competitions (no parent). "
               f"The one with the most events is {par.competition_name[0]} with {par.events[0]} events. "
               "Top five: " + ", ".join(f"{r.competition_name} ({r.events})" for r in par.head(5).itertuples())
               + f". On average a tournament that has events contains {with_kids.events.mean():.1f} of them "
               f"(median {with_kids.events.median():.0f})." if len(with_kids) else
               f"There are {len(par):,} top-level competitions but none has child events.")

# ---------------------------------------------------------------- Q4 data quality
orph = q("""SELECT COUNT(*) n FROM Competitions co LEFT JOIN Competitions p ON p.competition_id = co.parent_id
            WHERE co.parent_id IS NOT NULL AND p.competition_id IS NULL").n[0]""".replace('").n[0]', '"').strip()) if False else \
       q("""SELECT COUNT(*) n FROM Competitions co LEFT JOIN Competitions p ON p.competition_id = co.parent_id
            WHERE co.parent_id IS NOT NULL AND p.competition_id IS NULL""").n[0]
kids = q("SELECT COUNT(*) n FROM Competitions WHERE parent_id IS NOT NULL").n[0]
no_type = q("SELECT COUNT(*) n FROM Competitions WHERE parent_id IS NOT NULL AND type IS NULL").n[0]
no_gen = q("SELECT COUNT(*) n FROM Competitions WHERE parent_id IS NOT NULL AND gender IS NULL").n[0]
dup = q("SELECT COUNT(*) n FROM (SELECT competition_name FROM Competitions GROUP BY competition_name HAVING COUNT(*)>1)").n[0]
unk = q("SELECT COUNT(*) n FROM Categories WHERE category_name = 'Unknown'").n[0]
childless = int((par.events == 0).sum()) if not par.empty else 0
out.append("\n## 4. Data-quality checks")
rows = [("Child events (have a parent)", f"{kids:,}"),
        ("Orphaned parent references (parent_id not in table)", f"{orph:,}"),
        ("Child events with missing type", f"{no_type:,}"),
        ("Child events with missing gender", f"{no_gen:,}"),
        ("Top-level competitions with no events", f"{childless:,}"),
        ("Competition names that appear more than once", f"{dup:,}"),
        ("Categories with unknown name", f"{unk:,}")]
out.append(pd.DataFrame(rows, columns=["Check", "Result"]).to_markdown(index=False))
issues = [t for t, v in [("orphaned parent references", orph), ("child events with no type", no_type),
                         ("child events with no gender", no_gen), ("duplicate names", dup)] if v]
out.append("\nSummary: " + (("issues found: " + ", ".join(issues) + ". These were left unchanged in the database and "
                             "excluded or labelled as '(none)' in the charts.") if issues else
                            "no missing types, missing genders or orphaned parents were found; the data is consistent."))

text = "\n".join(out)
print(text)
open(os.path.join(HERE, "findings.md"), "w", encoding="utf-8").write("# Findings\n\n" + text + "\n")
print("\nSaved findings.md")