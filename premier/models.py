from django.db import models

# Create your models here.
class Artists(models.Model):
    ArtistsName = models.CharField(max_length=255,blank=True,null=True )
    StreamingDownloadPercentageShare = models.CharField(max_length=255,blank=True,null=True )
    PublishingSynPercentageShare = models.CharField(max_length=255,blank=True,null=True )
    LessWHTTaxPercentage = models.CharField(max_length=255,blank=True,null=True )
    Email = models.CharField(max_length=255,blank=True,null=True )

    def __str__(self):
        return self.ArtistsName


class FiftyOneLexRecordRoyalty(models.Model):
    YearQuarter = models.CharField(max_length=255,blank=True,null=True)
    Artist = models.ForeignKey(Artists, on_delete=models.CASCADE,null=True, blank=True)
    Period = models.CharField(max_length=255,blank=True,null=True)
    ActivityPeriod = models.CharField(max_length=255,blank=True,null=True)
    Vendor = models.CharField(max_length=255,blank=True,null=True)
    LabelName = models.CharField(max_length=255,blank=True,null=True)
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    TrackName = models.CharField(max_length=255,blank=True,null=True)
    ReleaseName = models.CharField(max_length=255,blank=True,null=True)
    UPC = models.CharField(max_length=255,blank=True,null=True)
    ISRC = models.CharField(max_length=255,blank=True,null=True)
    Retailer = models.CharField(max_length=255,blank=True,null=True)
    Territory = models.CharField(max_length=255,blank=True,null=True)
    TransType = models.CharField(max_length=255,blank=True,null=True)
    Quantity = models.CharField(max_length=255,blank=True,null=True)
    SalesUSD = models.CharField(max_length=255,blank=True,null=True)
    ToBePaidUSD = models.CharField(max_length=255,blank=True,null=True)
    ArtistShare = models.CharField(max_length=255,blank=True,null=True)


    def __str__(self):
        return f"{self.ISRC} by {self.ArtistID.ArtistName}"


class BoomPlayRecordRoyalty(models.Model):
    YearQuarter = models.CharField(max_length=255,blank=True,null=True)
    Artist = models.ForeignKey(Artists, on_delete=models.CASCADE,null=True, blank=True)
    TransactionDate = models.CharField(max_length=255,blank=True,null=True)
    TrackID = models.CharField(max_length=255,blank=True,null=True)
    TrackTitle = models.CharField(max_length=255,blank=True,null=True)
    AlbumName = models.CharField(max_length=255,blank=True,null=True)
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    UPC = models.CharField(max_length=255,blank=True,null=True)
    ISRC = models.CharField(max_length=255,blank=True,null=True)
    TransactionType = models.CharField(max_length=255,blank=True,null=True)
    ProductType = models.CharField(max_length=255,blank=True,null=True)
    SalesCountry = models.CharField(max_length=255,blank=True,null=True)
    Price = models.CharField(max_length=255,blank=True,null=True)
    PriceCurrency = models.CharField(max_length=255,blank=True,null=True)
    Quantity = models.CharField(max_length=255,blank=True,null=True)
    ArtistShare = models.CharField(max_length=255,blank=True,null=True)
    Earnings = models.CharField(max_length=255,blank=True,null=True)
    EarningsCurrency = models.CharField(max_length=255,blank=True,null=True)
    RecordLabel = models.CharField(max_length=255,blank=True,null=True)

    def __str__(self):
        return f"{self.TrackID} by {self.ArtistID.ArtistName}"


