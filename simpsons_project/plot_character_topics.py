"""Regenerate Figure 1. Place this script alongside analysis.py and run it with Python.

Inputs in results/: analysis_results.xlsx and character_topic_percent.csv.
Output: results/character_topic_dist.pdf.
Requires openpyxl, reportlab, and a TeX installation with kpsewhich and URW Helvetica.
"""
import csv
from pathlib import Path
from subprocess import check_output

from openpyxl import load_workbook
from reportlab.lib.colors import CMYKColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas


RESULTS = Path(__file__).resolve().parent / "results"
CHARACTERS = ["Skinner", "Flanders", "Mr. Burns", "Moe"]
# Legend order, CMYK fill, and whether the fill needs a white label.
TOPICS = [
    ("Everyday Conversation", (.93, .66, .19, .36), True),
    ("Social Life", (.36, .015, .16, .03), False),
    ("Conflict/Safety", (.10, .73, .63, .28), True),
    ("Business/Finance", (0, .24, .63, .01), False),
    ("School/Education", (.74, .22, .49, .24), True),
    ("Religion/Faith", (.39, .44, .03, .04), False),
    ("Food", (0, .055, .23, 0), False),
]
BLACK = CMYKColor(0, 0, 0, 1)
WHITE = CMYKColor(0, 0, 0, 0)
GRAY = CMYKColor(0, 0, 0, .70)


def load_counts():
    book = load_workbook(RESULTS / "analysis_results.xlsx", read_only=True, data_only=True)
    try:
        header, *rows = book["Counts by character"].values
        counts = {name: dict(zip(header[1:], values)) for name, *values in rows}
    finally:
        book.close()
    with (RESULTS / "character_topic_percent.csv").open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            name = row["character"]
            total = sum(counts[name].values())
            for topic, _, _ in TOPICS:
                if round(100 * counts[name][topic] / total, 1) != float(row[topic]):
                    raise ValueError(f"Count and percentage disagree for {name}: {topic}")
    return counts


def generate():
    counts = load_counts()
    for alias, stem in [("Regular", "uhvr8a"), ("Bold", "uhvb8a")]:
        afm, pfb = [check_output(["kpsewhich", f"{stem}.{ext}"], text=True).strip()
                    for ext in ("afm", "pfb")]
        face = pdfmetrics.EmbeddedType1Face(afm, pfb)
        pdfmetrics.registerTypeFace(face)
        pdfmetrics.registerFont(pdfmetrics.Font(alias, face.name, "WinAnsiEncoding"))

    width, height = 504, 235
    canvas = Canvas(str(RESULTS / "character_topic_dist.pdf"), pagesize=(width, height),
                    initialFontName="Regular", enforceColorSpace="CMYK")
    title = "Dialogue Topics by Character"
    canvas.setTitle(title)

    def text(label, x, y, size=9.3, font="Regular", align="left", color=BLACK):
        canvas.setFillColor(color)
        canvas.setFont(font, size)
        draw = {"left": canvas.drawString, "center": canvas.drawCentredString,
                "right": canvas.drawRightString}
        draw[align](x, y, label)

    def line(x1, y1, x2, y2, color=GRAY, thickness=.56):
        canvas.setStrokeColor(color)
        canvas.setLineWidth(thickness)
        canvas.line(x1, y1, x2, y2)

    def rect(x, y, w, h, fill):
        canvas.setFillColor(CMYKColor(*fill))
        canvas.rect(x, y, w, h, fill=1, stroke=0)

    text(title, width / 2, height - 17, 14.5, "Bold", "center")
    for index, group in enumerate([TOPICS[:4], TOPICS[4:]]):
        widths = [10 + pdfmetrics.stringWidth(topic, "Regular", 9.3) for topic, _, _ in group]
        gap = 15
        x = (width - sum(widths) - gap * (len(group) - 1)) / 2
        y = height - 33 - index * 13
        for (topic, fill, _), label_width in zip(group, widths):
            rect(x, y, 7, 7, fill)
            text(topic, x + 10, y)
            x += label_width + gap

    left, right, half_height = 65, 491, 7.7
    canvas.saveState()
    canvas.translate(15, 101)
    canvas.rotate(90)
    text("Character", 0, 0, align="center")
    canvas.restoreState()

    for name, y in zip(CHARACTERS, [155, 119, 83, 47]):
        text(name, left - 5, y - 3.2, 9.5, align="right")
        data = counts[name]
        total = sum(data.values())
        cumulative = 0
        outside = []
        for index, (topic, fill, dark) in enumerate(TOPICS):
            count = data[topic]
            label = f"{100 * count / total:.1f}%"
            start = left + (right - left) * cumulative / total
            segment = (right - left) * count / total
            middle = start + segment / 2
            rect(start, y - half_height, segment, 2 * half_height, fill)
            if index:
                line(start, y - half_height, start, y + half_height, WHITE, .5)
            if segment >= pdfmetrics.stringWidth(label, "Bold", 9.3) + 4.6:
                text(label, middle, y - 2.85, 9.3, "Bold", "center", WHITE if dark else BLACK)
            else:
                outside.append((label, middle, pdfmetrics.stringWidth(label, "Regular", 9.3) / 2))
            cumulative += count

        # Separate narrow-segment labels, then fit them inside the right edge.
        centers = [middle for _, middle, _ in outside]
        for i in range(1, len(outside)):
            centers[i] = max(centers[i], centers[i - 1] + outside[i - 1][2] + outside[i][2] + 5)
        for i in reversed(range(len(outside))):
            end = right + 8 if i == len(outside) - 1 else centers[i + 1] - outside[i + 1][2] - 5
            centers[i] = min(centers[i], end - outside[i][2])
        for (label, middle, _), x in zip(outside, centers):
            top = y + half_height
            line(middle, top, middle, top + 2)
            line(middle, top + 2, x, top + 7.2)
            text(label, x, top + 9, align="center")

    line(left, 32, right, 32)
    for percent in (0, 25, 50, 75, 100):
        x = left + (right - left) * percent / 100
        line(x, 32, x, 29)
        text(f"{percent}%", x, 20, align="center")
    text("Share of each character's lines", right, 5, align="right")
    canvas.showPage()
    canvas.save()


if __name__ == "__main__":
    generate()
