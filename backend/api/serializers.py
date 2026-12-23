from rest_framework import serializers
from django.contrib.auth.models import User
from django.utils import timezone
from .models import FamilyChain, FamilyMember, Expense, Mile, Hour, Income, Deduction, Depreciation
from .chain_utils import get_user_chain


class FamilyChainSerializer(serializers.ModelSerializer):
    owner_admin_user_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = FamilyChain
        fields = [
            'id',
            'name',
            'status',
            'owner_admin_user_id',
            'created_at',
            'updated_at',
        ]


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class FamilyMemberSerializer(serializers.ModelSerializer):
    familyChainId = serializers.IntegerField(source='family_chain_id', allow_null=True, required=False)
    isRegistered = serializers.BooleanField(source='is_registered', required=False)
    sendReports = serializers.BooleanField(source='send_reports', required=False)
    canViewAll = serializers.BooleanField(source='can_view_all', required=False)
    isActive = serializers.BooleanField(source='is_active', required=False)
    isAdmin = serializers.BooleanField(source='is_admin', required=False)
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = FamilyMember
        fields = [
            'id', 'name', 'relation', 'email', 'familyChainId',
            'isRegistered', 'sendReports', 'role', 'canViewAll',
            'isActive', 'isAdmin', 'createdAt', 'updatedAt', 'synced',
        ]

    def _apply_snake_case_aliases(self, data):
        aliases = {
            'chain_id': 'familyChainId',
            'is_registered': 'isRegistered',
            'send_reports': 'sendReports',
            'can_view_all': 'canViewAll',
            'is_active': 'isActive',
            'is_admin': 'isAdmin',
            'created_at': 'createdAt',
            'updated_at': 'updatedAt',
        }
        for snake, camel in aliases.items():
            if snake in data and camel not in data:
                data[camel] = data.get(snake)
        return data

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = self._apply_snake_case_aliases(dict(data))
        return super().to_internal_value(data)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['chain_id'] = data.get('familyChainId')
        data['is_registered'] = data.get('isRegistered')
        data['send_reports'] = data.get('sendReports')
        data['can_view_all'] = data.get('canViewAll')
        data['is_active'] = data.get('isActive')
        data['is_admin'] = data.get('isAdmin')
        data['created_at'] = data.get('createdAt')
        data['updated_at'] = data.get('updatedAt')
        return data

    def create(self, validated_data):
        now = timezone.now()
        validated_data.setdefault('is_registered', False)
        validated_data.setdefault('send_reports', False)
        validated_data.setdefault('can_view_all', False)
        validated_data.setdefault('is_active', True)
        validated_data.setdefault('is_admin', False)
        validated_data.setdefault('synced', True)
        validated_data.setdefault('created_at', now)
        validated_data.setdefault('updated_at', now)
        request = self.context.get('request')
        if request is not None and validated_data.get('family_chain_id') is None:
            chain = get_user_chain(request.user)
            if chain is not None:
                validated_data['family_chain_id'] = chain.id
        return super().create(validated_data)


class ExpenseSerializer(serializers.ModelSerializer):
    familyMemberId = serializers.IntegerField(source='family_member_id', allow_null=True, required=False)
    familyMemberName = serializers.CharField(source='family_member.name', read_only=True)
    categoryId = serializers.IntegerField(source='category_id', allow_null=True, required=False)
    familyChainId = serializers.IntegerField(source='family_chain_id', allow_null=True, required=False)
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = Expense
        fields = [
            'id', 'description', 'amount', 'category', 'categoryId',
            'familyChainId', 'date', 'notes', 'familyMemberId',
            'familyMemberName', 'createdAt', 'updatedAt', 'synced',
        ]


class MileSerializer(serializers.ModelSerializer):
    familyMemberId = serializers.IntegerField(source='family_member_id', allow_null=True, required=False)
    familyMemberName = serializers.CharField(source='family_member.name', read_only=True)
    categoryId = serializers.IntegerField(source='category_id', allow_null=True, required=False)
    familyChainId = serializers.IntegerField(source='family_chain_id', allow_null=True, required=False)
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = Mile
        fields = [
            'id', 'description', 'miles', 'purpose', 'categoryId',
            'familyChainId', 'date', 'notes', 'familyMemberId',
            'familyMemberName', 'createdAt', 'updatedAt', 'synced',
        ]