class TuneAfriqueRecordRoyalty(models.Model):
    YearQuarter = models.CharField(max_length=255,blank=True,null=True)
    Artist = models.ForeignKey(Artists, on_delete=models.CASCADE,null=True, blank=True)
    ReportStartDate = models.CharField(max_length=255,blank=True,null=True)
    TrackName = models.CharField(max_length=255,blank=True,null=True)
    AlbumName = models.CharField(max_length=255,blank=True,null=True)
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    ISRC = models.CharField(max_length=255,blank=True,null=True)
    TotalPlays = models.CharField(max_length=255,blank=True,null=True)
    Country = models.CharField(max_length=255,blank=True,null=True)
    DSP = models.CharField(max_length=255,blank=True,null=True)
    RevShareArtist = models.CharField(max_length=255,blank=True,null=True)
    RevShareTuneAfrique = models.CharField(max_length=255,blank=True,null=True)
    ArtistShare = models.CharField(max_length=255,blank=True,null=True)
    

    def __str__(self):
        return f"{self.ISRC} by {self.ArtistID.ArtistName}"


class IODARecordRoyalty(models.Model):
    YearQuarter = models.CharField(max_length=255,blank=True,null=True)
    Artist = models.ForeignKey(Artists, on_delete=models.CASCADE,null=True, blank=True)
    Period = models.CharField(max_length=255,blank=True,null=True)
    ActivityPeriod = models.CharField(max_length=255,blank=True,null=True)
    ProductName = models.CharField(max_length=255,blank=True,null=True)
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    TrackName = models.CharField(max_length=255,blank=True,null=True)
    TrackArtist = models.CharField(max_length=255,blank=True,null=True)
    OrchardUPC = models.CharField(max_length=255,blank=True,null=True)
    ManufacturerUPC = models.CharField(max_length=255,blank=True,null=True)
    ISRC = models.CharField(max_length=255,blank=True,null=True)
    Retailer = models.CharField(max_length=255,blank=True,null=True)
    Territory = models.CharField(max_length=255,blank=True,null=True)
    ProjectCode = models.CharField(max_length=255,blank=True,null=True)
    ProductCode = models.CharField(max_length=255,blank=True,null=True)
    ImprintLabel = models.CharField(max_length=255,blank=True,null=True)
    Volume = models.CharField(max_length=255,blank=True,null=True)
    TrackNo = models.CharField(max_length=255,blank=True,null=True)
    TransType = models.CharField(max_length=255,blank=True,null=True)
    UnitPrice = models.CharField(max_length=255,blank=True,null=True)
    TransTypeDescription = models.CharField(max_length=255,blank=True,null=True)
    ActualPrice = models.CharField(max_length=255,blank=True,null=True)
    Quantity = models.CharField(max_length=255,blank=True,null=True)
    Total = models.CharField(max_length=255,blank=True,null=True)
    ArtistShare = models.CharField(max_length=255,blank=True,null=True)
    AdjustedTotal = models.CharField(max_length=255,blank=True,null=True)
    SplitRate = models.CharField(max_length=255,blank=True,null=True)
    ProjectCode = models.CharField(max_length=255,blank=True,null=True)
    LabelShareNetReceipts = models.CharField(max_length=255,blank=True,null=True)
    RingtonePublishing = models.CharField(max_length=255,blank=True,null=True)
    Publishing = models.CharField(max_length=255,blank=True,null=True)
    CloudPublishing = models.CharField(max_length=255,blank=True,null=True)
    MechAdministrativeFee = models.CharField(max_length=255,blank=True,null=True)
    PreferredCurrency = models.CharField(max_length=255,blank=True,null=True)

    def __str__(self):
        return f"{self.ISRC} by {self.ArtistID.ArtistName}"


class KSEVENRecordRoyalty(models.Model):
    YearQuarter = models.CharField(max_length=255,blank=True,null=True)
    Artist = models.ForeignKey(Artists, on_delete=models.CASCADE,null=True, blank=True)
    ContractID = models.CharField(max_length=255,blank=True,null=True)
    ContractName = models.CharField(max_length=255,blank=True,null=True)
    CatalogNo = models.CharField(max_length=255,blank=True,null=True)
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    Title = models.CharField(max_length=255,blank=True,null=True)
    Identifier = models.CharField(max_length=255,blank=True,null=True)
    Format = models.CharField(max_length=255,blank=True,null=True)
    Sales = models.CharField(max_length=255,blank=True,null=True)
    Country = models.CharField(max_length=255,blank=True,null=True)
    Returns = models.CharField(max_length=255,blank=True,null=True)
    PPU = models.CharField(max_length=255,blank=True,null=True)
    Amount = models.CharField(max_length=255,blank=True,null=True)
    RoyaltyAmount = models.CharField(max_length=255,blank=True,null=True)
    ArtistShare = models.CharField(max_length=255,blank=True,null=True)

    def __str__(self):
        return self.ArtistID.ArtistName


