
# tasks.py

import os

import pandas as pd

from celery import shared_task
from django.core.cache import cache
from django.core.files.storage import default_storage

from .models import (
    Quater,
    Artists,
    ArtistsMapping,
    ArtistsTemporalLocation,
    FiftyOneLexRecordRoyalty,
)


PROGRESS_PREFIX = "royalty_upload:"


def save_progress(job_id, **data):
    """Update the existing progress information without losing other fields."""
    key = f"{PROGRESS_PREFIX}{job_id}"
    current = cache.get(key, {})
    current.update(data)
    cache.set(key, current, timeout=86400)

def read_csv_flexible(path, **kwargs):
        """Try multiple encodings to read large CSV safely."""
        for enc in ["utf-8-sig", "cp1252", "latin1", "ISO-8859-1"]:
            try:
                return pd.read_csv(path, encoding=enc, dtype=str, **kwargs)
            except UnicodeDecodeError:
                continue
        raise ValueError("Unable to decode CSV file with tested encodings")



def clean_headers(chunk, rename_map):
    """Normalize column names to match the royalty model fields."""
    chunk = chunk.loc[
        :,
        ~chunk.columns.astype(str).str.contains("^Unnamed"),
    ].copy()

    chunk.columns = (
        chunk.columns.astype(str)
        .str.strip()
        .str.replace(r"\s+", "_", regex=True)
        .str.replace(r"[^0-9a-zA-Z_]", "", regex=True)
    )

    chunk.rename(columns=rename_map, inplace=True)
    return chunk


