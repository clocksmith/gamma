from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

for face, name in [("Reg", "Arial"), ("Bold", "Arial Bold")]:
    pdfmetrics.registerFont(
        TTFont(face, "/System/Library/Fonts/Supplemental/" + name + ".ttf")
    )
c = canvas.Canvas("output/pdf/protocol.pdf", pagesize=(612, 792), invariant=1)
c.setTitle("Can a short weight program earn its place?")
ink = "#132D39"
teal = "#006658"


def put(x, y, s, font="Reg", pt=10, col=ink):
    c.setFont(font, pt)
    c.setFillColor(HexColor(col))
    c.drawString(x, y, s)


def bar(y):
    c.setStrokeColor(HexColor("#ABCAC2"))
    c.line(40, y, 572, y)


put(40, 753, "SELF-TRANSFORM    /    CPU STUDY     01", "Bold", 10, teal)
put(442, 753, "12 DEC 2026     •     1 / 1", "Bold", 9, teal)
bar(742)
put(40, 708, "Can a short weight program earn its place?", "Bold", 24)
y = 685


def para(body):
    global y
    for line in simpleSplit(body, "Reg", 11.2, 530):
        put(40, y, line, pt=11.2)
        y -= 15.6
    y -= 7


def section(num, heading):
    global y
    y -= 4
    bar(y)
    y -= 19
    put(40, y, num, "Bold", 12, teal)
    put(70, y, heading, "Bold", 13)
    y -= 18


para(
    "Start from one frozen character model. Advance only if undo is compact, two specialists improve real decisions, and earlier skills survive. Stop at the first failed gate. No GPU, paid calls or changes to prior studies."
)
section("01", "Store the program and reverse every edit")
para(
    "Use 729 two-character contexts × 27 outputs. Store signed 16-bit log weights in units of 1/256. A four-byte instruction selects one row, a prefix, a suffix or all rows and offsets one output or transfers equal and opposite amounts between two. Limit each offset to one log unit. Reject overflow before writing."
)
para(
    "Cap at 48 instructions plus an eight-byte header. Require ≤1/16 of a full weight snapshot. No dense undo log. Undo from the packet alone, in reverse order. Verify every intermediate state and final bytes. Time warmed apply, undo, copy-out and copy-back separately. Report touched-value bytes and timing even if slower."
)
section("02", "Test German and Spanish specialists on unseen sentences")
para(
    "Fit the mixed model to 200,000 training positions per language, including English. Use Universal Dependencies 2.15, lowercase folded a–z plus space. Use a smoothed trigram model. Require untouched development accuracy between 15% and 75% in both target languages. Seal 384 fresh test sentences per language before choosing programs."
)
para(
    "Compare untouched, fixed ranked edits, greedy composition and a full task-specific smoothed trigram adapter. Each search gets the same 100,000 support labels and 24,576 validation positions per language, eight candidates, eight validation calls and a five-second CPU ceiling per specialist. Select by target validation accuracy subject to the retention cap. Log corrections, regressions and actual costs."
)
para(
    "Require top-1 accuracy gains ≥1 percentage point over untouched and ≥0.25 points over fixed, with positive paired lower bounds for both. Resample 32 blocks of 12 sentences 20,000 times, using the 1.25th percentile. Allow ≤0.5 points behind the adapter and ≤1 point damage on each other language. Both specialists must pass."
)
section("03", "Only after both wins, test learning how to choose")
para(
    "Seal fresh streams first. B and C both reselect programs after every switch. B freezes its learned selection rule. Only C updates that rule. Match checkpoint, order, vocabulary and compute. Include a fixed-rule online learner with adaptive statistics. Test eight switches per stream across 48 paired streams."
)
para(
    "Score the first 128 decisions per shift and prior-task retention. Require C to beat both controls by ≥1 point with positive paired lower bounds, ≤1 point retention loss, and a larger advantage on the last four shifts than the first four. Freeze the detailed selector and independent score before new data are opened."
)
print("bottom", y)
assert y > 36
bar(41)
put(
    40,
    24,
    "Decision unit   /   next character, including spaces                  Evidence unit   /   sentence block",
    "Bold",
    9,
    teal,
)
c.save()