class HourSerializer(serializers.ModelSerializer):
    familyMemberId = serializers.IntegerField(source='family_member_id', allow_null=True, required=False)
    familyMemberName = serializers.CharField(source='family_member.name', read_only=True)
    familyChainId = serializers.IntegerField(source='family_chain_id', allow_null=True, required=False)
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = Hour
        fields = [
            'id', 'description', 'hours', 'activity', 'familyChainId',
            'date', 'notes', 'familyMemberId', 'familyMemberName',
            'createdAt', 'updatedAt', 'synced',
        ]


class IncomeSerializer(serializers.ModelSerializer):
    familyMemberId = serializers.IntegerField(source='family_member_id', allow_null=True, required=False)
    familyMemberName = serializers.CharField(source='family_member.name', read_only=True)
    familyChainId = serializers.IntegerField(source='family_chain_id', allow_null=True, required=False)
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = Income
        fields = [
            'id', 'description', 'amount', 'source', 'familyChainId',
            'date', 'notes', 'familyMemberId', 'familyMemberName',
            'createdAt', 'updatedAt', 'synced',
        ]


class DeductionSerializer(serializers.ModelSerializer):
    familyMemberId = serializers.IntegerField(source='family_member_id', allow_null=True, required=False)
    familyMemberName = serializers.CharField(source='family_member.name', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = Deduction
        fields = [
            'id', 'description', 'amount', 'category', 'date', 'notes',
            'familyMemberId', 'familyMemberName', 'createdAt', 'updatedAt', 'synced',
        ]


class DepreciationSerializer(serializers.ModelSerializer):
    familyMemberId = serializers.IntegerField(source='family_member_id', allow_null=True, required=False)
    familyMemberName = serializers.CharField(source='family_member.name', read_only=True)
    assetName = serializers.CharField(source='asset_name')
    originalCost = serializers.DecimalField(source='original_cost', max_digits=12, decimal_places=2)
    purchaseDate = serializers.DateTimeField(source='purchase_date')
    usefulLifeYears = serializers.IntegerField(source='useful_life_years')
    currentYearDepreciation = serializers.DecimalField(
        source='current_year_depreciation', max_digits=10, decimal_places=2, required=False
    )
    accumulatedDepreciation = serializers.DecimalField(
        source='accumulated_depreciation', max_digits=12, decimal_places=2, required=False
    )
    bookValue = serializers.DecimalField(
        source='book_value', max_digits=12, decimal_places=2, required=False
    )
    createdAt = serializers.DateTimeField(source='created_at', required=False)
    updatedAt = serializers.DateTimeField(source='updated_at', required=False)

    class Meta:
        model = Depreciation
        fields = [
            'id', 'assetName', 'originalCost', 'purchaseDate', 'method',
            'usefulLifeYears', 'currentYearDepreciation',
            'accumulatedDepreciation', 'bookValue', 'notes',
            'familyMemberId', 'familyMemberName', 'createdAt', 'updatedAt', 'synced',
        ]

    def validate(self, attrs):
        cost = float(attrs.get('original_cost') or 0)
        years = int(attrs.get('useful_life_years') or 5)
        if cost > 0 and years > 0:
            if attrs.get('current_year_depreciation') is None:
                annual = round(cost / years, 2)
                attrs['current_year_depreciation'] = annual
            if attrs.get('accumulated_depreciation') is None:
                attrs['accumulated_depreciation'] = attrs['current_year_depreciation']
            if attrs.get('book_value') is None:
                attrs['book_value'] = round(
                    cost - float(attrs['accumulated_depreciation']), 2
                )
        return attrs


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password', 'password_confirm']
        extra_kwargs = {'username': {'required': False}}

    def validate(self, attrs):
        confirm = attrs.pop('password_confirm', attrs['password'])
        if attrs['password'] != confirm:
            raise serializers.ValidationError("Passwords don't match")
        email = (attrs.get('email') or '').strip()
        if not attrs.get('username'):
            base = email.split('@')[0] if email and '@' in email else 'user'
            username = base
            suffix = 1
            while User.objects.filter(username=username).exists():
                username = f'{base}{suffix}'
                suffix += 1
            attrs['username'] = username
        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user
