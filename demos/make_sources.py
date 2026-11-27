"""Build the fictional, extractable PDF and CSV fixtures."""
import csv
import textwrap
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
HR = ROOT / "shore-people" / "docs"
FLEET = ROOT / "fleet-spares" / "docs"

LEAVE = [
    ("Annual leave entitlement", "The annual leave entitlement for permanent shore staff is 22 working days per full calendar year."),
    ("Annual leave notice", "Annual leave requests of five or more working days must be filed at least 14 calendar days before the first day away."),
    ("Annual leave carryover", "Annual leave carryover is limited to five unused days and expires on 31 March of the following year."),
    ("Sick leave notification", "Sick leave notification must reach the employee's line manager by 09:30 local time on the first day of absence."),
    ("Medical certificate", "Sick leave lasting three consecutive working days requires a medical certificate within two working days after returning."),
    ("Bereavement leave", "Bereavement leave provides four paid working days for the death of an immediate family member."),
    ("Leave coverage", "The line manager must confirm handover coverage before approving annual leave for more than ten working days."),
]
HYBRID = [
    ("Hybrid schedule", "The standard hybrid schedule allows up to two remote workdays each week for eligible shore staff."),
    ("Schedule approval", "The hybrid schedule requires approval from the line manager before an employee changes their agreed remote days."),
    ("Equipment reimbursement", "Equipment reimbursement is capped at USD 180 per calendar year for an approved monitor, keyboard, or headset."),
    ("Claim evidence", "Equipment reimbursement claims require an itemized receipt submitted to People Operations within 30 calendar days of purchase."),
    ("Network security", "Hybrid schedule participants must use the company VPN for every connection to the document system outside the office."),
    ("Remote outage", "If a remote-work outage lasts more than 45 minutes, the employee must message their line manager and agree on alternate duties."),
    ("Trial period", "A new hybrid schedule is reviewed after a 60-calendar-day trial period."),
]
TERMS = [
    ("Quotation validity", "Quotation validity for standard Meridian spares is 15 calendar days from the supplier's issue date."),
    ("Priority freight", "Priority freight dispatches within two business days after procurement approval for in-stock orders."),
    ("Priority freight exclusions", "Priority freight excludes oversized crates weighing above 80 kilograms."),
    ("Vendor returns", "Vendor returns require a return authorization number within ten calendar days of receipt."),
    ("Vendor return condition", "Vendor returns are accepted only in unopened packaging with the original batch label attached."),
    ("Storage temperature", "Storage temperature for sealed elastomer parts must remain between 10 and 28 degrees Celsius."),
    ("Procurement approval", "Procurement approval by the duty buyer is required before placing any order over USD 750."),
    ("Delivery evidence", "A delivery discrepancy must be reported within two business days with a packing slip and photographs."),
    ("Supplier replacement", "A supplier replacement for a confirmed short shipment is dispatched within five business days of claim approval."),
]


def pdf(path, title, entries):
    doc = canvas.Canvas(str(path), pagesize=A5, invariant=1)
    doc.setTitle(title)
    doc.setAuthor("ForgeAI fictional demo")
    width, height = A5
    for index, (heading, paragraph) in enumerate(entries, 1):
        doc.setFillColor(colors.HexColor("#033f63"))
        doc.rect(0, height - 94, width, 94, fill=1, stroke=0)
        doc.setFillColor(colors.white)
        doc.setFont("Helvetica-Bold", 17)
        doc.drawString(34, height - 59, title)
        doc.setFillColor(colors.HexColor("#28666e"))
        doc.setFont("Helvetica-Bold", 13)
        doc.drawString(34, height - 145, heading)
        doc.setFillColor(colors.HexColor("#16303b"))
        doc.setFont("Helvetica", 12)
        for row, line in enumerate(textwrap.wrap(paragraph, width=53)):
            doc.drawString(34, height - 184 - (18 * row), line)
        doc.setFillColor(colors.HexColor("#67756f"))
        doc.setFont("Helvetica", 9)
        doc.drawString(34, 37, f"Fictional training material   /   {index:02d}")
        doc.showPage()
    doc.save()


def create():
    pdf(HR / "leave-policy.pdf", "Shore leave policy", LEAVE)
    pdf(HR / "hybrid-work.pdf", "Hybrid work standard", HYBRID)
    pdf(FLEET / "supplier-terms.pdf", "Supplier terms", TERMS)
    with (FLEET / "spare-catalogue.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["SKU", "Item", "Unit price USD", "Stock at snapshot", "Lead time business days", "Supplier"])
        writer.writerows([
            ("MVR-204", "Sea-water pump seal", 48, 21, 3, "Kelp Ridge Supply"),
            ("MVR-308", "Duplex strainer gasket", 64, 16, 4, "Northwake Marine"),
            ("MVR-510", "Fuel water separator", 129, 8, 6, "Kelp Ridge Supply"),
            ("MVR-544", "Deck pressure gauge", 76, 12, 2, "Bight Components"),
            ("MVR-671", "Cooling loop coupler", 34, 27, 2, "Bight Components"),
            ("MVR-725", "Deck hose nozzle", 58, 9, 5, "Northwake Marine"),
            ("MVR-811", "Elastomer sleeve", 31, 11, 4, "Kelp Ridge Supply"),
            ("MVR-920", "Bilge coupling insert", 39, 20, 3, "Bight Components"),
        ])


if __name__ == "__main__":
    create()
