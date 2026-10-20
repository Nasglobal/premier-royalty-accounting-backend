from rest_framework import viewsets,generics,status,pagination,mixins
from django.contrib.auth.models import User
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db.models import Q,Sum
from django.http import JsonResponse,StreamingHttpResponse,HttpResponse
import pandas as pd
from io import BytesIO
import zipfile
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import action
import openpyxl
from django.conf import settings
from django.core.cache import cache
import os
import re
from datetime import datetime
from django.core.files.storage import default_storage
from rest_framework.response import Response
from decimal import Decimal, InvalidOperation
from .models import Artists, BoomPlayRecordRoyalty,FiftyOneLexRecordRoyalty,IODARecordRoyalty,TuneAfriqueRecordRoyalty,KSEVENRecordRoyalty,Quater,ArtistsTemporalLocation,ArtistsMapping,ArtistsTotalBalance,ArtistsLoanAdvances,ArtistsDeductions,ArtistPayment,ArtistsFinalBalance,ArtistsTotalRoyaltyBalance,UserQuater
from .serializers import RegisterSerializer,CustomTokenObtainPairSerializer,UserProfileSerializer,ForgotPasswordSerializer,PasswordResetConfirmSerializer,ArtistsSerializer,BoomPlayRecordSerializer,IODARecordSerializer,FiftyOneLexRecordSerializer,TuneAfriqueRecordSerializer,KSEVENRecordSerializer,QuaterSerializer,ArtistsTemporalLocationSerializer,ArtistsMappingSerializer,ArtistsLoanAdvancesSerializer,ArtistsBalancesSerializer,ArtistsDeductionsSerializer,ArtistsTotalRoyaltyBalanceSerializer,ArtistsFinalBalanceSerializer,ArtistsPaymentSerializer,UserQuaterSerializer
from .file_generator_functions import create_arstist_statement_pdf,create_arstist_statement_csv,reset_all_tables
from .artistRoyaltyView import arstist_royalty_view,export_arstist_royalty
import uuid
from django.db import transaction
from .invoice import generate_payment_invoice
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from .tasks import process_royalty_upload
from .tasks_ioda import process_ioda_upload



class CustomPagination(pagination.PageNumberPagination):
    page_size = 50  # Number of records per page
    page_size_query_param = 'page_size'
    max_page_size = 200

    def get_page_size(self, request):
        try:
            page_size = int(
                request.query_params.get("page_size", self.page_size)
            )
        except ValueError:
            page_size = self.page_size

        return min(page_size, self.max_page_size)

    def get_paginated_response(self, data):
        total_items = self.page.paginator.count
        return Response({
            "total_items": total_items,
            "total_pages": self.page.paginator.num_pages,
            "page_number": self.page.number,
            "page_size": self.page.paginator.per_page,
            "has_next": self.page.has_next(),
            "has_previous": self.page.has_previous(),
            "results": data
        })
        


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer

class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer



