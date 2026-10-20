from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from .file_generator_functions import create_arstist_statement_csv
from .invoice import generate_payment_invoice
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.http import JsonResponse,HttpResponse


class ExportRoyaltyAPIView(APIView):
    permission_classes = []

    def post(self, request, *args, **kwargs):
        artist = request.data.get("artist")
        quarter = request.data.get("quarter")
        email = request.data.get("email")
        wt = request.data.get("tax") or 0
        tax = int(wt)
        subject = f"{quarter} {artist} Royalty Statement"
        heading = f"{quarter} {artist} Royalty Statement"
        message = "Please find attached Royalty Accounting Statement"
        artist_name = artist.strip()
        from_email = 'dev51lex@gmail.com'
        template_message = 'emails/account_statement.html'
        moneySign = "N"
        try:
            # Render HTML content
            html_content = render_to_string(template_message, {
                'heading': heading,
                'message': message,
                'name': artist_name,
                'quater':quarter
            })
            # Plain text fallback
            text_content = f"{heading}\n\n{message}"

            # Skip obvious placeholders
            invalid_values = ["","(Don't send)","(Dont send)","(Dont Send)","(don't send)","don't send)","dont send","Don't send","N/A","NULL","None","nan","Nan","NAN","0"]

            if email in invalid_values:
                print(f"Skipping invalid email: {email}")
                return Response({"error": "Arist email is invalid"}, status=status.HTTP_400_BAD_REQUEST)

            # Validate proper email format
            if not is_valid_email(email):
                print(f"Invalid email format: {email}")
                return Response({"error": "Missing required artist fields"}, status=status.HTTP_400_BAD_REQUEST)

            # Create email
            #email = EmailMultiAlternatives(subject, text_content, from_email, [email],cc=["contact@51lexrecords.com"])
            email = EmailMultiAlternatives(subject, text_content, from_email, ["chinonso4real46@gmail.com"],cc=["chinonso4real47@gmail.com"])
            email.attach_alternative(html_content, "text/html")

            # excel_buffer = generate_excel()
            commissionCsv = create_arstist_statement_csv(artist_name,quarter,None,None,tax)

            email.attach(f'{quarter}_{artist_name}_royalty_statement.xlsx', commissionCsv.read(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            email.send()
            return Response({"message": "Email sent successfully"},status=status.HTTP_200_OK)

        except Exception as e:
             return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


    def get(self,request, *args, **kwargs):
        artist = request.query_params.get("artist")
        quarter = request.query_params.get("quarter")
        wt = request.query_params.get("tax") or 0
        tax = int(wt)
        artist_name = artist.strip()
        try:
            csv_buffer = create_arstist_statement_csv(artist_name,quarter,None,None,tax)
            if csv_buffer :
                response = HttpResponse(csv_buffer, content_type='application/zip')
                response['Content-Disposition'] = f'attachment; filename={artist}_RoyaltySummary_{quarter}.xlsx'
                return response
                
            else:
                return Response({"error": "No Artist Royalty Data Found For This Quater"}, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)



def is_valid_email(email):
    try:
        validate_email(email)
        return True
    except ValidationError:
        return False