class Quater(models.Model):
    YearQuater = models.CharField(max_length=255,blank=True,null=True)
    FileName = models.CharField(max_length=255,blank=True,null=True)
    Status = models.CharField(max_length=255,blank=True,null=True)
    def __str__(self):
        return self.YearQuater


class ArtistsMapping(models.Model):
    MainArtistName = models.CharField(max_length=255,blank=True,null=True )
    MappedArtist = models.CharField(max_length=255,blank=True,null=True )
    
    def __str__(self):
        return self.MainArtistName 

class ArtistsTemporalLocation(models.Model):
    ArtistName = models.CharField(max_length=255,blank=True,null=True )
    
    def __str__(self):
        return self.ArtistName 

class ArtistsLoanAdvances(models.Model):
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    Amount = models.CharField(max_length=255,blank=True,null=True)
    Description = models.CharField(max_length=255,blank=True,null=True)
    DateIssued = models.CharField(max_length=255,blank=True,null=True)
    
    def __str__(self):
        return self.ArtistName 

class ArtistsTotalBalance(models.Model):
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    Amount = models.CharField(max_length=255,blank=True,null=True)
    
    def __str__(self):
        return self.ArtistName 

class ArtistsDeductions(models.Model):
    ArtistName = models.CharField(max_length=255,blank=True,null=True)
    Amount = models.CharField(max_length=255,blank=True,null=True)
    Quarter = models.CharField(max_length=255,blank=True,null=True)
    DateDeducted = models.CharField(max_length=255,blank=True,null=True)
    
    def __str__(self):
        return self.ArtistName


class ArtistsTotalRoyaltyBalance(models.Model):
    ArtistName = models.CharField(max_length=255)
    Quarter = models.CharField(max_length=255)
    Amount = models.DecimalField(max_digits=12, decimal_places=3, default=0.000)
    
    def __str__(self):
        return f"{self.ArtistName} ({self.Quarter})"


class ArtistsFinalBalance(models.Model):
    ArtistName = models.CharField(max_length=255)
    BalanceAmount = models.DecimalField(max_digits=12, decimal_places=3, default=0.000)
    Status = models.CharField(max_length=50, default="not_paid")
    prevBalance = models.DecimalField(max_digits=12, decimal_places=3, default=0.000)

    def __str__(self):
        return f"{self.ArtistName} ({self.Quarter})"


class ArtistPayment(models.Model):
    ArtistName = models.CharField(max_length=255)
    Quarter = models.CharField(max_length=255)
    AmountPaid = models.DecimalField(max_digits=12, decimal_places=3)
    PaymentDate = models.DateTimeField(auto_now_add=True)
    PaymentRef = models.CharField(max_length=100, unique=True)
    PaymentNote = models.TextField(blank=True, null=True)
    PaidBy = models.CharField(max_length=255, blank=True, null=True)
    Status = models.CharField(max_length=50)  
    RemainingBalance = models.DecimalField(max_digits=12, decimal_places=3)
    InvoiceUrl = models.TextField(blank=True, null=True)
    def __str__(self):
        return f"{self.ArtistName} - {self.Quarter} - {self.AmountPaid}"


class UserQuater(models.Model):

    YearQuater = models.CharField(max_length=255,blank=True,null=True)
    Status = models.CharField(max_length=255,blank=True,null=True)
    def __str__(self):
        return self.YearQuater         
            
    