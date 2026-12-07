"""Draw assets/architecture.png.  Run: uv run --no-project --with matplotlib python assets/make_diagram.py assets/architecture.png"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

out = sys.argv[1]
fig, ax = plt.subplots(figsize=(17, 9.6), dpi=150)
ax.set_xlim(0, 170); ax.set_ylim(-24, 72); ax.axis("off")

INK, MUTED = "#1f2933", "#52606d"
HOST_FILL, BOX_FILL, CONT_FILL = "#eef2f7", "#ffffff", "#e8f4fd"

def box(x, y, w, h, title, lines, fill=BOX_FILL, edge=INK, ls="-", lw=1.4, tsize=13):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                fc=fill, ec=edge, lw=lw, ls=ls))
    ax.text(x + w/2, y + h - 3.2, title, ha="center", va="center", fontsize=tsize, weight="bold", color=INK)
    ax.text(x + w/2, y + h - 6.5, "\n".join(lines), ha="center", va="top", fontsize=9.2, color=MUTED, linespacing=1.45)

def arrow(x1, x2, y, label):
    ax.annotate("", xy=(x2, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.6, mutation_scale=16))
    ax.text((x1+x2)/2, y + 1.6, label, ha="center", va="bottom", fontsize=8.6, color=INK,
            bbox=dict(fc="white", ec="none", pad=1.2))

ax.text(85, 69, "Palmer Penguins ETL pipeline: architecture", ha="center", fontsize=16, weight="bold", color=INK)

# Host (left): input
box(2, 18, 23, 38, "Host: data/", ["penguins.csv", "CSV, 344 rows, 8 columns", "missing values = NA", "", "source: palmerpenguins", "(Horst, Hill & Gorman)", "", "mounted read-only at", "/app/data"], fill=HOST_FILL)

# Container boundary
ax.add_patch(FancyBboxPatch((34, 6), 98, 56, boxstyle="round,pad=0.4,rounding_size=2",
                            fc=CONT_FILL, ec="#2b6cb0", lw=1.8, ls=(0, (6, 4))))
ax.text(83, 58.5, "Docker container: image penguins-etl (python:3.13-slim + pandas + pymongo)", ha="center",
        fontsize=11.5, weight="bold", color="#2b6cb0")
ax.text(83, 11, "run:   python -m penguins_etl.pipeline\ntests: pytest (docker run --entrypoint pytest)",
        ha="center", fontsize=8.6, color="#2b6cb0", family="monospace", va="center")

box(38, 18, 20, 36, "Extract", ["extract.py", "", "read CSV with pandas", "NA -> missing value", "check 8 required", "columns are present"])
box(70, 18, 26, 36, "Transform", ["transform.py", "", "1. fix data types", "2. remove duplicates", "3. reject rows with missing", "   or invalid body mass", "4. fill missing sex: unknown", "5. add body_mass_kg (g/1000)", "6. average mass by", "   species + island"])
box(108, 18, 19, 36, "Load", ["load.py", "write CSVs", "", "load_db.py", "replace Mongo", "collections", "", "pipeline.py", "run metrics JSON"])

# Host (right): output
box(144, 18, 24, 38, "Host: output/", ["persists after the", "container exits", "", "mass_by_species_island.csv", "penguins_clean.csv", "run_metrics.json", "", "mounted read-write at", "/app/output"], fill=HOST_FILL)

y = 36
arrow(25.6, 37.4, y, "CSV\n(bind mount)")
arrow(58.6, 69.4, y, "DataFrame\n344 raw rows")
arrow(96.6, 107.4, y, "2 DataFrames\nclean + summary")
arrow(127.6, 143.4, y, "CSV + JSON\n(bind mount)")

ax.text(13.5, 14.5, "host machine", ha="center", fontsize=9, style="italic", color=MUTED)
ax.text(156, 14.5, "host machine", ha="center", fontsize=9, style="italic", color=MUTED)
# External service: MongoDB Atlas (optional, below the container)
box(102, -22, 31, 17, "MongoDB Atlas (cloud)", ["database penguins_etl", "penguins_clean (342 docs)", "mass_by_species_island (5 docs)"],
    fill="#f0faf3", edge="#2f855a", ls=(0, (4, 3)))
ax.annotate("", xy=(117.5, -4.6), xytext=(117.5, 17.4),
            arrowprops=dict(arrowstyle="-|>", color="#2f855a", lw=1.6, ls="--", mutation_scale=16))
ax.text(116, -0.5, "JSON documents via pymongo\n(only if MONGODB_ATLAS_* set)", ha="right", va="center", fontsize=8.6,
        color="#2f855a", bbox=dict(fc="white", ec="none", pad=1.2))
ax.text(60, -10, "credentials: env vars\n-e MONGODB_ATLAS_URL/USER/PWD\nor --env-file .env", ha="center", va="center",
        fontsize=8.6, color=MUTED, bbox=dict(fc="white", ec="#9aa5b1", boxstyle="round,pad=0.5"))
ax.annotate("", xy=(60, 5.4), xytext=(60, -5),
            arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.2, ls=":", mutation_scale=12))

fig.savefig(out, bbox_inches="tight", facecolor="white")
