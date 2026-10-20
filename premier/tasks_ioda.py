import os
import pandas as pd

from celery import shared_task
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.db import transaction

from .models import (
    Quater,
    Artists,
    ArtistsMapping,
    ArtistsTemporalLocation,
    IODARecordRoyalty,
)


def update_ioda_progress(job_id, **updates):
    cache_key = f"royalty_upload:{job_id}"
    current = cache.get(cache_key, {})
    current.update(updates)
    cache.set(cache_key, current, timeout=86400)


def read_ioda_file(file_path, extension):
    """
    Read TXT, CSV, or Excel files.
    TXT files are tab-separated, matching the original upload logic.
    """
    if extension == ".txt":
        encodings = ["utf-8-sig", "cp1252", "latin1"]
        last_error = None

        for encoding in encodings:
            try:
                return pd.read_csv(
                    file_path,
                    sep="\t",
                    header=0,
                    dtype=str,
                    encoding=encoding,
                )
            except UnicodeDecodeError as exc:
                last_error = exc

        raise last_error

    if extension == ".csv":
        encodings = ["utf-8-sig", "cp1252", "latin1"]
        last_error = None

        for encoding in encodings:
            try:
                return pd.read_csv(
                    file_path,
                    header=0,
                    dtype=str,
                    encoding=encoding,
                )
            except UnicodeDecodeError as exc:
                last_error = exc

        raise last_error

    if extension in [".xlsx", ".xlsm"]:
        return pd.read_excel(
            file_path,
            engine="openpyxl",
            header=0,
            dtype=str,
        )

    if extension == ".xls":
        return pd.read_excel(
            file_path,
            header=0,
            dtype=str,
        )

    raise ValueError(
        "Unsupported file format. Upload a TXT, CSV, XLS, XLSX, or XLSM file."
    )


