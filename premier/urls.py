from django.contrib import admin
from django.urls import path,include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from .views import (RegisterView,
                    CustomTokenObtainPairView,
                    UserProfileView,
                    ForgotPasswordView,
                    PasswordResetConfirmView,
                    ArtistsViewSet,
                    BoomPlayRecordViewSet,
                    ksevenRecordViewSet,
                    FiftyOneLexRecordViewSet,
                    IODARecordViewSet,
                    TuneAfriqueRecordViewSet,
                    UploadArtistsView,
                    UploadRoyaltyAPIView,
                    UploadIODARoyaltyAPIView,
                    UploadKSevenRoyaltyAPIView,
                    QuaterDetailByYearView,
                    QuaterListView,
                    UploadTuneAfriqueRoyaltyAPIView,
                    UploadBoomplayRoyaltyAPIView,
                    RunAccountingAPIView,
                    ArtistsTemporalLocationListView,
                    CreateArtistMappingAPIView,
                    ArtistsRoyaltyAPIView,
                    MappedArtistsListView,
                    AddArtistAPIView,
                    ResolveIssuesAPIView,
                    AddArtistLoanAdvancesAPIView,
                    ArtistsLoanAdvancesListView,
                    ArtistsBalancesListView,
                    AddArtistDeductionsAPIView,
                    ArtistsDeductionsListView,
                    MakeArtistPaymentAPIView,
                    ArtistsPaymentsListView
                    )


router = DefaultRouter()

router.register('artists', ArtistsViewSet, basename = 'artists')
router.register('boomplay-records', BoomPlayRecordViewSet, basename = 'boomplay-records')
router.register('fiftyonelex-records', FiftyOneLexRecordViewSet, basename = 'fiftyonelex-records')
router.register('ioda-records', IODARecordViewSet, basename = 'ioda-records')
router.register('tuneafrique-records', TuneAfriqueRecordViewSet, basename = 'tuneafrique-records')
router.register('kseven-records', ksevenRecordViewSet, basename = 'kseven-records')



urlpatterns = [
    path('', include(router.urls)),
     # JWT token endpoints
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('profile/', UserProfileView.as_view(), name='user-profile'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('reset-password-confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path("upload-artists/", UploadArtistsView.as_view(), name="upload-artists"), 
    path("upload-artists/<int:pk>/", UploadArtistsView.as_view(), name="update-artists"), 
    path("upload-kseven/", UploadKSevenRoyaltyAPIView.as_view(), name="upload-kseven"),
    path("upload-fiftyonelex/", UploadRoyaltyAPIView.as_view(), name="upload-fiftyonelex"),
    path("upload-ioda/", UploadIODARoyaltyAPIView.as_view(), name="upload-ioda"),
    path("get-quaters/", QuaterListView.as_view(), name="quater-list"),
    path("get-quaters/<str:YearQuater>/", QuaterDetailByYearView.as_view(), name="quater-detail-by-year"),
    path("upload-tuneafrique/", UploadTuneAfriqueRoyaltyAPIView.as_view(), name="upload-tuneafrique"),
    path("upload-boomplay/", UploadBoomplayRoyaltyAPIView.as_view(), name="upload-boomplay"),
    path("run-account/<str:quarter>/<str:dollar>/<str:pounds>/<str:tax>/", RunAccountingAPIView.as_view(), name="run-account"),
    path("get-artists-temporal/", ArtistsTemporalLocationListView.as_view(), name="artists-temporal-list"),
    path("create-artist-mapping/", CreateArtistMappingAPIView.as_view(), name="create-artist-mapping"),
    path("get-artist-royalty/<str:artist>/<str:quarter>/<str:royalty>/", ArtistsRoyaltyAPIView.as_view(), name="get-artist-royalty"),
    path("get-mapped-artists/", MappedArtistsListView.as_view(), name="mapped-artists-list"),
    path("add-artist/", AddArtistAPIView.as_view(), name="add-artist"),
    path("resolve-issues/", ResolveIssuesAPIView.as_view(), name="resolve-issues"),
    path("add-loan-advances/", AddArtistLoanAdvancesAPIView.as_view(), name="add-loan-advances"),
    path("get-artists-loan-advances/", ArtistsLoanAdvancesListView.as_view(), name="get-artists-loan-advances"),
    path("get-artists-balances/", ArtistsBalancesListView.as_view(), name="get-artists-balances"),
    path("add-deduction/", AddArtistDeductionsAPIView.as_view(), name="add-deduction"),
    path("get-artists-deductions/", ArtistsDeductionsListView.as_view(), name="get-artists-deductions"),
    path("get-artist-balance/<str:artist_name>/", MakeArtistPaymentAPIView.as_view(), name="get-artist-balance"),
    path("make-artist-payment/", MakeArtistPaymentAPIView.as_view(), name="make-artist-payment"),
    path("get-artists-payments/", ArtistsPaymentsListView.as_view(), name="get-artists-payments"),

]



