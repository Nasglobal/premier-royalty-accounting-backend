import pandas as pd
from io import BytesIO
import openpyxl
from django.db import connection, OperationalError
from openpyxl.styles import Font,PatternFill
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Frame, PageTemplate
from reportlab.lib.units import inch
from reportlab.platypus.flowables import PageBreak,Spacer
from reportlab.lib.colors import black, gray,lightgrey,white,lightblue,red,yellow,green,lightgreen,lightyellow,pink
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from datetime import datetime
from PyPDF2 import PdfReader, PdfWriter
from reportlab.lib.enums import TA_CENTER, TA_LEFT , TA_RIGHT
from reportlab.graphics.shapes import Drawing, Line
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Frame, PageTemplate
import unicodedata
from django.db.models import Q,Sum, OuterRef, Subquery
from .models import Artists, BoomPlayRecordRoyalty,FiftyOneLexRecordRoyalty,IODARecordRoyalty,TuneAfriqueRecordRoyalty,KSEVENRecordRoyalty,Quater,ArtistsMapping,ArtistsDeductions,ArtistsTotalBalance,ArtistsTotalRoyaltyBalance,ArtistsFinalBalance


# Define custom styles
title_style = ParagraphStyle(
        name="TitleStyle",
        fontName="CustomFont",
        fontSize=25,
        textColor=black,
        alignment=1  # Center alignment
    )

subtitle_style = ParagraphStyle(name="SubtitleStyle",fontName="Helvetica-Bold",fontSize=12,textColor=red,alignment=1)

gray_text_style = ParagraphStyle("NormalText",fontName="Helvetica",fontSize=8,textColor=gray)

black_text_style = ParagraphStyle("BoldText",fontName="Helvetica-Bold",fontSize=8,textColor=black)

current_date_str = datetime.now().strftime("%d-%m-%Y")
current_date = datetime.strptime(current_date_str, "%d-%m-%Y")
date_value =  current_date.strftime("%d-%m-%Y")



    # Register custom font
pdfmetrics.registerFont(TTFont('CustomFont', './ttf/LaurenScript.ttf'))


def create_horizontal_line(width, thickness=1, color=colors.grey):
    line = Drawing(width, thickness)
    line.add(Line(0, 0, width, 0, strokeColor=color, strokeWidth=thickness))
    return line