@shared_task(bind=True)
def process_royalty_upload(self,file_path,original_filename,quarter,job_id,):
    records_created = 0
    processed_rows = 0

    try:
        save_progress(
            job_id,
            status="processing",
            stage="Detecting file headers",
            progress=1,
            processed_rows=0,
            records_created=0,
            error=None,
        )

        is_csv = original_filename.lower().endswith(".csv")

        # --------------------------------------------------
        # STEP 1: Detect the header row
        # --------------------------------------------------
        if is_csv:
            df_raw = read_csv_flexible(
                file_path,
                header=None,
                nrows=500,
            )
        else:
            df_raw = pd.read_excel(
                file_path,
                engine="openpyxl",
                header=None,
                nrows=500,
            )
            # encoding = None

        header_row = None

        for i in range(len(df_raw)):
            row_empty = all(
                pd.isna(value) or str(value).strip() == ""
                for value in df_raw.iloc[i]
            )

            if row_empty:
                header_row = i + 1
                break

        if header_row is None or header_row >= len(df_raw):
            raise ValueError(
                "Could not detect column headers. "
                "Make sure you are uploading the Premier royalty file."
            )


        # Skip the first metadata/index column.
        usecols = list(range(1, df_raw.shape[1]))

        required_columns = [
            "YearQuarter",
            "Period",
            "ActivityPeriod",
            "Vendor",
            "LabelName",
            "ArtistName",
            "TrackName",
            "ReleaseName",
            "UPC",
            "ISRC",
            "Retailer",
            "Territory",
            "TransType",
            "Quantity",
            "SalesUSD",
            "ToBePaidUSD",
        ]

        rename_map = {
            "Sales_USD": "SalesUSD",
            "SalesUSD": "SalesUSD",
            "2_B_Paid_USD": "ToBePaidUSD",
            "ToBePaid_USD": "ToBePaidUSD",
        }

        # --------------------------------------------------
        # STEP 2: Prepare the reader and determine row count
        # --------------------------------------------------
        save_progress(
            job_id,
            stage="Preparing royalty records",
            progress=3,
        )

        if is_csv:
            # Count data rows in chunks so the frontend can
            # display a meaningful processing percentage.
            total_rows = 0

            counter = pd.read_csv(
                file_path,
                header=header_row,
                usecols=usecols,
                dtype=str,
                chunksize=50000,
                # encoding=encoding,
                encoding="latin1",
            )

            for count_chunk in counter:
                total_rows += len(count_chunk)

            if total_rows == 0:
                raise ValueError("The uploaded file contains no royalty records.")

            reader = pd.read_csv(
                file_path,
                header=header_row,
                usecols=usecols,
                dtype=str,
                chunksize=5000,
                # encoding=encoding,
                encoding="latin1"
            )

        else:
            # Preserves your existing Excel-reading behavior.
            # See the Excel scalability note below.
            excel_df = pd.read_excel(
                file_path,
                engine="openpyxl",
                header=header_row,
                usecols=usecols,
                dtype=str,
            )

            total_rows = len(excel_df)

            if total_rows == 0:
                raise ValueError("The uploaded file contains no royalty records.")

            reader = (
                excel_df.iloc[start:start + 5000]
                for start in range(0, total_rows, 5000)
            )

        # --------------------------------------------------
        # STEP 3: Load artist shares once instead of querying
        # the Artists table for every royalty row.
        # --------------------------------------------------
        save_progress(
            job_id,
            stage="Loading artist information",
            progress=5,
        )

        artist_shares = {}

        for artist in Artists.objects.all().only(
            "id",
            "ArtistsName",
            "StreamingDownloadPercentageShare",
        ).iterator(chunk_size=5000):

            name = artist.ArtistsName

            if name and name not in artist_shares:
                try:
                    percentage = float(
                        artist.StreamingDownloadPercentageShare or 0
                    )
                except (TypeError, ValueError):
                    percentage = 0

                artist_shares[name] = (artist.id, percentage)

        # --------------------------------------------------
        # STEP 4: Process royalty records in chunks
        # --------------------------------------------------
        save_progress(
            job_id,
            stage="Importing royalty records",
            progress=5,
        )

        objs = []
        last_progress = 5

        for chunk in reader:
            chunk = clean_headers(chunk, rename_map)

            missing_columns = [
                col for col in required_columns
                if col not in chunk.columns
            ]

            if missing_columns:
                raise ValueError(
                    f"Missing required columns: {missing_columns}. "
                    f"Detected columns: {list(chunk.columns)}"
                )

            for row in chunk.itertuples(index=False, name=None):
                # Convert each row into a dictionary using the
                # normalized column names.
                cleaned_row = {
                    col: (
                        str(value).strip()
                        if pd.notnull(value)
                        else ""
                    )
                    for col, value in zip(chunk.columns, row)
                }

                artist_name = cleaned_row.get("ArtistName")
                artist_info = artist_shares.get(artist_name)

                artist_id = None

                try:
                    to_be_paid = float(
                        cleaned_row.get("ToBePaidUSD") or 0
                    )
                except (TypeError, ValueError):
                    to_be_paid = 0

                if artist_info:
                    artist_id, percentage = artist_info
                else:
                    percentage = 20

                artist_share = round(
                    to_be_paid * (percentage / 100),
                    6,
                )

                objs.append(
                    FiftyOneLexRecordRoyalty(
                        YearQuarter=cleaned_row.get("YearQuarter"),
                        Period=cleaned_row.get("Period"),
                        ActivityPeriod=cleaned_row.get("ActivityPeriod"),
                        Vendor=cleaned_row.get("Vendor"),
                        LabelName=cleaned_row.get("LabelName"),
                        ArtistName=artist_name,
                        TrackName=cleaned_row.get("TrackName"),
                        ReleaseName=cleaned_row.get("ReleaseName"),
                        UPC=cleaned_row.get("UPC"),
                        ISRC=cleaned_row.get("ISRC"),
                        Retailer=cleaned_row.get("Retailer"),
                        Territory=cleaned_row.get("Territory"),
                        TransType=cleaned_row.get("TransType"),
                        Quantity=cleaned_row.get("Quantity"),
                        SalesUSD=cleaned_row.get("SalesUSD"),
                        ToBePaidUSD=cleaned_row.get("ToBePaidUSD"),
                        Artist_id=artist_id,
                        ArtistShare=artist_share,
                    )
                )

                # Keep memory usage bounded.
                if len(objs) >= 1000:
                    batch_size = len(objs)

                    FiftyOneLexRecordRoyalty.objects.bulk_create(
                        objs,
                        batch_size=1000,
                    )

                    records_created += batch_size
                    objs = []

            # All rows in this chunk have been prepared and any
            # pending insert batch has been saved.
            processed_rows += len(chunk)

            # Flush any remaining records from this chunk.
            if objs:
                batch_size = len(objs)

                FiftyOneLexRecordRoyalty.objects.bulk_create(
                    objs,
                    batch_size=1000,
                )

                records_created += batch_size
                objs = []

            # Reserve 95–100% for finalization.
            progress = 5 + int(
                (processed_rows / total_rows) * 90
            )
            progress = min(progress, 95)

            # Avoid excessive progress-cache writes.
            if progress != last_progress or processed_rows == total_rows:
                save_progress(
                    job_id,
                    status="processing",
                    stage="Importing royalty records",
                    progress=progress,
                    processed_rows=processed_rows,
                    total_rows=total_rows,
                    records_created=records_created,
                )

                last_progress = progress

        # --------------------------------------------------
        # STEP 5: Find missing artists
        # --------------------------------------------------
        save_progress(
            job_id,
            stage="Identifying missing artists",
            progress=96,
            processed_rows=processed_rows,
            total_rows=total_rows,
            records_created=records_created,
        )

        royalty_artists = (
            FiftyOneLexRecordRoyalty.objects
            .filter(YearQuarter=quarter)
            .values_list("ArtistName", flat=True)
            .distinct()
        )

        existing_artists = set(
            Artists.objects.values_list("ArtistsName", flat=True)
        )

        mapped_artists = set(
            ArtistsMapping.objects.values_list("MappedArtist", flat=True)
        )

        already_inserted = set(
            ArtistsTemporalLocation.objects.values_list(
                "ArtistName", flat=True
            )
        )

        missing_artists = {
            artist.strip()
            for artist in royalty_artists.iterator(chunk_size=5000)
            if artist
            and artist.strip()
            and artist.strip() not in existing_artists
            and artist.strip() not in mapped_artists
            and artist.strip() not in already_inserted
        }

        print("missing_artists",missing_artists)

        save_progress(
            job_id,
            stage="Saving missing artists",
            progress=98,
            records_created=records_created,
        )

        new_entries = [
            ArtistsTemporalLocation(ArtistName=artist)
            for artist in missing_artists
        ]

        if new_entries:
            ArtistsTemporalLocation.objects.bulk_create(new_entries,batch_size=1000,)

        # --------------------------------------------------
        # STEP 6: Mark quarter as uploaded
        # --------------------------------------------------
        Quater.objects.create(YearQuater=quarter, FileName="premier")

        save_progress(
            job_id,
            status="completed",
            stage="Import completed",
            progress=100,
            processed_rows=processed_rows,
            total_rows=total_rows,
            records_created=records_created,
            message="FiftyoneLex royalty uploaded successfully",
            error=None,
        )

        return {
            "job_id": job_id,
            "records_created": records_created,
            "processed_rows": processed_rows,
            "status": "completed",
        }

    except Exception as exc:
        save_progress(
            job_id,
            status="failed",
            stage="Import failed",
            progress=0,
            processed_rows=processed_rows,
            records_created=records_created,
            error=str(exc),
        )

        raise

    finally:
        if default_storage.exists(file_path):
            default_storage.delete(file_path)
