from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, Image, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.graphics.shapes import Drawing, Circle, String
from reportlab.graphics import renderPDF
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings
from io import BytesIO
import qrcode
import uuid
from datetime import datetime
import os

def generate_payment_invoice(payment, logo_path):
    """Creates a premium enterprise invoice with perfect alignment."""
    
    buffer = BytesIO()
    file_name = f"invoices/{payment.PaymentRef}_enterprise.pdf"

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=120,
        bottomMargin=70
    )

    story = []
    styles = getSampleStyleSheet()

    TITLE = ParagraphStyle("TITLE", fontSize=26, fontName="Helvetica-Bold", textColor="#0A2342", alignment=1)
    TEXT = styles["Normal"]
    BOLD = ParagraphStyle("BOLD", parent=TEXT, fontName="Helvetica-Bold")

    # ============================
    # HEADER
    # ============================
    def draw_header(canvas, doc):
        canvas.saveState()

        canvas.setFillColor(colors.HexColor("#A10D0D"))
        canvas.rect(0, A4[1] - 80, A4[0], 80, fill=1)

        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 24)
        canvas.drawString(40, A4[1] - 48, "PREMIER RECORD")

        canvas.setFont("Helvetica", 12)
        canvas.drawString(40, A4[1] - 65, "Royalty Payment Invoice")

        canvas.restoreState()

    # ============================
    # FOOTER
    # ============================
    def draw_footer(canvas, doc):
        canvas.saveState()
        footer_text = "Premier Record • www.premierrecord.com • support@premierrecord.com"
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.HexColor("#444444"))
        canvas.drawCentredString(A4[0] / 2, 35, footer_text)
        canvas.restoreState()

    # ============================
    # WATERMARK
    # ============================
    def draw_watermark(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 65)
        canvas.setFillColorRGB(0.9, 0.9, 0.9, alpha=0.12)
        canvas.drawCentredString(A4[0] / 2, A4[1] / 2, "PREMIER RECORD")
        canvas.restoreState()

    # ============================
    # OPTIONAL LOGO (TOP RIGHT)
    # ============================
    try:
        logo = Image(logo_path, width=140, height=60)
        logo.hAlign = 'RIGHT'
        story.append(logo)
        story.append(Spacer(1, 20))
    except:
        pass

    # ============================
    # TITLE
    # ============================
    story.append(Paragraph("INVOICE", TITLE))
    story.append(Spacer(1, 20))

    story.append(Paragraph("", TITLE ))
    story.append(Spacer(1, 20))

    # ============================
    # METADATA TABLE
    # ============================
    security_code = uuid.uuid4().hex[:10].upper()

    metadata = [
        ["Invoice No.", payment.PaymentRef],
        ["Security Code", security_code],
        ["Version", "Enterprise v1.0"],
        ["Generated On", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
    ]

    metadata_tbl = Table(metadata, colWidths=[150, 300])
    metadata_tbl.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#F1F1F1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
    ]))

    story.append(metadata_tbl)
    story.append(Spacer(1, 20))

    # ============================
    # INVOICE DETAILS TABLE (OWN ROW)
    # ============================
    details_table = [
        ["Artist Name:", payment.ArtistName],
        ["Quarter:", payment.Quarter],
        ["Payment Date:", payment.PaymentDate.strftime("%Y-%m-%d")],
        ["Amount Paid:", f"(NGN){float(payment.AmountPaid):,.2f}"],
        ["Remaining Balance:", f"(NGN){float(payment.RemainingBalance):,.2f}"],
        ["Paid By:", payment.PaidBy],
        ["Status:", payment.Status],
    ]

    details_tbl = Table(details_table, colWidths=[150, 300])
    details_tbl.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#FBF9F4")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
    ]))

    story.append(details_tbl)
    story.append(Spacer(1, 40))

    # ============================
    # QR CODE (LEFT) + SIGNATURE (RIGHT)
    # ============================
    qr = qrcode.make(f"InvoiceRef:{payment.PaymentRef}|Security:{security_code}")
    qr_buffer = BytesIO()
    qr.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    qr_img = Image(qr_buffer, width=120, height=120)

    signature_section = [
        [Paragraph("Approved By:", BOLD)],
        [Spacer(1, 30)],
        [Paragraph("______________________________", TEXT)],
        [Paragraph("Premier Record Finance Lead", TEXT)],
    ]

    sig_tbl = Table(signature_section, colWidths=[200])

    qr_sig_table = Table([[qr_img, sig_tbl]], colWidths=[150, 300])
    qr_sig_table.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))

    story.append(qr_sig_table)
    #story.append(Spacer(1, 50))

    # ============================
    # SEAL BELOW
    # ============================
    seal = Drawing(100, 100)
    
    # seal.add(String(50, 50, "PREMIER", fontSize=14, fontName="Helvetica-Bold", textAnchor="middle"))
    # seal.add(String(50, 32, "RECORD", fontSize=10, fontName="Helvetica", textAnchor="middle"))
    # seal.add(String(50, 14, "AUTHORISED", fontSize=8, fontName="Helvetica", textAnchor="middle"))

    story.append(seal)

    # ============================
    # BUILD PDF
    # ============================
    pdf.build(
        story,
        onFirstPage=lambda c, d: (draw_header(c, d), draw_watermark(c, d)),
        onLaterPages=lambda c, d: (draw_footer(c, d), draw_watermark(c, d))
    )

    buffer.seek(0)
    default_storage.save(file_name, ContentFile(buffer.getvalue()))

    return default_storage.url(file_name)