@shared_task(bind=True)
def process_ioda_upload(self, file_path, quarter, job_id):
    records_created = 0
    processed_rows = 0

    try:
        update_ioda_progress(
            job_id,
            status="processing",
            stage="Reading IODA file",
            progress=0,
            processed_rows=0,
            records_created=0,
            error=None,
        )

        absolute_path = default_storage.path(file_path)
        extension = os.path.splitext(file_path)[1].lower()

        df = read_ioda_file(absolute_path, extension)

        update_ioda_progress(
            job_id,
            stage="Validating columns",
            progress=5,
        )

        # Drop empty/unnamed columns.
        df = df.loc[
            :,
            ~df.columns.astype(str).str.contains(
                r"^Unnamed",
                case=False,
                regex=True,
            ),
        ]

        # Normalize column names.
        df.columns = (
            df.columns.astype(str)
            .str.strip()
            .str.replace(r"\s+", "", regex=True)
            .str.replace(r"[^0-9a-zA-Z]", "", regex=True)
        )

        # Original IODA header mapping.
        header_map = {
            "Period": "Period",
            "ActivityPeriod": "ActivityPeriod",
            "Retailer": "Retailer",
            "Territory": "Territory",
            "OrchardUPC": "OrchardUPC",
            "ManufacturersUPC": "ManufacturerUPC",
            "ProjectCode": "ProjectCode",
            "ProductCode": "ProductCode",
            "ImprintLabel": "ImprintLabel",
            "ArtistName": "ArtistName",
            "ProductName": "ProductName",
            "TrackName": "TrackName",
            "TrackArtist": "TrackArtist",
            "ISRC": "ISRC",
            "Volume": "Volume",
            "Track": "TrackNo",
            "TransType": "TransType",
            "TransTypeDescription": "TransTypeDescription",
            "UnitPrice": "UnitPrice",
            "Discount": None,
            "ActualPrice": "ActualPrice",
            "Quantity": "Quantity",
            "Total": "Total",
            "AdjustedTotal": "AdjustedTotal",
            "SplitRate": "SplitRate",
            "LabelShareNetReceipts": "LabelShareNetReceipts",
            "RingtonePublishing": "RingtonePublishing",
            "CloudPublishing": "CloudPublishing",
            "Publishing": "Publishing",
            "MechAdministrativeFee": "MechAdministrativeFee",
            "PreferredCurrency": "PreferredCurrency",
        }

        df.rename(
            columns={
                key: value
                for key, value in header_map.items()
                if value
            },
            inplace=True,
        )

        required_columns = [
            value for value in header_map.values() if value
        ]

        missing_columns = [
            col for col in required_columns
            if col not in df.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing required columns: {missing_columns}. "
                f"Detected columns: {list(df.columns)}"
            )

        total_rows = len(df)

        update_ioda_progress(
            job_id,
            stage="Processing royalty records",
            progress=5 if total_rows else 90,
        )

        # All database modifications are in one transaction.
        # Any exception inside this block rolls back its database writes.
        with transaction.atomic():

            for index, (_, row) in enumerate(
                df.iterrows(),
                start=1,
            ):
                cleaned_row = {
                    col: (
                        str(row[col]).strip()
                        if pd.notnull(row[col])
                        else ""
                    )
                    for col in df.columns
                }

                # Find artist.
                artist_obj = Artists.objects.filter(ArtistsName=cleaned_row.get("ArtistName")).first()

                artist_id = artist_obj.id if artist_obj else None

                # Calculate artist share.
                artist_share = 0

                total = float(cleaned_row.get("LabelShareNetReceipts") or 0)

                if artist_obj:
                    try:
                        percentage = float(artist_obj.StreamingDownloadPercentageShare or 0)
                        artist_share = round(total * (percentage / 100),6)
                    except (TypeError, ValueError):
                        print("Error occurred; no percentage obtained")
                else:
                    artist_share = round(total * (20 / 100), 6)

                IODARecordRoyalty.objects.create(
                    YearQuarter=quarter,
                    Artist_id=artist_id,
                    **{
                        col: cleaned_row.get(col)
                        for col in required_columns
                        if col not in ["Artist", "ArtistShare"]
                    },
                    ArtistShare=artist_share,
                )

                records_created += 1
                processed_rows = index

                # Update progress periodically.
                if index % 100 == 0 or index == total_rows:
                    percentage = (
                        5 + int((index / total_rows) * 85)
                        if total_rows
                        else 90
                    )

                    update_ioda_progress(
                        job_id,
                        stage="Processing royalty records",
                        progress=min(90, percentage),
                        processed_rows=processed_rows,
                        records_created=records_created,
                    )

            update_ioda_progress(
                job_id,
                stage="Finding missing artists",
                progress=92,
                processed_rows=processed_rows,
                records_created=records_created,
            )

            # Get distinct royalty artists for this quarter.
            royalty_artists = (
                IODARecordRoyalty.objects
                .filter(YearQuarter=quarter)
                .values_list("ArtistName", flat=True)
                .distinct()
            )

            existing_artists = set(
                Artists.objects.values_list(
                    "ArtistsName",
                    flat=True,
                )
            )

            mapped_artists = set(
                ArtistsMapping.objects.values_list(
                    "MappedArtist",
                    flat=True,
                )
            )

            already_inserted = set(
                ArtistsTemporalLocation.objects.values_list(
                    "ArtistName",
                    flat=True,
                )
            )

            missing_artists = [
                artist.strip()
                for artist in royalty_artists
                if artist
                and artist.strip() not in existing_artists
                and artist.strip() not in mapped_artists
                and artist.strip() not in already_inserted
            ]

            new_entries = [
                ArtistsTemporalLocation(ArtistName=artist)
                for artist in missing_artists
            ]

            if new_entries:
                ArtistsTemporalLocation.objects.bulk_create(
                    new_entries,
                    batch_size=100,
                )

            update_ioda_progress(
                job_id,
                stage="Finalizing upload",
                progress=97,
            )

            # The quarter is recorded only if the import succeeds.
            Quater.objects.create(YearQuater=quarter,FileName="ioda",)

        # The atomic block has committed successfully at this point.
        update_ioda_progress(
            job_id,
            status="completed",
            stage="Upload completed",
            progress=100,
            processed_rows=processed_rows,
            records_created=records_created,
            error=None,
        )

        return {
            "job_id": job_id,
            "records_created": records_created,
            "status": "completed",
        }

    except Exception as exc:
        # The atomic block rolls back before control reaches this handler.
        update_ioda_progress(
            job_id,
            status="failed",
            stage="Import failed",
            progress=0,
            processed_rows=processed_rows,
            records_created=0,
            error=str(exc),
        )
        raise

    finally:
        # Delete the temporary uploaded file on success or failure.
        try:
            default_storage.delete(file_path)
        except Exception as cleanup_error:
            print(
                f"Could not delete temporary IODA file: {cleanup_error}"
            )