class ForgotPasswordView(APIView):
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(request)
            return Response({"message": "Password reset email sent."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PasswordResetConfirmView(APIView):
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Password reset successful."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ArtistsViewSet(viewsets.ModelViewSet):
    # permission_classes = [IsAuthenticated]
    serializer_class = ArtistsSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = Artists.objects.all().order_by("id")
        search = self.request.query_params.get("search", "").strip()

        if search:
            queryset = queryset.filter(
                Q(ArtistsName__icontains=search) |
                Q(Email__icontains=search) 
                
            )

        return queryset


class BoomPlayRecordViewSet(viewsets.ModelViewSet):
    queryset = BoomPlayRecordRoyalty.objects.all()
    serializer_class = BoomPlayRecordSerializer


class FiftyOneLexRecordViewSet(viewsets.ModelViewSet):
    queryset = FiftyOneLexRecordRoyalty.objects.all()
    serializer_class = FiftyOneLexRecordSerializer


class IODARecordViewSet(viewsets.ModelViewSet):
    queryset = IODARecordRoyalty.objects.all()
    serializer_class = IODARecordSerializer



class TuneAfriqueRecordViewSet(viewsets.ModelViewSet):
    queryset = TuneAfriqueRecordRoyalty.objects.all()
    serializer_class = TuneAfriqueRecordSerializer

class ksevenRecordViewSet(viewsets.ModelViewSet):
    queryset = KSEVENRecordRoyalty.objects.all()
    serializer_class = KSEVENRecordSerializer

class UploadArtistsView(APIView):
    authentication_classes = []  # ✅ disable authentication for now
    permission_classes = []      # ✅ allow all requests

    def post(self, request, *args, **kwargs):
        try:
            artists_file = request.FILES.get("artists")
            if not artists_file:
                return Response(
                    {"error": "No file uploaded."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Read Excel file
            df = pd.read_excel(artists_file)

            # ✅ Normalize headers
            df.columns = df.columns.str.strip().str.lower()

            # Mapping from Excel → DB field
            column_map = {
                "artistsname": "ArtistsName",
                "streamingdownloadpercentageshare": "StreamingDownloadPercentageShare",
                "publishingsynpercentageshare": "PublishingSynPercentageShare",
                "lesswhttaxpercentage": "LessWHTTaxPercentage",
                "email": "Email",
            }

            # Check required headers
            missing_columns = [col for col in column_map.keys() if col not in df.columns]
            if missing_columns:
                return Response(
                    {"error": f"Missing required columns: {', '.join(missing_columns)}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Rename to standard format
            df.rename(columns=column_map, inplace=True)

            # Keep only relevant columns
            df = df[list(column_map.values())]

            created_count = 0
            skipped_count = 0
            skipped_artists = []

            for _, row in df.iterrows():
                artist_nm = str(row["ArtistsName"]).strip()

                if Artists.objects.filter(ArtistsName=artist_nm).exists():
                    skipped_count += 1
                    skipped_artists.append(artist_nm)
                    continue

                # Clean row
                cleaned_row = row.where(pd.notna(row), "")
                row_dict = cleaned_row.to_dict()
                row_dict = {k: (v.strip() if isinstance(v, str) else v) for k, v in row_dict.items()}

                # Save artist
                Artists.objects.create(**row_dict)
                created_count += 1

            return Response(
                {
                    "success": True,
                    "message": "Artists uploaded successfully",
                    "created_records": created_count,
                    "skipped_records": skipped_count,
                    "skipped_artists": skipped_artists,
                },
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    

    def put(self, request, pk=None, *args, **kwargs):
        """Update a single artist by ID"""
        artist = get_object_or_404(Artists, pk=pk)
        serializer = ArtistsSerializer(artist, data=request.data, partial=True)  # partial=True allows partial update
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    "success": True,
                    "message": f"Artist updated successfully",
                    "data": serializer.data
                },
                status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    def delete(self, request, pk=None, *args, **kwargs):
        try:
            artist = Artists.objects.get(pk=pk)
            artist.delete()
            return Response(
                {"message": f"Artist deleted successfully."},
                status=status.HTTP_200_OK,
            )
        except Artists.DoesNotExist:
            return Response(
                {"error": f"Artist with id {pk} not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

class AddArtistAPIView(APIView):

    def post(self, request, *args, **kwargs):
        artist_name = request.data.get("artist_name")
        artist_email = request.data.get("email")
        download_share = request.data.get("download_share")
        publish_share = request.data.get("publish_share")
        try:

            if not artist_name or not download_share or not publish_share:
                return Response(
                    {"error": "All fields are required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            artist_name = artist_name.strip()
            artist_email = artist_email.strip()

            artist_exists = Artists.objects.filter(
                 ArtistsName=artist_name
            ).exists()

            if artist_exists:
                return Response({"message": "Artist already exist"},status=status.HTTP_200_OK)

            # Step 2: Create new mapping
            artist_obj = Artists.objects.create(
                ArtistsName=artist_name,
                StreamingDownloadPercentageShare = download_share,
                PublishingSynPercentageShare = publish_share,
                LessWHTTaxPercentage = "10",
                Email = artist_email,
            )


            mapping_obj = ArtistsMapping.objects.filter(MappedArtist=artist_name).exists()

            if mapping_obj:
                 ArtistsMapping.objects.filter(MappedArtist=artist_name).delete()

            mapping_obj_temp = ArtistsTemporalLocation.objects.filter(ArtistName=artist_name).exists()

            if mapping_obj_temp:
                ArtistsTemporalLocation.objects.filter(ArtistName=artist_name).delete()


            return Response(
                {
                    "message": "Artist added successfully"
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# class UploadRoyaltyAPIView(APIView):
#     permission_classes = []

#     def post(self, request, *args, **kwargs):
#         file = request.FILES.get("fiftyonelex_file")
#         quarter = request.data.get("quarter")

#         if not file:
#             return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)

#         if not quarter:
#             return Response({"error": "No quarter found"}, status=status.HTTP_400_BAD_REQUEST)

#         # Prevent duplicate uploads
#         if Quater.objects.filter(YearQuater=quarter, FileName="premier").exists():
#             return Response(
#                 {"error": "premier-records royalty file already uploaded for this quarter"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         #reset_all_tables()

#         file_path = default_storage.save(file.name, file)

#         def read_csv_flexible(path, **kwargs):
#             """Try multiple encodings to read large CSV safely."""
#             for enc in ["utf-8-sig", "cp1252", "latin1", "ISO-8859-1"]:
#                 try:
#                     return pd.read_csv(path, encoding=enc, dtype=str, **kwargs)
#                 except UnicodeDecodeError:
#                     continue
#             raise ValueError("Unable to decode CSV file with tested encodings")

#         try:
#             # --- STEP 1: detect header row ---
#             if file.name.endswith(".csv"):
#                 df_raw = read_csv_flexible(file_path, header=None, nrows=500)
#             else:
#                 df_raw = pd.read_excel(file_path, engine="openpyxl", header=None, nrows=500)

#             header_row = None
#             for i in range(len(df_raw)):
#                 # find the first empty row
#                 row_empty = all((pd.isna(val) or str(val).strip() == "") for val in df_raw.iloc[i])
#                 if row_empty:
#                     header_row = i + 1  # header is always the row after the empty one
#                     break

#             if header_row is None or header_row >= len(df_raw):
#                 return Response(
#                     {"error": "Could not detect column headers (Make sure you are uploading premier royalty file)"},
#                     status=status.HTTP_400_BAD_REQUEST,
#                 )

#             # skip the first column (metadata/index col)
#             usecols = list(range(1, df_raw.shape[1]))

#             # --- STEP 2: Required columns ---
#             required_columns = [
#                 "YearQuarter", "Period", "ActivityPeriod", "Vendor", "LabelName",
#                 "ArtistName", "TrackName", "ReleaseName", "UPC", "ISRC",
#                 "Retailer", "Territory", "TransType", "Quantity", "SalesUSD",
#                 "ToBePaidUSD"
#             ]

#             rename_map = {
#                 "Sales_USD": "SalesUSD",
#                 "SalesUSD": "SalesUSD",
#                 "2_B_Paid_USD": "ToBePaidUSD",
#                 "ToBePaid_USD": "ToBePaidUSD",
#             }

#             # --- STEP 3: process in chunks ---
#             records_created = 0
#             objs = []

#             if file.name.endswith(".csv"):
#                 reader = pd.read_csv(
#                     file_path,
#                     header=header_row,
#                     usecols=usecols,
#                     dtype=str,
#                     chunksize=5000,
#                     encoding="latin1",  # fallback encoding
#                 )
#             else:
#                 reader = [pd.read_excel(file_path, engine="openpyxl", header=header_row, usecols=usecols, dtype=str)]

#             for chunk in reader:
#                 # Clean headers
#                 chunk = chunk.loc[:, ~chunk.columns.astype(str).str.contains("^Unnamed")]
#                 chunk.columns = (
#                     chunk.columns.astype(str)
#                     .str.strip()
#                     .str.replace(r"\s+", "_", regex=True)
#                     .str.replace(r"[^0-9a-zA-Z_]", "", regex=True)
#                 )
#                 chunk.rename(columns=rename_map, inplace=True)

#                 # Validate required columns
#                 missing_columns = [col for col in required_columns if col not in chunk.columns]
#                 if missing_columns:
#                     return Response(
#                         {"error": f"Missing required columns",
#                          "detected": list(chunk.columns)},
#                         status=status.HTTP_400_BAD_REQUEST,
#                     )

#                 # Prepare objects for bulk insert
#                 for _, row in chunk.iterrows():
#                     cleaned_row = {col: (str(row[col]).strip() if pd.notnull(row[col]) else "")
#                                    for col in chunk.columns}

#                     artist_obj = Artists.objects.filter(ArtistsName=cleaned_row.get("ArtistName")).first()

#                     artist_share = 0
#                     artist_id = None
#                     to_be_paid = float(cleaned_row.get("ToBePaidUSD") or 0)
#                     if artist_obj:
#                         artist_id = artist_obj.id
#                         try:
#                             percentage = float(artist_obj.StreamingDownloadPercentageShare or 0)
#                             artist_share = round(to_be_paid * (percentage / 100), 6)
#                         except Exception:
#                             print("error occured, could not get percentage")
#                     else:
#                         artist_share = round(to_be_paid * (20 / 100), 6)

#                     objs.append(FiftyOneLexRecordRoyalty(
#                         YearQuarter=cleaned_row.get("YearQuarter"),
#                         Period=cleaned_row.get("Period"),
#                         ActivityPeriod=cleaned_row.get("ActivityPeriod"),
#                         Vendor=cleaned_row.get("Vendor"),
#                         LabelName=cleaned_row.get("LabelName"),
#                         ArtistName=cleaned_row.get("ArtistName"),
#                         TrackName=cleaned_row.get("TrackName"),
#                         ReleaseName=cleaned_row.get("ReleaseName"),
#                         UPC=cleaned_row.get("UPC"),
#                         ISRC=cleaned_row.get("ISRC"),
#                         Retailer=cleaned_row.get("Retailer"),
#                         Territory=cleaned_row.get("Territory"),
#                         TransType=cleaned_row.get("TransType"),
#                         Quantity=cleaned_row.get("Quantity"),
#                         SalesUSD=cleaned_row.get("SalesUSD"),
#                         ToBePaidUSD=cleaned_row.get("ToBePaidUSD"),
#                         Artist_id=artist_id,
#                         ArtistShare=artist_share,
#                     ))

#                 # Bulk insert in batches
#                 if len(objs) >= 1000:
#                     FiftyOneLexRecordRoyalty.objects.bulk_create(objs, batch_size=1000)
#                     records_created += len(objs)
#                     objs = []

#             # Final flush
#             if objs:
#                 FiftyOneLexRecordRoyalty.objects.bulk_create(objs, batch_size=1000)
#                 records_created += len(objs)

#             # Step 1: Get distinct ArtistName from FiftyOneLexRecordRoyalty for this quarter
#             royalty_artists = FiftyOneLexRecordRoyalty.objects.filter(
#                 YearQuarter=quarter
#             ).values_list("ArtistName", flat=True).distinct()

#             # Step 2: Get all existing Artists, mapped artists, and already inserted artists
#             existing_artists = set(Artists.objects.values_list("ArtistsName", flat=True))
#             mapped_artists = set(ArtistsMapping.objects.values_list("MappedArtist", flat=True))
#             already_inserted = set(ArtistsTemporalLocation.objects.values_list("ArtistName", flat=True))

#             # Step 3: Filter out unwanted names
#             missing_artists = [
#                 artist.strip()
#                 for artist in royalty_artists
#                 if artist and artist.strip() not in existing_artists
#                 and artist.strip() not in mapped_artists
#                 and artist.strip() not in already_inserted
#             ]

#             # Step 4: Bulk insert remaining artists
#             new_entries = [ArtistsTemporalLocation(ArtistName=artist) for artist in missing_artists]

#             if new_entries:
#                 ArtistsTemporalLocation.objects.bulk_create(new_entries, batch_size=100)
            
#             # Mark quarter as uploaded
#             Quater.objects.create(YearQuater=quarter, FileName="premier")
#             default_storage.delete(file_path)
#             return Response(
#                 {"message": f"FiftyoneLex royalty uploaded successfully"},
#                 status=status.HTTP_201_CREATED
#             )

#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
#         finally:
#             default_storage.delete(file_path)



class UploadRoyaltyAPIView(APIView):
    permission_classes = []

    def post(self, request, *args, **kwargs):
        file = request.FILES.get("fiftyonelex_file")
        quarter = request.data.get("quarter")
        
        if not file:
            return Response({"error": "No file uploaded"},status=status.HTTP_400_BAD_REQUEST,)

        if not quarter:
            return Response({"error": "No quarter found"},status=status.HTTP_400_BAD_REQUEST,)

        if Quater.objects.filter(YearQuater=quarter, FileName="premier").exists():
            return Response(
                {"error": "Premier royalty file already uploaded for this quarter"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        job_id = str(uuid.uuid4())
        file_path = None
        try:
            file_path = default_storage.save(file.name, file)
            cache.set(
                f"royalty_upload:{job_id}",
                {
                    "job_id": job_id,
                    "status": "queued",
                    "stage": "Waiting to start",
                    "progress": 0,
                    "processed_rows": 0,
                    "records_created": 0,
                    "error": None,
                },
                timeout=86400,
            )

            process_royalty_upload.delay(
                file_path,
                file.name,
                quarter,
                job_id,
            )

            return Response(
                {
                    "job_id": job_id,
                    "message": "Upload received. Processing has started.",
                },
                status=status.HTTP_202_ACCEPTED,
            )

        except Exception as exc:
            if file_path and default_storage.exists(file_path):
                default_storage.delete(file_path)

            cache.delete(f"royalty_upload:{job_id}")

            return Response(
                {"error": str(exc)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    


class RoyaltyUploadProgressAPIView(APIView):
    permission_classes = []

    def get(self, request, job_id, *args, **kwargs):
        progress = cache.get(f"royalty_upload:{job_id}")

        if not progress:
            return Response(
                {"error": "Upload job not found or expired"},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(progress, status=status.HTTP_200_OK)



# class UploadIODARoyaltyAPIView(APIView):
#     permission_classes = []
#     def post(self, request, *args, **kwargs):
#         file = request.FILES.get("ioda_file")
#         quarter = request.data.get("quarter")
#         if not file:
#             return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)

#         if not quarter:
#             return Response({"error": "No quater found"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             quaterObj = Quater.objects.get(YearQuater=quarter,FileName="ioda")
#             if quaterObj:
#                 return Response({"error": "IODA royalty file already uploaded for this quarter"}, status=status.HTTP_400_BAD_REQUEST) 
#         except Quater.DoesNotExist:
#             print("does not exist")

#         file_path = default_storage.save(file.name, file)

#         try:
#             # Read file based on extension
#             if file.name.endswith(".csv") or file.name.endswith(".txt"):
#                 df = pd.read_csv(file_path, sep="\t", header=0, dtype=str)  # tab-separated for txt
#             else:
#                 df = pd.read_excel(file_path, engine="openpyxl", header=0, dtype=str)

#             # Drop empty/unnamed columns
#             df = df.loc[:, ~df.columns.str.contains("^Unnamed")]

#             # Normalize column names
#             df.columns = (
#                 df.columns.astype(str)
#                 .str.strip()
#                 .str.replace(r"\s+", "", regex=True)
#                 .str.replace(r"[^0-9a-zA-Z]", "", regex=True)
#             )

#             # Mapping from file headers → model fields
#             header_map = {
#                 "Period": "Period",
#                 "ActivityPeriod": "ActivityPeriod",
#                 "Retailer": "Retailer",
#                 "Territory": "Territory",
#                 "OrchardUPC": "OrchardUPC",
#                 "ManufacturersUPC": "ManufacturerUPC",
#                 "ProjectCode": "ProjectCode",
#                 "ProductCode": "ProductCode",
#                 "ImprintLabel": "ImprintLabel",
#                 "ArtistName": "ArtistName",
#                 "ProductName": "ProductName",
#                 "TrackName": "TrackName",
#                 "TrackArtist": "TrackArtist",
#                 "ISRC": "ISRC",
#                 "Volume": "Volume",
#                 "Track": "TrackNo",   # from "Track #"
#                 "TransType": "TransType",
#                 "TransTypeDescription": "TransTypeDescription",
#                 "UnitPrice": "UnitPrice",
#                 "Discount": None,  # skip if not needed
#                 "ActualPrice": "ActualPrice",
#                 "Quantity": "Quantity",
#                 "Total": "Total",
#                 "AdjustedTotal": "AdjustedTotal",
#                 "SplitRate": "SplitRate",
#                 "LabelShareNetReceipts": "LabelShareNetReceipts",
#                 "RingtonePublishing": "RingtonePublishing",
#                 "CloudPublishing": "CloudPublishing",
#                 "Publishing": "Publishing",
#                 "MechAdministrativeFee": "MechAdministrativeFee",
#                 "PreferredCurrency": "PreferredCurrency",
#             }

#             # Rename columns to match model fields
#             df.rename(columns={k: v for k, v in header_map.items() if v}, inplace=True)

#             # Required model fields
#             required_columns = [v for v in header_map.values() if v]

#             missing_columns = [col for col in required_columns if col not in df.columns]
#             if missing_columns:
#                 return Response(
#                     {"error": f"Missing required columns", "detected": list(df.columns)},
#                     status=status.HTTP_400_BAD_REQUEST,
#                 )

#             # Process rows
#             records_created = 0
#             for _, row in df.iterrows():
#                 cleaned_row = {col: (str(row[col]).strip() if pd.notnull(row[col]) else "") for col in df.columns}

#                 # Find artist
#                 artist_obj = Artists.objects.filter(ArtistsName=cleaned_row.get("ArtistName")).first()
#                 artist_id = artist_obj.id if artist_obj else None

#                 # Calculate artist share
#                 artist_share = 0
#                 total = float(cleaned_row.get("LabelShareNetReceipts") or 0)
#                 if artist_obj:
#                     try:
#                         percentage = float(artist_obj.StreamingDownloadPercentageShare or 0)
#                         artist_share = round(total * (percentage / 100), 6)
#                     except Exception:
#                         print("error occured, no percentage gotten")
#                 else:
#                     artist_share = round(total * (20 / 100), 6)

#                 IODARecordRoyalty.objects.create(
#                     YearQuarter=quarter,  
#                     Artist_id=artist_id,
#                     **{col: cleaned_row.get(col) for col in required_columns if col not in ["Artist", "ArtistShare"]},
#                     ArtistShare=artist_share,
#                 )
#                 records_created += 1

        
#             # Step 1: Get distinct ArtistName from IODARecordRoyalty for this quarter
#             royalty_artists = IODARecordRoyalty.objects.filter(
#                 YearQuarter=quarter
#             ).values_list("ArtistName", flat=True).distinct()

#             # Step 2: Get all existing Artists, mapped artists, and already inserted artists
#             existing_artists = set(Artists.objects.values_list("ArtistsName", flat=True))
#             mapped_artists = set(ArtistsMapping.objects.values_list("MappedArtist", flat=True))
#             already_inserted = set(ArtistsTemporalLocation.objects.values_list("ArtistName", flat=True))

#             # Step 3: Filter out unwanted names
#             missing_artists = [
#                 artist.strip()
#                 for artist in royalty_artists
#                 if artist and artist.strip() not in existing_artists
#                 and artist.strip() not in mapped_artists
#                 and artist.strip() not in already_inserted
#             ]

#             # Step 4: Bulk insert remaining artists
#             new_entries = [ArtistsTemporalLocation(ArtistName=artist) for artist in missing_artists]

#             if new_entries:
#                 ArtistsTemporalLocation.objects.bulk_create(new_entries, batch_size=100)
            
#             Quater.objects.create(YearQuater=quarter,FileName="ioda")
#             return Response({"message":  "IODA royalty sheet uploaded successfully"}, status=status.HTTP_201_CREATED)

#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

#         finally:
#             default_storage.delete(file_path)



class UploadIODARoyaltyAPIView(APIView):
    permission_classes = []

    def post(self, request, *args, **kwargs):
        uploaded_file = request.FILES.get("ioda_file")
        quarter = request.data.get("quarter")

        # Validate uploaded file.
        if not uploaded_file:
            return Response({"error": "No file uploaded"},status=status.HTTP_400_BAD_REQUEST,)
        # Validate quarter.
        if not quarter:
            return Response({"error": "No quarter found"},status=status.HTTP_400_BAD_REQUEST,)

        # Validate supported file formats.
        extension = os.path.splitext(uploaded_file.name)[1].lower()

        supported_extensions = {
            ".txt",
            ".csv",
            ".xlsx",
            ".xlsm",
            ".xls",
        }

        if extension not in supported_extensions:
            return Response({"error":"Unsupported file format. Upload TXT, CSV, XLS, XLSX, or XLSM."},status=status.HTTP_400_BAD_REQUEST,)

        # Check whether this quarter has already been uploaded.
        if Quater.objects.filter(YearQuater=quarter,FileName="ioda",).exists():
            return Response({"error":"IODA royalty file already uploaded for this quarter"},status=status.HTTP_400_BAD_REQUEST)

        file_path = None

        try:
            # Save the file using a unique name to avoid collisions.
            saved_name = (
                f"ioda_uploads/{uuid.uuid4().hex}_{uploaded_file.name}"
            )
            file_path = default_storage.save(saved_name,uploaded_file,)

            # Generate a unique job ID.
            job_id = str(uuid.uuid4())

            # Initialize progress before queuing the task.
            cache.set(
                f"royalty_upload:{job_id}",
                {
                    "job_id": job_id,
                    "status": "queued",
                    "stage": "Waiting to start",
                    "progress": 0,
                    "processed_rows": 0,
                    "records_created": 0,
                    "error": None,
                },
                timeout=86400,
            )

            # Send the import to Celery.
            try:
                process_ioda_upload.delay(file_path,quarter,job_id,)
            except Exception:
                # The job could not be queued; clean up.
                cache.delete(f"royalty_upload:{job_id}")
                raise

            return Response(
                {
                    "message": "IODA royalty upload started",
                    "job_id": job_id,
                    "status": "queued",
                },
                status=status.HTTP_202_ACCEPTED,
            )

        except Exception as exc:
            # If queuing fails, remove the saved temporary file.
            if file_path:
                try:
                    default_storage.delete(file_path)
                except Exception:
                    pass

            return Response(
                {
                    "error": "Could not start IODA royalty upload",
                    "details": str(exc),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )




class UploadTuneAfriqueRoyaltyAPIView(APIView):
    permission_classes = []
    def post(self, request, *args, **kwargs):
        file = request.FILES.get("tuneafrique_file")
        quarter = request.data.get("quarter")  # ✅ coming from frontend

        if not file:
            return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)

        if not quarter:
            return Response({"error": "Quarter is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            quaterObj = Quater.objects.get(YearQuater=quarter,FileName="tuneafrique")
            if quaterObj:
                return Response({"error": "TuneAfrique royalty file already uploaded for this quarter"}, status=status.HTTP_400_BAD_REQUEST) 
        except Quater.DoesNotExist:
            print("does not exist")

        file_path = default_storage.save(file.name, file)

        try:
            # Read file (supports CSV, XLSX, TXT)
            if file.name.endswith(".csv") or file.name.endswith(".txt"):
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path, engine="openpyxl")

            # Drop index column if exists
            if "Unnamed: 0" in df.columns:
                df = df.drop(columns=["Unnamed: 0"])

            # Normalize column names
            df.columns = [col.strip().replace(" ", "").replace(".", "").replace("(", "").replace(")", "") for col in df.columns]

            required_columns = [
                "Isrc", "ReportStartDate", "ArtistName", "AlbumName", "TrackName",
                "TotalPlays", "Country", "DSP", "RevShareArtist", "RevShareTuneAfrique"
            ]

            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                return Response(
                    {"error": f"Missing required columns", "detected": list(df.columns)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            records_created = 0
            for _, row in df.iterrows():
                # Clean numeric values by removing currency symbols and commas
                def clean_money(value):
                    if pd.isna(value):
                        return 0
                    return float(re.sub(r"[^\d.]", "", str(value)))

                rev_artist = clean_money(row["RevShareArtist"])
                rev_tune = clean_money(row["RevShareTuneAfrique"])

                # Lookup artist
                artist_obj = Artists.objects.filter(ArtistsName=str(row["ArtistName"]).strip()).first()
                artist_id = artist_obj.id if artist_obj else None

                # ✅ ArtistShare calculation
                artist_share = 0
                if artist_obj:
                    try:
                        percentage = float(artist_obj.StreamingDownloadPercentageShare or 0)
                        artist_share = round(rev_artist * (percentage / 100), 6)
                    except Exception:
                        print("artist does not exist")
                else:
                    artist_share = round(rev_artist * (20 / 100), 6)

                TuneAfriqueRecordRoyalty.objects.create(
                    YearQuarter=quarter,
                    Artist_id=artist_id,
                    ReportStartDate=row["ReportStartDate"],
                    TrackName=row["TrackName"],
                    AlbumName=row["AlbumName"],
                    ArtistName=row["ArtistName"],
                    ISRC=row["Isrc"],
                    TotalPlays=row["TotalPlays"],
                    Country=row["Country"],
                    DSP=row["DSP"],
                    RevShareArtist=rev_artist,
                    RevShareTuneAfrique=rev_tune,
                    ArtistShare=artist_share,
                )
                records_created += 1

            
            # Step 1: Get distinct ArtistName from TuneAfriqueRecordRoyalty for this quarter
            royalty_artists = TuneAfriqueRecordRoyalty.objects.filter(
                YearQuarter=quarter
            ).values_list("ArtistName", flat=True).distinct()

            # Step 2: Get all existing Artists, mapped artists, and already inserted artists
            existing_artists = set(Artists.objects.values_list("ArtistsName", flat=True))
            mapped_artists = set(ArtistsMapping.objects.values_list("MappedArtist", flat=True))
            already_inserted = set(ArtistsTemporalLocation.objects.values_list("ArtistName", flat=True))

            # Step 3: Filter out unwanted names
            missing_artists = [
                artist.strip()
                for artist in royalty_artists
                if artist and artist.strip() not in existing_artists
                and artist.strip() not in mapped_artists
                and artist.strip() not in already_inserted
            ]

            # Step 4: Bulk insert remaining artists
            new_entries = [ArtistsTemporalLocation(ArtistName=artist) for artist in missing_artists]

            if new_entries:
                ArtistsTemporalLocation.objects.bulk_create(new_entries, batch_size=100)

            Quater.objects.create(YearQuater=quarter,FileName="tuneafrique")
            return Response({"message": f"TuneAfrique royalty sheet uploaded successfully"}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        finally:
            default_storage.delete(file_path)



class UploadBoomplayRoyaltyAPIView(APIView):
    permission_classes = []
    def post(self, request, *args, **kwargs):
        file = request.FILES.get("boomplay_file")
        quarter = request.data.get("quarter")  # ✅ coming from frontend

        if not file:
            return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)
        if not quarter:
            return Response({"error": "Quarter is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            quaterObj = Quater.objects.get(YearQuater=quarter,FileName="boomplay")
            if quaterObj:
                return Response({"error": "Boomplay royalty file already uploaded for this quarter"}, status=status.HTTP_400_BAD_REQUEST) 
        except Quater.DoesNotExist:
            print("does not exist")
        
        file_path = default_storage.save(file.name, file)

        try:
            # Read CSV or Excel
            if file.name.endswith(".csv") or file.name.endswith(".txt"):
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path, engine="openpyxl")

            # Normalize column names
            df.columns = [col.strip() for col in df.columns]

            required_columns = [
                "Transaction Date", "Track/Video/Album ID", "ISRC", "Track/Video/Album Title",
                "Artist", "Album Name", "UPC", "Transaction Type", "Product Type",
                "Sales Country", "Price", "Price Currency", "Quantity",
                "Earnings", "Earnings Currency", "Record Label"
            ]

            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                return Response(
                    {"error": f"Missing required columns", "detected": list(df.columns)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            records_created = 0
            for _, row in df.iterrows():
                # Clean numeric values
                def clean_number(value):
                    if pd.isna(value):
                        return 0
                    return float(re.sub(r"[^\d.]", "", str(value)))

                earnings = clean_number(row["Earnings"])

                # Lookup artist
                artist_obj = Artists.objects.filter(ArtistsName=str(row["Artist"]).strip()).first()
                artist_id = artist_obj.id if artist_obj else None

                # ✅ ArtistShare calculation
                artist_share = 0
                if artist_obj:
                    try:
                        percentage = float(artist_obj.StreamingDownloadPercentageShare or 0)
                        artist_share = round(earnings * (percentage / 100), 6)
                    except Exception:
                        print("Error occured. percentage not found")
                else:
                    artist_share = round(earnings * (20 / 100), 6)

                BoomPlayRecordRoyalty.objects.create(
                    YearQuarter=quarter,
                    Artist_id=artist_id,
                    TransactionDate=row["Transaction Date"],
                    TrackID=row["Track/Video/Album ID"],
                    TrackTitle=row["Track/Video/Album Title"],
                    AlbumName=row["Album Name"],
                    ArtistName=row["Artist"],
                    UPC=row["UPC"],
                    ISRC=row["ISRC"],
                    TransactionType=row["Transaction Type"],
                    ProductType=row["Product Type"],
                    SalesCountry=row["Sales Country"],
                    Price=row["Price"],
                    PriceCurrency=row["Price Currency"],
                    Quantity=row["Quantity"],
                    Earnings=earnings,
                    EarningsCurrency=row["Earnings Currency"],
                    RecordLabel=row["Record Label"],
                    ArtistShare=artist_share,
                )
                records_created += 1

            # Step 1: Get distinct ArtistName from BoomPlayRecordRoyalty for this quarter
            royalty_artists = BoomPlayRecordRoyalty.objects.filter(
                YearQuarter=quarter
            ).values_list("ArtistName", flat=True).distinct()

            # Step 2: Get all existing Artists, mapped artists, and already inserted artists
            existing_artists = set(Artists.objects.values_list("ArtistsName", flat=True))
            mapped_artists = set(ArtistsMapping.objects.values_list("MappedArtist", flat=True))
            already_inserted = set(ArtistsTemporalLocation.objects.values_list("ArtistName", flat=True))

            # Step 3: Filter out unwanted names
            missing_artists = [
                artist.strip()
                for artist in royalty_artists
                if artist and artist.strip() not in existing_artists
                and artist.strip() not in mapped_artists
                and artist.strip() not in already_inserted
            ]

            # Step 4: Bulk insert remaining artists
            new_entries = [ArtistsTemporalLocation(ArtistName=artist) for artist in missing_artists]

            if new_entries:
                ArtistsTemporalLocation.objects.bulk_create(new_entries, batch_size=100)
            
            Quater.objects.create(YearQuater=quarter,FileName="boomplay")
            return Response({"message": f"Boomplay royalty sheet uploaded successfully"}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        finally:
            default_storage.delete(file_path)



class UploadKSevenRoyaltyAPIView(APIView):
    permission_classes = []

    def post(self, request, *args, **kwargs):
        file = request.FILES.get("kseven_file")
        quarter = request.data.get("quarter")

        if not file:
            return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)
        if not quarter:
            return Response({"error": "Quarter is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Prevent duplicate upload for this quarter
        #reset_all_tables()
        try:
            if Quater.objects.filter(YearQuater=quarter, FileName="kseven").exists():
                return Response({"error": "KSeven royalty file already uploaded for this quarter"}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            pass

        file_path = default_storage.save(file.name, file)

        try:
            # Read file (supports both Excel and CSV)
            if file.name.endswith(".csv") or file.name.endswith(".txt"):
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path, engine="openpyxl")

            # Normalize column names
            df.columns = [col.strip() for col in df.columns]

            # ✅ Required columns based on your model and uploaded file
            required_columns = [
                "Contract ID", "Contract Name", "Catalog No", "Artist", "Title", "Identifier",
                "Format", "Sales", "Country", "Returns", "PPU", "Amount", "Royalty Amount"
            ]

            missing = [col for col in required_columns if col not in df.columns]
            if missing:
                return Response(
                    {"error": f"Missing required columns", "detected": list(df.columns)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            records_created = 0
            entries = []

            for _, row in df.iterrows():
                # Clean numeric fields
                def clean_number(value):
                    if pd.isna(value):
                        return 0
                    return float(re.sub(r"[^\d.]", "", str(value)))

                royalty_amount = clean_number(row["Royalty Amount"])
                artist_share = round(royalty_amount * 0.2, 6)  # ✅ 20% of RoyaltyAmount

                artist_obj = Artists.objects.filter(ArtistsName=str(row["Artist"]).strip()).first()
                artist_id = artist_obj.id if artist_obj else None

                entries.append(KSEVENRecordRoyalty(
                    YearQuarter=quarter,
                    Artist_id=artist_id,
                    ContractID=row["Contract ID"],
                    ContractName=row["Contract Name"],
                    CatalogNo=row["Catalog No"],
                    ArtistName=row["Artist"],
                    Title=row["Title"],
                    Identifier=row["Identifier"],
                    Format=row["Format"],
                    Sales=row["Sales"],
                    Country=row["Country"],
                    Returns=row["Returns"],
                    PPU=row["PPU"],
                    Amount=row["Amount"],
                    RoyaltyAmount=royalty_amount,
                    ArtistShare=artist_share,
                ))

                records_created += 1

            # Bulk create for efficiency
            KSEVENRecordRoyalty.objects.bulk_create(entries, batch_size=500)

            # Track artists not yet mapped or created
            royalty_artists = KSEVENRecordRoyalty.objects.filter(
                YearQuarter=quarter
            ).values_list("ArtistName", flat=True).distinct()

            existing_artists = set(Artists.objects.values_list("ArtistsName", flat=True))
            mapped_artists = set(ArtistsMapping.objects.values_list("MappedArtist", flat=True))
            already_inserted = set(ArtistsTemporalLocation.objects.values_list("ArtistName", flat=True))

            missing_artists = [
                artist.strip()
                for artist in royalty_artists
                if artist and artist.strip() not in existing_artists
                and artist.strip() not in mapped_artists
                and artist.strip() not in already_inserted
            ]

            new_entries = [ArtistsTemporalLocation(ArtistName=artist) for artist in missing_artists]
            if new_entries:
                ArtistsTemporalLocation.objects.bulk_create(new_entries, batch_size=100)

            # Save quarter record
            Quater.objects.create(YearQuater=quarter, FileName="kseven")

            return Response({"message": f"KSeven royalty sheet uploaded successfully"},
                            status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        finally:
            default_storage.delete(file_path)


class QuaterListView(generics.ListAPIView):
    queryset = Quater.objects.all().order_by("-id")
    serializer_class = QuaterSerializer



class QuaterDetailByYearView(generics.RetrieveAPIView):
    permission_classes = []
    serializer_class = QuaterSerializer
    lookup_field = "YearQuater"
    queryset = Quater.objects.all()



class ArtistsTemporalLocationListView(generics.ListAPIView):
    queryset = ArtistsTemporalLocation.objects.all()
    serializer_class = ArtistsTemporalLocationSerializer



class CreateArtistMappingAPIView(APIView):
    def post(self, request, *args, **kwargs):
        main_artist_name = request.data.get("main-artist")
        mapped_artist = request.data.get("mapped-artist")

        try:

            if not main_artist_name or not mapped_artist:
                return Response(
                    {"error": "MainArtistName and MappedArtist are required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            main_artist_name = main_artist_name.strip()
            mapped_artist = mapped_artist.strip()

            # Step 1: Check if mapping already exists
            mapping_exists = ArtistsMapping.objects.filter(
                 MappedArtist=mapped_artist
            ).exists()

            if mapping_exists:
                # Still clean temporal table if exists
                print(mapped_artist)
                ArtistsTemporalLocation.objects.filter(ArtistName=mapped_artist).delete()

                return Response({"message": "Artist already mapped"},status=status.HTTP_200_OK)

            # Step 2: Create new mapping
            mapping_obj = ArtistsMapping.objects.create(
                MainArtistName=main_artist_name,
                MappedArtist=mapped_artist,
            )

            # Step 3: Delete from ArtistsTemporalLocation if exists
            ArtistsTemporalLocation.objects.filter(
                ArtistName=mapped_artist
            ).delete()

            return Response(
                {
                    "message": "Artist mapping created successfully"
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        main_artist_name = request.data.get("main-artist")
        mapped_artist = request.data.get("mapped-artist")

        try:

            if not main_artist_name or not mapped_artist:
                return Response(
                    {"error": "MainArtistName and MappedArtist are required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            main_artist_name = main_artist_name.strip()
            mapped_artist = mapped_artist.strip()

            # Step 1: Check if mapping already exists
            exististingArtist = ArtistsMapping.objects.get(MappedArtist=mapped_artist)
            exististingArtist.MainArtistName = main_artist_name
            exististingArtist.save()

            return Response(
                {
                    "message": "Artist remapped successfully"
                },
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def zip_file(artistName, quarter,dollar,pounds,tax):
    zip_buffer = BytesIO()

    # Get buffers from your functions
    pdf_buffer = create_arstist_statement_pdf(artistName, quarter,dollar,pounds,tax)
    excel_buffer = create_arstist_statement_csv(artistName, quarter,dollar,pounds,tax)  

    if pdf_buffer and excel_buffer:

        # Ensure both buffers are rewound
        pdf_buffer.seek(0)
        excel_buffer.seek(0)

        # Create zip in memory
        with zipfile.ZipFile(zip_buffer, "w") as zf:
            zf.writestr(f"{quarter}_{artistName}_RoyaltyAccountStatement.pdf", pdf_buffer.getvalue())
            zf.writestr(f"{quarter}_{artistName}_RoyaltyAccountStatement.xlsx", excel_buffer.getvalue())

        zip_buffer.seek(0)
        return zip_buffer
    else:
        return None


class RunAccountingAPIView(APIView):
    permission_classes = []

    def get(self, request, quarter,dollar,pounds,tax, *args, **kwargs):
        
        master_zip_buffer = BytesIO()
        with zipfile.ZipFile(master_zip_buffer, 'w') as master_zf:
            artist_data = Artists.objects.all()
            for artist in artist_data:
                artistName = artist.ArtistsName
                if artistName is not None or artistName != "":
                    zip_buffer = zip_file(artistName,quarter,dollar,pounds,tax)
                    if zip_buffer:    
                        master_zf.writestr(f"{quarter}_{artistName}_RoyaltyAccountStatement.zip", zip_buffer.getvalue())
                    else:
                        print("No pdf or excel generated for this artist")
        master_zip_buffer.seek(0)  
        response = HttpResponse(master_zip_buffer, content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename={quarter}_artist-royalty-summary.zip'
        return response

class ArtistsRoyaltyAPIView(APIView):
    permission_classes = []
    def get(self, request, artist, quarter, royalty, *args, **kwargs):
        artist_data = arstist_royalty_view(artist, quarter, royalty)

        return Response(
                {
                    "artistData": artist_data
                },
                status=status.HTTP_201_CREATED,
            )

    def post(self, request, *args, **kwargs):
        artist = request.data.get("artist")
        quarter = request.data.get("quarter")
        royalty = request.data.get("royalty")

        try:
            artist_data = export_arstist_royalty(artist, quarter, royalty)
            if artist_data: 
                response = HttpResponse(artist_data, content_type='application/zip')
                response['Content-Disposition'] = f'attachment; filename={artist}_RoyaltySummary_{quarter}.xlsx'
                return response
            else:
                return Response({"error": "No Artist Data Found"}, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

class MappedArtistsListView(generics.ListAPIView):
    queryset = ArtistsMapping.objects.all().order_by("-id")
    serializer_class = ArtistsMappingSerializer



class ResolveIssuesAPIView(APIView):
    def post(self, request, *args, **kwargs):
        quater = request.data.get("quater")
        royalty = request.data.get("royalty")

        try:

            if not quater or not royalty:
                return Response(
                    {"error": "Royalty Name and Quater are required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            quater = quater.strip()
            royalty = royalty.strip()

            if royalty == "premier":
                quater_exists = FiftyOneLexRecordRoyalty.objects.filter(
                    YearQuarter=quater
                ).exists()
                if quater_exists:
                    FiftyOneLexRecordRoyalty.objects.filter(YearQuarter=quater).delete()
                    Quater.objects.filter(YearQuater=quater,FileName=royalty).delete()
                    return Response({"message": "Record deleted successfully"},status=status.HTTP_200_OK)
                else:
                    return Response({"error": "Royalty does not exist"},status=status.HTTP_400_BAD_REQUEST)
                
            elif royalty == "ioda":
                quater_exists = IODARecordRoyalty.objects.filter(
                    YearQuarter=quater
                ).exists()
                if quater_exists:
                    IODARecordRoyalty.objects.filter(YearQuarter=quater).delete()
                    Quater.objects.filter(YearQuater=quater,FileName=royalty).delete()
                    return Response({"message": "Record deleted successfully"},status=status.HTTP_200_OK)
                else:
                    return Response({"error": "Royalty does not exist"},status=status.HTTP_400_BAD_REQUEST)
                
            elif royalty == "tuneafrique":
                quater_exists = TuneAfriqueRecordRoyalty.objects.filter(
                    YearQuarter=quater
                ).exists()
                if quater_exists:
                    TuneAfriqueRecordRoyalty.objects.filter(YearQuarter=quater).delete()
                    Quater.objects.filter(YearQuater=quater,FileName=royalty).delete()
                    return Response({"message": "Record deleted successfully"},status=status.HTTP_200_OK)
                else:
                    return Response({"error": "Royalty does not exist"},status=status.HTTP_400_BAD_REQUEST)
            
            elif royalty == "boomplay":
                quater_exists = BoomPlayRecordRoyalty.objects.filter(
                    YearQuarter=quater
                ).exists()
                if quater_exists:
                    BoomPlayRecordRoyalty.objects.filter(YearQuarter=quater).delete()
                    Quater.objects.filter(YearQuater=quater,FileName=royalty).delete()
                    return Response({"message": "Record deleted successfully"},status=status.HTTP_200_OK)
                else:
                    return Response({"error": "Royalty does not exist"},status=status.HTTP_400_BAD_REQUEST)
            
            elif royalty == "kseven":
                quater_exists = KSEVENRecordRoyalty.objects.filter(
                    YearQuarter=quater
                ).exists()
                if quater_exists:
                    KSEVENRecordRoyalty.objects.filter(YearQuarter=quater).delete()
                    Quater.objects.filter(YearQuater=quater,FileName=royalty).delete()
                    return Response({"message": "Record deleted successfully"},status=status.HTTP_200_OK)
                else:
                    return Response({"error": "Royalty does not exist"},status=status.HTTP_400_BAD_REQUEST)
            
            else:
                return Response({"error": "Royalty not found"},status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)




class AddArtistLoanAdvancesAPIView(APIView):

    def post(self, request, *args, **kwargs):
        artist_name = request.data.get("artist_name")
        amount = request.data.get("amount")
        description = request.data.get("description")

        try:
            if not artist_name or not amount or not description:
                return Response(
                    {"error": "ArtistName, Amount and Description are required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            artist_name = artist_name.strip()
            description = description.strip()

            current_date_str = datetime.now().strftime("%d-%m-%Y")
            current_date = datetime.strptime(current_date_str, "%d-%m-%Y")
            date_value =  current_date.strftime("%d-%m-%Y")

            # Step 1: Check if mapping already exists  
            artistbalance_exists = ArtistsTotalBalance.objects.filter(ArtistName=artist_name).first()

            if artistbalance_exists:
                val = float(amount or 0) + float(artistbalance_exists.Amount or 0)
                artistbalance_exists.Amount = val
                artistbalance_exists.save()
                ArtistsLoanAdvances.objects.create(ArtistName=artist_name,Description=description,Amount=amount,DateIssued = date_value)
            else:
                ArtistsTotalBalance.objects.create(ArtistName=artist_name,Amount=amount)
                ArtistsLoanAdvances.objects.create(ArtistName=artist_name,Description=description,Amount=amount,DateIssued = date_value)
            return Response({"message": "Loan/Advance added successfully"},status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AddArtistDeductionsAPIView(APIView):

    def post(self, request, *args, **kwargs):
        artist_name = request.data.get("artist_name")
        amount = request.data.get("amount")
        quater = request.data.get("quater")

        try:
            if not artist_name or not amount or not quater:
                return Response(
                    {"error": "ArtistName, Amount and quater are required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            artist_name = artist_name.strip()
            
            current_date_str = datetime.now().strftime("%d-%m-%Y")
            current_date = datetime.strptime(current_date_str, "%d-%m-%Y")
            date_value =  current_date.strftime("%d-%m-%Y")

            # Step 1: Check if mapping already exists  
            artistbalance_exists = ArtistsTotalBalance.objects.filter(ArtistName=artist_name).first()

            if artistbalance_exists:
                debt =  round(float(artistbalance_exists.Amount or 0),2)
                amt  = round(float(amount or 0),2)
                if debt < amt :
                    return Response(
                    {"error": "Deduction amount is above the debt owing"},
                    status=status.HTTP_400_BAD_REQUEST,
                    )
                val = debt - amt
                artistbalance_exists.Amount = val
                artistbalance_exists.save()
                ArtistsDeductions.objects.create(ArtistName=artist_name,Quarter=quater,Amount=amt,DateDeducted=date_value)
            else:
                return Response(
                    {"error": "Artist does not have pending debt"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
                
            return Response({"message": "Deduction added successfully"},status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    
    def get(self, request, artist, quarter, *args, **kwargs):
        
        artist_name = artist.strip()
        quarter = quarter.strip()
        artist_deduction = (
                    ArtistsDeductions.objects
                    .filter(ArtistName=artist_name, Quarter=quarter)
                    .values()
                )
        deduct_value = artist_deduction.aggregate(deduct_value=Sum('Amount'))['deduct_value'] or 0
        return Response(
                {
                    "artistDeduction": deduct_value
                },
                status=status.HTTP_201_CREATED,
            )


class ArtistsLoanAdvancesListView(generics.ListAPIView):
    queryset = ArtistsLoanAdvances.objects.all().order_by("-id")
    serializer_class = ArtistsLoanAdvancesSerializer

class ArtistsBalancesListView(generics.ListAPIView):
    queryset = ArtistsTotalBalance.objects.all().order_by("-id")
    serializer_class = ArtistsBalancesSerializer

class ArtistsDeductionsListView(generics.ListAPIView):
    queryset = ArtistsDeductions.objects.all().order_by("-id")
    serializer_class = ArtistsDeductionsSerializer
    

class MakeArtistPaymentAPIView(APIView):
    permission_classes = []
    @transaction.atomic
    def post(self, request):
        artist_name = request.data.get("artist_name")
        quarter = request.data.get("quarter")
        amount_to_pay = Decimal(request.data.get("amount") or 0)
        paid_by = request.data.get("paid_by")

        if not artist_name or not quarter or not amount_to_pay:
            return Response({"error": "Missing required fields"}, status=status.HTTP_400_BAD_REQUEST)
        
        artist_name = artist_name.strip()

        # Get artist balance
        artist_balance = ArtistsFinalBalance.objects.filter(
            ArtistName=artist_name
        ).first()

        if not artist_balance:
            return Response({"error": f"Artist royalty balance not found, make sure you run account for {quarter}"}, status=status.HTTP_404_NOT_FOUND)
        paid_status = ""
        remaining_balance = 0.00
        availableBalance = artist_balance.BalanceAmount + artist_balance.prevBalance
        if availableBalance < amount_to_pay:
            return Response({"error": "Insufficient balance, check amount entered"}, status=status.HTTP_400_BAD_REQUEST)
        elif round(availableBalance,2) == round(amount_to_pay,2):
            artist_balance.BalanceAmount = 0.00
            artist_balance.prevBalance = 0.00
            artist_balance.Status = "paid"
            artist_balance.save()
            paid_status = "Full Paymnet"
        elif round(availableBalance,2) > round(amount_to_pay,2):
            # Update balances
            bal = round(availableBalance - amount_to_pay,2)
            artist_balance.BalanceAmount = 0.00
            artist_balance.prevBalance = bal
            artist_balance.Status = "partially_paid"
            artist_balance.save()
            paid_status = "Part Payment"
            remaining_balance = bal

        # Record payment
        ref = f"PAY-{uuid.uuid4().hex[:8].upper()}"

        payment = ArtistPayment.objects.create(
            ArtistName=artist_name,
            Quarter=quarter,
            AmountPaid=amount_to_pay,
            PaymentRef=ref,
            PaidBy=paid_by,
            Status=paid_status,
            RemainingBalance = remaining_balance,
            InvoiceUrl = ""
        )

        # Generate invoice PDF
        invoice_pdf_url = generate_payment_invoice(payment, logo_path="media/logo.png")
        

        artist_payment = ArtistPayment.objects.filter(
            PaymentRef=ref
        ).first()

        artist_payment.InvoiceUrl = invoice_pdf_url
        artist_payment.save()

        return Response({
            "message": "Payment recorded successfully",
            "invoice_url": invoice_pdf_url,  
            "payment_ref": payment.PaymentRef
        }, status=status.HTTP_201_CREATED)
    

    def get(self, request, artist_name, *args, **kwargs):
        if not artist_name:
            return Response({"error": "Missing required artist fields"}, status=status.HTTP_400_BAD_REQUEST)

        artist_name = artist_name.strip()
        print(artist_name)
        # Get artist balance
        artist_balance = ArtistsFinalBalance.objects.filter(
            ArtistName=artist_name
        ).first()

        if not artist_balance:
            return Response({"error": f"Artist royalty balance not found, make sure you run account for this current quarter"}, status=status.HTTP_404_NOT_FOUND)

        availableBalance = artist_balance.BalanceAmount + artist_balance.prevBalance


        return Response(
                {
                    "artistName": artist_name,
                    "artistBalance":availableBalance
                },
                status=status.HTTP_201_CREATED,
            )

class ArtistsPaymentsListView(generics.ListAPIView):
    queryset = ArtistPayment.objects.all().order_by("-id")
    serializer_class = ArtistsPaymentSerializer

class ResetDatabaseAPIView(APIView):

    def get(self, request, *args, **kwargs):
        try:
            reset_all_tables()
            return Response({"message": "Database reset successful"   },status=status.HTTP_201_CREATED,)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)



class UserQuarterAPIView(APIView):

    def post(self, request, *args, **kwargs):
        quater = request.data.get("quater")
        try:
            if not quater:
                return Response({"error": "Quater are required."},status=status.HTTP_400_BAD_REQUEST,)
            quater = quater.strip() 
            quater_exists = UserQuater.objects.filter(YearQuater=quater).first()
            if quater_exists:
                return Response({"error": "Quater already exist."},status=status.HTTP_400_BAD_REQUEST,)
               
            UserQuater.objects.create(YearQuater=quater,Status="")
           
            return Response({"message": "YearQuarter added successfully"},status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk=None, *args, **kwargs):
        try:
            quater = UserQuater.objects.get(pk=pk)
            quater.delete()
            return Response(
                {"message": f"Quater deleted successfully."},
                status=status.HTTP_200_OK,
            )
        except UserQuater.DoesNotExist:
            return Response(
                {"error": f"Quater with id {pk} not found."},
                status=status.HTTP_404_NOT_FOUND,
            )



class UserQuaterAPIListView(generics.ListAPIView):
    queryset = UserQuater.objects.all().order_by("-id")
    serializer_class = UserQuaterSerializer

