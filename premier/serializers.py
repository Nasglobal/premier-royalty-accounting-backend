from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode,urlsafe_base64_decode
from django.utils.encoding import force_bytes
from django.core.mail import send_mail
from django.conf import settings
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from .models import Artists,IODARecordRoyalty,TuneAfriqueRecordRoyalty,BoomPlayRecordRoyalty,FiftyOneLexRecordRoyalty,KSEVENRecordRoyalty,Quater,ArtistsTemporalLocation,ArtistsMapping,ArtistsLoanAdvances,ArtistsTotalBalance,ArtistsDeductions,ArtistsTotalRoyaltyBalance,ArtistsFinalBalance,ArtistPayment,UserQuater



class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    access = serializers.SerializerMethodField(read_only=True)
    refresh = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'access', 'refresh']

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Username already exists.")
        return value

    def validate_email(self, value):
        if not value:
            raise serializers.ValidationError("Email is required.")
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email is already in use.")
        return value

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        return user  # only return user object

    def get_access(self, obj):
        refresh = RefreshToken.for_user(obj)
        return str(refresh.access_token)

    def get_refresh(self, obj):
        refresh = RefreshToken.for_user(obj)
        return str(refresh)


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email',]



class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        email = attrs.get("username")
        password = attrs.get("password")

        user = authenticate(username=email, password=password)  # uses custom backend

        if not user:
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account is disabled.")

        data = super().validate({
            "username": user.username,
            "password": password
        })

        data['user'] = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
        }

        return data


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        if not User.objects.filter(email=value).exists():
            raise serializers.ValidationError("No user is associated with this email.")
        return value

    def save(self, request):
        email = self.validated_data['email']
        user = User.objects.get(email=email)

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        # Replace with your frontend reset URL
        reset_url = f"http://localhost:3000/reset-password?uid={uid}&token={token}"

        subject = "Password Reset Requested"
        message = f"Hi {user.username},\n\nClick the link below to reset your password:\n{reset_url}\n\nIf you didn't request this, you can ignore this email."

        send_mail(subject, message, settings.EMAIL_HOST_USER, [email])


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(min_length=6)

    def validate(self, attrs):
        try:
            uid = urlsafe_base64_decode(attrs['uid']).decode()
            user = User.objects.get(pk=uid)
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            raise serializers.ValidationError("Invalid user identifier.")

        if not default_token_generator.check_token(user, attrs['token']):
            raise serializers.ValidationError("Invalid or expired token.")

        attrs['user'] = user
        return attrs

    def save(self):
        user = self.validated_data['user']
        new_password = self.validated_data['new_password']
        user.set_password(new_password)
        user.save()
        return user


class ArtistsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Artists
        fields = '__all__'


class FiftyOneLexRecordSerializer(serializers.ModelSerializer):
    artists = ArtistsSerializer(read_only=True)  # Nested display
    Artist_id = serializers.PrimaryKeyRelatedField(
        queryset=Artists.objects.all(), source='Artist', write_only=True
    )

    class Meta:
        model = FiftyOneLexRecordRoyalty
        fields = '__all__'


class BoomPlayRecordSerializer(serializers.ModelSerializer):
    artists = ArtistsSerializer(read_only=True)  # Nested display
    Artist_id = serializers.PrimaryKeyRelatedField(
        queryset=Artists.objects.all(), source='Artist', write_only=True
    )

    class Meta:
        model = BoomPlayRecordRoyalty
        fields = '__all__'


class TuneAfriqueRecordSerializer(serializers.ModelSerializer):
    artists = ArtistsSerializer(read_only=True)  # Nested display
    Artist_id = serializers.PrimaryKeyRelatedField(
        queryset=Artists.objects.all(), source='Artist', write_only=True
    )

    class Meta:
        model = TuneAfriqueRecordRoyalty
        fields = '__all__'


class IODARecordSerializer(serializers.ModelSerializer):
    artists = ArtistsSerializer(read_only=True)  # Nested display
    Artist_id = serializers.PrimaryKeyRelatedField(
        queryset=Artists.objects.all(), source='Artist', write_only=True
    )

    class Meta:
        model = IODARecordRoyalty
        fields = '__all__'
    

class KSEVENRecordSerializer(serializers.ModelSerializer):
    artists = ArtistsSerializer(read_only=True)  # Nested display
    Artist_id = serializers.PrimaryKeyRelatedField(
        queryset=Artists.objects.all(), source='Artist', write_only=True
    )

    class Meta:
        model = KSEVENRecordRoyalty
        fields = '__all__'

class QuaterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quater
        fields = ["id", "YearQuater", "FileName","Status"]


class ArtistsTemporalLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsTemporalLocation
        fields = ["id", "ArtistName"]


class ArtistsMappingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsMapping
        fields = ["id", "MainArtistName","MappedArtist"]


class ArtistsLoanAdvancesSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsLoanAdvances
        fields = '__all__'


class ArtistsBalancesSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsTotalBalance
        fields = '__all__'


class ArtistsDeductionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsDeductions
        fields = '__all__'

class ArtistsTotalRoyaltyBalanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsTotalRoyaltyBalance
        fields = '__all__'


class ArtistsFinalBalanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistsFinalBalance
        fields = '__all__'


class ArtistsPaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistPayment
        fields = '__all__'


class UserQuaterSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserQuater
        fields = ["id", "YearQuater","Status"]