def create_arstist_statement_pdf(artist_name,quarter,dollar,pounds,tax):

    tax = float(tax)

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)

    elements = []

    # fetch from database FiftyOneLexRecordRoyalty
    try:
        # Get mapped artists for this main artist
        mapped_artists = list(
            ArtistsMapping.objects.filter(MainArtistName=artist_name.strip())
            .values_list("MappedArtist", flat=True)
        )
        if mapped_artists:
            # Filter by both artist_name and mapped artists
            filters = Q(YearQuarter=quarter) & (
                Q(ArtistName=artist_name.strip()) | Q(ArtistName__in=mapped_artists)
            )
        else:
            # Fallback: filter only by artist_name
            filters = Q(YearQuarter=quarter) & Q(ArtistName=artist_name.strip())

        artist_data = (
            FiftyOneLexRecordRoyalty.objects.filter(filters)
            .values("TrackName", "Vendor", "ReleaseName", "LabelName")
            .annotate(
                total_paid=Sum("ToBePaidUSD"),
                total_artist_share=Sum("ArtistShare"),
            )
            .order_by("TrackName")
        )

        artist_data_ioda = (
            IODARecordRoyalty.objects.filter(filters)
            .values("TrackName", "ProductName", "ImprintLabel")
            .annotate(
                total_paid_ioda=Sum("LabelShareNetReceipts"),
                total_artist_share_ioda=Sum("ArtistShare"),
            )
            .order_by("TrackName")
        )

        artist_data_tunefrique = (
            TuneAfriqueRecordRoyalty.objects.filter(filters)
            .values("TrackName", "AlbumName")
            .annotate(
                total_paid_tunefrique=Sum("RevShareArtist"),
                total_artist_share_tunefrique=Sum("ArtistShare"),
            ).order_by("TrackName")
        )

        artist_data_boomplay = (
            BoomPlayRecordRoyalty.objects.filter(filters)
            .values("TrackTitle", "AlbumName")
            .annotate(
                total_paid_boomplay=Sum("Earnings"),
                total_artist_share_boomplay=Sum("ArtistShare"),
            )
            .order_by("TrackTitle")
        )


        artist_data_kseven = (
            KSEVENRecordRoyalty.objects.filter(filters)
            .values("Title", "ContractName")
            .annotate(
                total_paid_kseven=Sum("RoyaltyAmount"),
                total_artist_share_kseven=Sum("ArtistShare"),
            )
            .order_by("Title")
        )


        if artist_data.exists() or artist_data_ioda.exists() or artist_data_tunefrique.exists() or artist_data_boomplay.exists() or artist_data_kseven.exists():
            # Title and Subheader (PREMIER Records)
            elements.append(Paragraph("Premier Records", title_style))
            elements.append(Spacer(1, 24))
            elements.append(Paragraph(f"Artist Account Summary {quarter}", subtitle_style))
            elements.append(Spacer(1, 12))
            line = create_horizontal_line(width=480, thickness=1, color=lightgrey)  # Adjust width as needed
            elements.append(line)
            elements.append(Spacer(1, 24))
            summary_table_data = []

            first_row = [Paragraph("<b>Arstist Name</b>", gray_text_style),Paragraph("<b></b>", gray_text_style), 
                        Paragraph("<b></b>", gray_text_style), Paragraph("<b>Date</b>", gray_text_style)]
            summary_table_data.append(first_row)
            second_row = [Paragraph(f"<b>{artist_name}</b>", black_text_style), Paragraph(f"", black_text_style),Paragraph(f"", black_text_style), Paragraph(f"<b>{date_value}</b>", black_text_style)]
            summary_table_data.append(second_row)
            summary_table_data.append(["","","",""])

            total_paid = 0
            total_artist_share = 0

            total_paid_kseven = 0
            total_artist_share_kseven = 0

            total_paid_ioda = 0
            total_artist_share_ioda = 0

            total_paid_tunefrique = 0
            total_artist_share_tunefrique = 0

            total_paid_boomplay = 0
            total_artist_share_boomplay = 0

            if artist_data.exists():
                label_name = ""
                # release_name = "" 
                for row in artist_data:
                    total_paid = total_paid +  float(row.get("total_paid") or 0)
                    total_artist_share = total_artist_share + float(row.get("total_artist_share") or 0)

                wh_tax = round(total_artist_share * (tax / 100), 4)
                third_row = [Paragraph("<b>Orchad Earnings</b>", gray_text_style), 
                            Paragraph("<b>Orchad ArtistShare(20%)</b>", gray_text_style),
                            Paragraph(f"<b>WH/Tax({tax}%)</b>", gray_text_style),
                            Paragraph("<b>ArtistNetDue_Orchard</b>", gray_text_style),
                            ]
                summary_table_data.append(third_row)
                fourth_row = [Paragraph(f"<b>${round(total_paid,3)} ≡ N{round(total_paid * float(dollar),3)}</b>", black_text_style),
                            Paragraph(f"<b>${round(total_artist_share,3)} ≡ N{round(total_artist_share * float(dollar),3)}</b>", black_text_style),
                            Paragraph(f"<b>${wh_tax} ≡ N{round(wh_tax * float(dollar),3)}</b>", black_text_style),
                            Paragraph(f"<b>${round(total_artist_share - wh_tax,3)} ≡ N{round((total_artist_share - wh_tax) * float(dollar),3)}</b>", black_text_style), 
                            ]
                summary_table_data.append(fourth_row)
                summary_table_data.append(["","","",""])
            
            if artist_data_ioda.exists():
                for row in artist_data_ioda:
                    total_paid_ioda = total_paid_ioda +  float(row.get("total_paid_ioda") or 0)
                    total_artist_share_ioda = total_artist_share_ioda + float(row.get("total_artist_share_ioda") or 0)
                    
                wh_tax_ioda = round(total_artist_share_ioda * (tax / 100), 5)
                third_rows = [Paragraph("<b>IODA Earnings</b>", gray_text_style), 
                            Paragraph("<b>IODA ArtistShare(20%)</b>", gray_text_style),
                            Paragraph(f"<b>WH/Tax({tax}%)</b>", gray_text_style),
                            Paragraph("<b>ArtistNetDue_IODA</b>", gray_text_style),
                            ]
                summary_table_data.append(third_rows)
                fourth_rows = [Paragraph(f"<b>${round(total_paid_ioda,3)} ≡ N{round(total_paid_ioda * float(dollar),3)}</b>", black_text_style),
                            Paragraph(f"<b>${round(total_artist_share_ioda,3)} ≡ N{round(total_artist_share_ioda * float(dollar),3)}</b>", black_text_style),
                            Paragraph(f"<b>${wh_tax_ioda} ≡ N{round(wh_tax_ioda * float(dollar),3)}</b>", black_text_style),
                            Paragraph(f"<b>${round(total_artist_share_ioda - wh_tax_ioda,3)} ≡ N{round((total_artist_share_ioda - wh_tax_ioda) * float(dollar),3)}</b>", black_text_style), 
                            ]
                summary_table_data.append(fourth_rows)
                summary_table_data.append(["","","",""])
            
            if artist_data_tunefrique.exists():
                for row in artist_data_tunefrique:
                    total_paid_tunefrique = total_paid_tunefrique +  float(row.get("total_paid_tunefrique") or 0)
                    total_artist_share_tunefrique = total_artist_share_tunefrique + float(row.get("total_artist_share_tunefrique") or 0)
                    
                wh_tax_tunefrique = round(total_artist_share_tunefrique * (tax / 100), 4)
                next_row = [Paragraph("<b>TuneAfrique Earnings</b>", gray_text_style), 
                            Paragraph("<b>TuneAfrique ArtistShare(20%)</b>", gray_text_style),
                            Paragraph(f"<b>WH/Tax({tax}%)</b>", gray_text_style),
                            Paragraph("<b>ArtistNetDue_TuneAfrique</b>", gray_text_style),
                            ]
                summary_table_data.append(next_row)
                next_rows = [Paragraph(f"<b>N{round(total_paid_tunefrique,3)}</b>", black_text_style),
                            Paragraph(f"<b>N{round(total_artist_share_tunefrique,3)}</b>", black_text_style),
                            Paragraph(f"<b>N{wh_tax_tunefrique}</b>", black_text_style),
                            Paragraph(f"<b>N{round(total_artist_share_tunefrique - wh_tax_tunefrique,3)}</b>", black_text_style), 
                            ]
                summary_table_data.append(next_rows)
                summary_table_data.append(["","","",""])
            if artist_data_boomplay.exists():
                for row in artist_data_boomplay:
                    total_paid_boomplay = total_paid_boomplay +  float(row.get("total_paid_boomplay") or 0)
                    total_artist_share_boomplay = total_artist_share_boomplay + float(row.get("total_artist_share_boomplay") or 0)
                    
                wh_tax_boomplay = round(total_artist_share_boomplay * (tax / 100), 4)
                next_row = [Paragraph("<b>BoomPlay Earnings</b>", gray_text_style), 
                            Paragraph("<b>BoomPlay ArtistShare(20%)</b>", gray_text_style),
                            Paragraph(f"<b>WH/Tax({tax}%)</b>", gray_text_style),
                            Paragraph("<b>ArtistNetDue_Boomplay</b>", gray_text_style),
                            ]
                summary_table_data.append(next_row)
                next_rows = [Paragraph(f"<b>N{round(total_paid_boomplay,3)}</b>", black_text_style),
                            Paragraph(f"<b>N{round(total_artist_share_boomplay,3)}</b>", black_text_style),
                            Paragraph(f"<b>N{wh_tax_boomplay}</b>", black_text_style),
                            Paragraph(f"<b>N{round(total_artist_share_boomplay - wh_tax_boomplay,3)}</b>", black_text_style), 
                            ]
                summary_table_data.append(next_rows)
                summary_table_data.append(["","","",""])

            if artist_data_kseven.exists():
                for row in artist_data_kseven:
                    total_paid_kseven = total_paid_kseven +  float(row.get("total_paid_kseven") or 0)
                    total_artist_share_kseven = total_artist_share_kseven + float(row.get("total_artist_share_kseven") or 0)
                    
                wh_tax_kseven = round(total_artist_share_kseven * (tax / 100), 4)
                next_row = [Paragraph("<b>KSeven Earnings</b>", gray_text_style), 
                            Paragraph("<b>KSeven ArtistShare(20%)</b>", gray_text_style),
                            Paragraph(f"<b>WH/Tax({tax}%)</b>", gray_text_style),
                            Paragraph("<b>ArtistNetDue_KSeven</b>", gray_text_style),
                            ]
                summary_table_data.append(next_row)
                next_rows = [Paragraph(f"<b>€{round(total_paid_kseven,3)} ≡ N{round(total_paid_kseven * float(pounds),3)}</b>", black_text_style),
                            Paragraph(f"<b>€{round(total_artist_share_kseven,3)} ≡ N{round(total_artist_share_kseven * float(pounds),3)}</b>", black_text_style),
                            Paragraph(f"<b>€{wh_tax_kseven} ≡ N{round(wh_tax_kseven * float(pounds),3)}</b>", black_text_style),
                            Paragraph(f"<b>€{round(total_artist_share_kseven - wh_tax_kseven,3)} ≡ N{round((total_artist_share_kseven - wh_tax_kseven) * float(pounds),3)}</b>", black_text_style), 
                            ]
                summary_table_data.append(next_rows)
            summary_table_data.append(["----------------------------","----------------------------","--------------------------","-------------------------"])

            total_earnings_naira = (total_paid * float(dollar)) + (total_paid_kseven * float(pounds)) + (total_paid_ioda * float(dollar)) + total_paid_tunefrique + total_paid_boomplay
            total_artistshare_naira = (total_artist_share * float(dollar)) + (total_artist_share_kseven * float(pounds)) + (total_artist_share_ioda * float(dollar)) + total_artist_share_tunefrique + total_artist_share_boomplay
            total_tax = round(total_artistshare_naira * (tax / 100), 3)
            total_netdue = round(total_artistshare_naira - total_tax,3)

            next_row_total = [Paragraph("<b>Total Earnings</b>", gray_text_style), 
                        Paragraph("<b>Total Artistshare(20%)</b>", gray_text_style),
                        Paragraph(f"<b>WH/Tax({tax}%)</b>", gray_text_style),
                        Paragraph("<b>Total Net_due</b>", gray_text_style),
                        ]
            summary_table_data.append(next_row_total)
            next_rows_total = [Paragraph(f"<b>N{round(total_earnings_naira,3)}</b>", black_text_style),
                        Paragraph(f"<b>N{round(total_artistshare_naira,3)}</b>", black_text_style),
                        Paragraph(f"<b>N{total_tax}</b>", black_text_style),
                        Paragraph(f"<b>N{total_netdue}</b>", black_text_style), 
                        ]
            summary_table_data.append(next_rows_total)
            summary_table_data.append(["","","",""])

            artistbalance_exists = ArtistsTotalBalance.objects.filter(ArtistName=artist_name).first()
            artist_deduction_exists = (
                    ArtistsDeductions.objects
                    .filter(ArtistName=artist_name, Quarter=quarter)
                    .values()
                    # .order_by("-id")
                    # .first()
                )

            if artist_deduction_exists:
                deduct_value = artist_deduction_exists.aggregate(deduct_value=Sum('Amount'))['deduct_value'] or 0
                #total_netdue = round(total_netdue,2) - round(float(artist_deduction_exists.Amount),2)
                total_netdue = round(total_netdue,2) - round(float(deduct_value),2)
                next_row_exp = [Paragraph("<b>Deductions</b>", gray_text_style), 
                        Paragraph("<b>Artist Payable</b>", gray_text_style),
                        Paragraph("<b>Current Debt</b>", gray_text_style),
                        "",
                        ]
                summary_table_data.append(next_row_exp)
                next_rows_exp = [Paragraph(f"<b>N{deduct_value}</b>", black_text_style),
                            Paragraph(f"<b>N{round(total_netdue,3)}</b>", black_text_style),
                            Paragraph(f"<b>N{artistbalance_exists.Amount or 0}</b>", black_text_style),
                            "", 
                            ]
                summary_table_data.append(next_rows_exp)
                summary_table_data.append(["","","",""])

        
            summary_table_data.append(["","","",""])
            
            # Define table styles
            first_table = TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (0, -1), (0, -1), 'RIGHT')
            ])

            # Create the table
            table_summary = Table(summary_table_data, colWidths=[125, 125, 125, 125])
            table_summary.setStyle(first_table)

            # Add the table to elements
            elements.append(table_summary)
            bold_style = ParagraphStyle(name='Bold', fontName='Helvetica-Bold', fontSize=10)
            bold_style1 = ParagraphStyle(name='Bold', fontName='Helvetica-Bold', fontSize=9,textColor=white)
            
            #update royalty balance
            royalty_balance_exists = ArtistsTotalRoyaltyBalance.objects.filter(ArtistName=artist_name,Quarter=quarter).first()

            if royalty_balance_exists:
                #update balance carried forward
                final_balance_exists = ArtistsFinalBalance.objects.filter(ArtistName=artist_name).first()
                if final_balance_exists:
                    status = final_balance_exists.Status
                    if status == "not_paid":
                        final_balance_exists.BalanceAmount = total_netdue
                        final_balance_exists.save()
                    elif status == "paid" or status == "partially_paid":
                        previous_payments = (
                                ArtistPayment.objects
                                .filter(ArtistName=artist_name, Quarter=quarter)
                                .aggregate(total_paid=Sum("AmountPaid"))["total_paid"] or 0
                            )
                        if previous_payments > 0 :
                            prevEarning = royalty_balance_exists.Amount
                            addedEarning = total_netdue - prevEarning
                            total =  final_balance_exists.BalanceAmount + addedEarning
                            final_balance_exists.BalanceAmount = total
                            final_balance_exists.save()
                        else:
                            final_balance_exists.BalanceAmount = total_netdue
                            final_balance_exists.save() 
                else:
                    ArtistsFinalBalance.objects.create(ArtistName=artist_name,BalanceAmount=total_netdue,Status="not_paid")
                #update if its an existing quater
                royalty_balance_exists.Amount = total_netdue
                royalty_balance_exists.save()
            else:
                #update if its a new quater
                ArtistsTotalRoyaltyBalance.objects.create(ArtistName=artist_name,Quarter=quarter,Amount=total_netdue)
                #update balance carried forward
                final_balance_exists = ArtistsFinalBalance.objects.filter(ArtistName=artist_name).first()
                if final_balance_exists:
                    prevb = final_balance_exists.prevBalance
                    finalb = final_balance_exists.BalanceAmount
                    final_balance_exists.BalanceAmount = total_netdue
                    final_balance_exists.prevBalance = (prevb + finalb)
                    final_balance_exists.save()  
                else:
                    ArtistsFinalBalance.objects.create(ArtistName=artist_name,BalanceAmount=total_netdue,Status="not_paid")
            
            if artist_data.exists():
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("Orchad artist royalty summary", bold_style))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                
                label_list_headers = [Paragraph("<b>Artist</b>", bold_style), Paragraph("<b>LabelName</b>", bold_style), Paragraph("<b>TrackName</b>", bold_style),Paragraph("<b>Earnings</b>", bold_style),Paragraph("<b>ArtistShare</b>", bold_style)]
            
                data = [
                    label_list_headers,    
                ]

                for row in artist_data:
                    row_data = []
                    row_data = [
                        artist_name[:20],
                        (row.get("LabelName") or "")[:20],
                        (row.get("TrackName") or "")[:20],
                        round(row.get("total_paid") or 0,4),
                        round(row.get("total_artist_share") or 0,4)   
                    ]
                    data.append(row_data)

                total = [Paragraph("<b>Total</b>", bold_style),"", "", Paragraph(f"<b>{round(total_paid,4)}</b>", bold_style), Paragraph(f"<b>{round(total_artist_share,4)}</b>", bold_style)]
                data.append(total)
                # Define table styles
                table_style = TableStyle([
                    ('GRID', (0, 0), (-1, -1), 0.5, lightgrey),
                    ('BACKGROUND', (0, 0), (-1, 0), lightgrey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('FONTNAME', (0, 1), (0, -1), 'Helvetica'),
                    ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica'),
                    ('SPAN', (0, -1), (-2, -1)),
                    ('ALIGN', (0, -1), (0, -1), 'LEFT')
                ])

                # Create the table
                table = Table(data, colWidths=[2.0 * inch, 2.0 * inch, 2.0 * inch, 1.0 * inch, 1.0 * inch])
                table.setStyle(table_style)
                
                # Add the table to elements
                elements.append(table)

            if artist_data_ioda.exists():
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("IODA artist royalty summary", bold_style))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                
                
                label_list_headers = [Paragraph("<b>Artist</b>", bold_style), Paragraph("<b>LabelName</b>", bold_style), Paragraph("<b>TrackName</b>", bold_style),Paragraph("<b>Earnings</b>", bold_style),Paragraph("<b>ArtistShare</b>", bold_style)]
            
                data = [
                    label_list_headers,    
                ]

                for row in artist_data_ioda:
                    row_data = []
                    row_data = [
                        artist_name[:20],
                        (row.get("ImprintLabel") or "")[:20],
                        (row.get("TrackName") or "")[:20],
                        round(row.get("total_paid_ioda") or 0,4),
                        round(row.get("total_artist_share_ioda") or 0,4)   
                    ]
                    data.append(row_data)

                total = [Paragraph("<b>Total</b>", bold_style),"", "", Paragraph(f"<b>{round(total_paid_ioda,4)}</b>", bold_style), Paragraph(f"<b>{round(total_artist_share_ioda,4)}</b>", bold_style)]
                data.append(total)
                # Define table styles
                table_style = TableStyle([
                    ('GRID', (0, 0), (-1, -1), 0.5, lightgrey),
                    ('BACKGROUND', (0, 0), (-1, 0), yellow),
                    ('TEXTCOLOR', (0, 0), (-1, 0), black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('FONTNAME', (0, 1), (0, -1), 'Helvetica'),
                    ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica'),
                    ('SPAN', (0, -1), (-2, -1)),
                    ('ALIGN', (0, -1), (0, -1), 'LEFT')
                ])

                # Create the table
                table = Table(data, colWidths=[2.0 * inch, 2.0 * inch, 2.0 * inch, 1.0 * inch, 1.0 * inch])
                table.setStyle(table_style)
                
                # Add the table to elements
                elements.append(table)
            if artist_data_tunefrique.exists():
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("TuneAfrique artist royalty summary", bold_style))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                
                
                label_list_headers = [Paragraph("<b>Artist</b>", bold_style), Paragraph("<b>AlbumName</b>", bold_style), Paragraph("<b>TrackName</b>", bold_style),Paragraph("<b>Earnings</b>", bold_style),Paragraph("<b>ArtistShare</b>", bold_style)]
            
                data = [
                    label_list_headers,    
                ]

                for row in artist_data_tunefrique:
                    row_data = []
                    row_data = [
                        artist_name[:20],
                        (row.get("AlbumName") or "")[:20],
                        (row.get("TrackName") or "")[:20],
                        round(row.get("total_paid_tunefrique") or 0,4),
                        round(row.get("total_artist_share_tunefrique") or 0,4)   
                    ]
                    data.append(row_data)

                total = [Paragraph("<b>Total</b>", bold_style),"", "", Paragraph(f"<b>{round(total_paid_tunefrique,4)}</b>", bold_style), Paragraph(f"<b>{round(total_artist_share_tunefrique,4)}</b>", bold_style)]
                data.append(total)
                # Define table styles
                table_style = TableStyle([
                    ('GRID', (0, 0), (-1, -1), 0.5, lightgrey),
                    ('BACKGROUND', (0, 0), (-1, 0), pink),
                    ('TEXTCOLOR', (0, 0), (-1, 0), black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('FONTNAME', (0, 1), (0, -1), 'Helvetica'),
                    ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica'),
                    ('SPAN', (0, -1), (-2, -1)),
                    ('ALIGN', (0, -1), (0, -1), 'LEFT')
                ])

                # Create the table
                table = Table(data, colWidths=[2.0 * inch, 2.0 * inch, 2.0 * inch, 1.0 * inch, 1.0 * inch])
                table.setStyle(table_style)
                # Add the table to elements
                elements.append(table)

            if artist_data_boomplay.exists():
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("BoomPlay artist royalty summary", bold_style))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                
                label_list_headers = [Paragraph("<b>Artist</b>", bold_style), Paragraph("<b>AlbumName</b>", bold_style), Paragraph("<b>TrackName</b>", bold_style),Paragraph("<b>Earnings</b>", bold_style),Paragraph("<b>ArtistShare</b>", bold_style)]
            
                data = [
                    label_list_headers,    
                ]

                for row in artist_data_boomplay:
                    row_data = []
                    row_data = [
                        artist_name[:20],
                        (row.get("AlbumName") or "")[:20],
                        (row.get("TrackTitle") or "")[:20],
                        round(row.get("total_paid_boomplay") or 0,4),
                        round(row.get("total_artist_share_boomplay") or 0,4)   
                    ]
                    data.append(row_data)

                total = [Paragraph("<b>Total</b>", bold_style),"", "", Paragraph(f"<b>{round(total_paid_boomplay,4)}</b>", bold_style), Paragraph(f"<b>{round(total_artist_share_boomplay,4)}</b>", bold_style)]
                data.append(total)
                # Define table styles
                table_style = TableStyle([
                    ('GRID', (0, 0), (-1, -1), 0.5, lightgrey),
                    ('BACKGROUND', (0, 0), (-1, 0), lightblue),
                    ('TEXTCOLOR', (0, 0), (-1, 0), black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('FONTNAME', (0, 1), (0, -1), 'Helvetica'),
                    ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica'),
                    ('SPAN', (0, -1), (-2, -1)),
                    ('ALIGN', (0, -1), (0, -1), 'LEFT')
                ])

                # Create the table
                table = Table(data, colWidths=[2.0 * inch, 2.0 * inch, 2.0 * inch, 1.0 * inch, 1.0 * inch])
                table.setStyle(table_style)
                
                # Add the table to elements
                elements.append(table)

            if artist_data_kseven.exists():
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("KSEVEN artist royalty summary", bold_style))
                elements.append(Spacer(2, 4))
                elements.append(Paragraph("       "))
                
                label_list_headers = [Paragraph("<b>Artist</b>", bold_style), Paragraph("<b>ContractName</b>", bold_style), Paragraph("<b>TrackTitle</b>", bold_style),Paragraph("<b>Royalty</b>", bold_style),Paragraph("<b>ArtistShare</b>", bold_style)]
            
                data = [
                    label_list_headers,    
                ]

                for row in artist_data_kseven:
                    row_data = []
                    row_data = [
                        artist_name[:20],
                        (row.get("ContractName") or "")[:20],
                        (row.get("Title") or "")[:20],
                        round(row.get("total_paid_kseven") or 0,4),
                        round(row.get("total_artist_share_kseven") or 0,4)   
                    ]
                    data.append(row_data)

                total = [Paragraph("<b>Total</b>", bold_style),"", "", Paragraph(f"<b>{round(total_paid_kseven,4)}</b>", bold_style), Paragraph(f"<b>{round(total_artist_share_kseven,4)}</b>", bold_style)]
                data.append(total)
                # Define table styles
                table_style = TableStyle([
                    ('GRID', (0, 0), (-1, -1), 0.5, lightgrey),
                    ('BACKGROUND', (0, 0), (-1, 0), lightblue),
                    ('TEXTCOLOR', (0, 0), (-1, 0), black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('FONTNAME', (0, 1), (0, -1), 'Helvetica'),
                    ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica'),
                    ('SPAN', (0, -1), (-2, -1)),
                    ('ALIGN', (0, -1), (0, -1), 'LEFT')
                ])

                # Create the table
                table = Table(data, colWidths=[2.0 * inch, 2.0 * inch, 2.0 * inch, 1.0 * inch, 1.0 * inch])
                table.setStyle(table_style)
                
                # Add the table to elements
                elements.append(table)

            quater_data = Quater.objects.filter(YearQuater=quarter)
            for data in quater_data:
                data.Status = "Resolved"
                data.save()
            
        else:
            return None
            # elements.append(Paragraph("No Artist data found for 51 lex royalty ", bold_style))


    except Exception as e:
        print(e)
        return None
       
    # Build the document
    doc.build(elements)
    
    buffer.seek(0)

    return buffer


def create_arstist_statement_csv(artist_name,quarter,dollar,pounds,tax):

    tax = float(tax)

    # Generate Excel file
    buffer = BytesIO()
    wb = openpyxl.Workbook()
    ws = wb.active
    try:
        # Get mapped artists for this main artist
        mapped_artists = list(
            ArtistsMapping.objects.filter(MainArtistName=artist_name.strip())
            .values_list("MappedArtist", flat=True)
        )

        if mapped_artists:
            # Filter by both artist_name and mapped artists
            filters = Q(YearQuarter=quarter) & (
                Q(ArtistName=artist_name.strip()) | Q(ArtistName__in=mapped_artists)
            )
        else:
            # Fallback: filter only by artist_name
            filters = Q(YearQuarter=quarter) & Q(ArtistName=artist_name.strip())

        artist_data = (
            FiftyOneLexRecordRoyalty.objects.filter(filters)
            .values("TrackName", "Vendor", "ReleaseName", "LabelName")
            .annotate(
                total_paid=Sum("ToBePaidUSD"),
                total_artist_share=Sum("ArtistShare"),
            )
            .order_by("TrackName")
        )

        artist_data_ioda = (
            IODARecordRoyalty.objects.filter(filters)
            .values("TrackName", "ProductName", "ImprintLabel")
            .annotate(
                total_paid_ioda=Sum("LabelShareNetReceipts"),
                total_artist_share_ioda=Sum("ArtistShare"),
            )
            .order_by("TrackName")
        )

        artist_data_tunefrique = (
            TuneAfriqueRecordRoyalty.objects.filter(filters)
            .values("TrackName", "AlbumName")
            .annotate(
                total_paid_tunefrique=Sum("RevShareArtist"),
                total_artist_share_tunefrique=Sum("ArtistShare"),
            ).order_by("TrackName")
        )

        artist_data_boomplay = (
            BoomPlayRecordRoyalty.objects.filter(filters)
            .values("TrackTitle", "AlbumName")
            .annotate(
                total_paid_boomplay=Sum("Earnings"),
                total_artist_share_boomplay=Sum("ArtistShare"),
            )
            .order_by("TrackTitle")
        )

        artist_data_kseven = (
            KSEVENRecordRoyalty.objects.filter(filters)
            .values("Title", "ContractName")
            .annotate(
                total_paid_kseven=Sum("RoyaltyAmount"),
                total_artist_share_kseven=Sum("ArtistShare"),
            )
            .order_by("Title")
        )

        
        if artist_data.exists() or artist_data_ioda.exists() or artist_data_tunefrique.exists() or artist_data_boomplay.exists() or artist_data_kseven.exists():
            
            main_headers = [
                'Artist Name', 'Label Name', 'Track Name', 'Release Name', 'Total Revenue','Artist Share','WH/TAX','Artist Net Due'
            ]
            
    
            # Write the main data headers
            for col_num, header in enumerate(main_headers, 1):
                cell = ws.cell(row=1, column=col_num)
                cell.value = header
                cell.font = Font(bold=True)


            if artist_data.exists():
                total_paid = 0
                total_artist_share = 0
                for row in artist_data:
                    total_paid += float(row["total_paid"] or 0)
                    total_artist_share += float(row["total_artist_share"] or 0)
                ws.append(["Orchad artist royalty summary","","","","","",""])
                wh_tax = round(total_artist_share * (tax / 100), 5)
                artist_net_due = total_artist_share - wh_tax
                # Data Rows
                for row in artist_data:
                    val = row.get("total_artist_share") or 0
                    tax_fee = round((val * (tax / 100)), 5)
                    artist_net = round(val - tax_fee,5)
                    ws.append([
                        artist_name,
                        (row.get("LabelName") or ""),
                        (row.get("TrackName") or ""),
                        (row.get("ReleaseName") or ""),
                        round(row.get("total_paid") or 0,4),
                        round(row.get("total_artist_share") or 0,4),
                        tax,
                        artist_net,
                    ])

                ws.append(["Total","","","",f"{round(total_paid,4)}(USD)",f"{round(total_artist_share,4)}(USD)",f"{round(wh_tax,5)}(USD)",f"{round(artist_net_due,5)}(USD)"])
                ws.append(["","","","","","",""])

            if artist_data_ioda.exists():
                total_paid_ioda = 0
                total_artist_share_ioda = 0
                for row in artist_data_ioda:
                    total_paid_ioda += float(row["total_paid_ioda"] or 0)
                    total_artist_share_ioda += float(row["total_artist_share_ioda"] or 0)
                wh_tax_ioda = round(total_artist_share_ioda * (tax / 100), 5)
                artist_net_due_ioda = total_artist_share_ioda - wh_tax_ioda
                ws.append(["","","","","","",""])
                ws.append(["IODA artist royalty summary","","","","","",""])
                # Data Rows
                for row in artist_data_ioda:
                    val = row.get("total_artist_share_ioda") or 0
                    tax_ioda = round((val * (tax / 100)), 5)
                    artist_net_ioda = round(val - tax_ioda,5)
                    ws.append([
                        artist_name,
                        (row.get("LabelName") or ""),
                        (row.get("TrackName") or ""),
                        (row.get("ProductName") or ""),
                        round(row.get("total_paid_ioda") or 0,4),
                        round(row.get("total_artist_share_ioda") or 0,4),
                        tax_ioda,
                        artist_net_ioda,
                    ])

                ws.append(["Total","","","",f"{round(total_paid_ioda,4)}(USD)",f"{round(total_artist_share_ioda,4)}(USD)",f"{round(wh_tax_ioda,5)}(USD)",f"{round(artist_net_due_ioda,5)}(USD)"])
                ws.append(["","","","","","",""])
            

            if artist_data_tunefrique.exists():
                total_paid_tunefrique = 0
                total_artist_share_tunefrique = 0
                for row in artist_data_tunefrique:
                    total_paid_tunefrique += float(row["total_paid_tunefrique"] or 0)
                    total_artist_share_tunefrique += float(row["total_artist_share_tunefrique"] or 0)
                wh_tax_tunefrique = round(total_artist_share_tunefrique * (tax / 100), 5)
                artist_net_due_tunefrique = total_artist_share_tunefrique - wh_tax_tunefrique
                ws.append(["","","","","","",""])
                ws.append(["TuneAfrique artist royalty summary","","","","","",""])
                # Data Rows
                for row in artist_data_tunefrique:
                    val = row.get("total_artist_share_tunefrique") or 0
                    tax_tunefrique = round((val * (tax / 100)), 5)
                    artist_net_tunefrique = round(val - tax_tunefrique,5)
                    ws.append([
                        artist_name,
                        "None",
                        (row.get("TrackName") or ""),
                        (row.get("AlbumName") or ""),
                        round(row.get("total_paid_tunefrique") or 0,4),
                        round(row.get("total_artist_share_tunefrique") or 0,4),
                        tax_tunefrique,
                        artist_net_tunefrique,
                    ])

                ws.append(["Total","","","",f"{round(total_paid_tunefrique,4)}(Naira)",f"{round(total_artist_share_tunefrique,4)}(Naira)",f"{round(wh_tax_tunefrique,5)}(Naira)",f"{round(artist_net_due_tunefrique,5)}(Naira)"])
                ws.append(["","","","","","",""])
            
            if artist_data_boomplay.exists():
                total_paid_boomplay = 0
                total_artist_share_boomplay = 0
                for row in artist_data_boomplay:
                    total_paid_boomplay += float(row["total_paid_boomplay"] or 0)
                    total_artist_share_boomplay += float(row["total_artist_share_boomplay"] or 0)
                wh_tax_boomplay = round(total_artist_share_boomplay * (tax / 100), 5)
                artist_net_due_boomplay = total_artist_share_boomplay - wh_tax_boomplay
                ws.append(["","","","","","",""])
                ws.append(["BoomPlay artist royalty summary","","","","","",""])
                # Data Rows
                for row in artist_data_boomplay:
                    val = row.get("total_artist_share_boomplay") or 0
                    tax_boomplay = round((val * (tax / 100)), 5)
                    artist_net_boomplay = round(val - tax_boomplay,5)
                    ws.append([
                        artist_name,
                        "None",
                        (row.get("TrackTitle") or ""),
                        (row.get("AlbumName") or ""),
                        round(row.get("total_paid_boomplay") or 0,4),
                        round(row.get("total_artist_share_boomplay") or 0,4),
                        tax_boomplay,
                        artist_net_boomplay,
                    ])

                ws.append(["Total","","","",f"{round(total_paid_boomplay,4)}(Naira)",f"{round(total_artist_share_boomplay,4)}(Naira)",f"{round(wh_tax_boomplay,5)}(Naira)",f"{round(artist_net_due_boomplay,5)}(Naira)"])
                ws.append(["","","","","","",""])
            
            if artist_data_kseven.exists():
                total_paid_kseven = 0
                total_artist_share_kseven = 0
                for row in artist_data_kseven:
                    total_paid_kseven += float(row["total_paid_kseven"] or 0)
                    total_artist_share_kseven += float(row["total_artist_share_kseven"] or 0)
                wh_tax_kseven = round(total_artist_share_kseven * (tax / 100), 5)
                artist_net_due_kseven = total_artist_share_kseven - wh_tax_kseven
                ws.append(["","","","","","",""])
                ws.append(["KSEVEN artist royalty summary","","","","","",""])
                # Data Rows
                for row in artist_data_kseven:
                    val = row.get("total_artist_share_kseven") or 0
                    tax_kseven = round((val * (tax / 100)), 5)
                    artist_net_kseven = round(val - tax_kseven,5)
                    ws.append([
                        artist_name,
                        "None",
                        (row.get("Title") or ""),
                        (row.get("ContractName") or ""),
                        round(row.get("total_paid_kseven") or 0,4),
                        round(row.get("total_artist_share_kseven") or 0,4),
                        tax_kseven,
                        artist_net_kseven,
                    ])

                ws.append(["Total","","","",f"{round(total_paid_kseven,4)}(GBP)",f"{round(total_artist_share_kseven,4)}(GBP)",f"{round(wh_tax_kseven,5)}(GBP)",f"{round(artist_net_due_kseven,5)}(GBP)"])
                ws.append(["","","","","","",""])

        else:
            print("artist data not gotten check algorithm")
            return None

    except Exception as e:
        print(e)
        return None
             
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def reset_all_tables():
    tables = ["premier_boomplayrecordroyalty","premier_fiftyoneLexrecordroyalty",
                "premier_iodarecordroyalty","premier_tuneafriquerecordroyalty",
                "premier_ksevenrecordroyalty","premier_quater","premier_artiststotalbalance",
                "premier_artistsdeductions","premier_artistsfinalbalance",
                "premier_artistsmapping","premier_artiststemporallocation",
                "premier_artistsloanadvances","premier_artiststotalroyaltybalance",
                "premier_artistpayment","premier_userquater"]
   
    try:
        with connection.cursor() as cursor:
          cursor.execute("SET FOREIGN_KEY_CHECKS = 0;")
          for table in tables:
            cursor.execute(f"TRUNCATE TABLE {table};")  # Truncate each table
          cursor.execute("SET FOREIGN_KEY_CHECKS = 1;")
        print("Data reset successfully")
    except OperationalError as e:
        print(str(e))