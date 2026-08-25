from django.db import connection, OperationalError
from datetime import datetime
from django.db.models import Q,Sum, OuterRef, Subquery
from .models import Artists, BoomPlayRecordRoyalty,FiftyOneLexRecordRoyalty,IODARecordRoyalty,TuneAfriqueRecordRoyalty,KSEVENRecordRoyalty,Quater,ArtistsMapping





def arstist_royalty_view(artist,quarter,royalty):

    try:

        # Get mapped artists for this main artist
        mapped_artists = list(
            ArtistsMapping.objects.filter(MainArtistName=artist.strip())
            .values_list("MappedArtist", flat=True)
        )

        if mapped_artists:
            # Filter by both artist_name and mapped artists
            filters = Q(YearQuarter=quarter) & (
                Q(ArtistName=artist.strip()) | Q(ArtistName__in=mapped_artists)
            )
        else:
            # Fallback: filter only by artist_name
            filters = Q(YearQuarter=quarter) & Q(ArtistName=artist.strip())

        if royalty == "premier":
            artist_data = (
                FiftyOneLexRecordRoyalty.objects.filter(filters)
                .values("TrackName", "Vendor", "ReleaseName", "LabelName")
                .annotate(
                    total_paid=Sum("ToBePaidUSD"),
                    total_artist_share=Sum("ArtistShare"),
                )
                .order_by("TrackName")
            )
        elif royalty == "ioda":
            artist_data = (
                IODARecordRoyalty.objects.filter(filters)
                .values("TrackName", "ProductName", "ImprintLabel")
                .annotate(
                    total_paid=Sum("LabelShareNetReceipts"),
                    total_artist_share=Sum("ArtistShare"),
                )
                .order_by("TrackName")
            )
        elif royalty == "tuneafrique":
            artist_data = (
                TuneAfriqueRecordRoyalty.objects.filter(filters)
                .values("TrackName", "AlbumName")
                .annotate(
                    total_paid=Sum("RevShareArtist"),
                    total_artist_share=Sum("ArtistShare"),
                ).order_by("TrackName")
            )
        elif royalty == "boomplay":
            artist_data = (
                BoomPlayRecordRoyalty.objects.filter(filters)
                .values("TrackTitle", "AlbumName")
                .annotate(
                    total_paid=Sum("Earnings"),
                    total_artist_share=Sum("ArtistShare"),
                )
                .order_by("TrackTitle")
            )

        elif royalty == "kseven":
            artist_data = (
                KSEVENRecordRoyalty.objects.filter(filters)
                .values("Title", "ContractName")
                .annotate(
                    total_paid=Sum("RoyaltyAmount"),
                    total_artist_share=Sum("ArtistShare"),
                )
                .order_by("Title")
            )

        if artist_data.exists():
            total_paid = 0
            total_artist_share = 0
            label_name = ""
            # release_name = "" 
            for row in artist_data:
                total_paid = total_paid +  float(row.get("total_paid") or 0)
                total_artist_share = total_artist_share + float(row.get("total_artist_share") or 0)
            return {
                "data":artist_data,
                "total_artist_share":round(total_artist_share,4),
                "earnings":round(total_paid,4)
            }
        else:
            return None
    except Exception as e:
        print(e)
        return None

   
    return data


