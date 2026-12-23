from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import secrets


class PasswordResetCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_codes')
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    used = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    @classmethod
    def create_for_user(cls, user):
        cls.objects.filter(user=user, used=False).update(used=True)
        code = f'{secrets.randbelow(900000) + 100000:06d}'
        return cls.objects.create(user=user, code=code)

    def is_valid(self):
        if self.used:
            return False
        age = timezone.now() - self.created_at
        return age.total_seconds() <= 15 * 60


class WebUnlockCode(models.Model):
    """Server-issued web unlock code for a paid app. Generic across apps via app_key."""
    app_key = models.CharField(max_length=64, db_index=True)
    email = models.EmailField(db_index=True)
    code = models.CharField(max_length=32, unique=True)
    paypal_txn_id = models.CharField(max_length=128, blank=True, null=True, unique=True)
    paypal_payer_id = models.CharField(max_length=64, blank=True, default='')
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=8, blank=True, default='USD')
    status = models.CharField(max_length=20, default='active')  # active, used, revoked
    metadata = models.JSONField(default=dict, blank=True)
    valid_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    @classmethod
    def generate_code(cls, prefix='FBK-WEB'):
        # Readable, hard-to-guess code.
        token = secrets.token_hex(4).upper()
        return f'{prefix}-{token[:4]}-{token[4:]}'

    @classmethod
    def create_for_payment(cls, *, app_key, email, prefix='FBK-WEB', paypal_txn_id=None,
                           paypal_payer_id='', amount=None, currency='USD', metadata=None, valid_until=None):
        if paypal_txn_id:
            existing = cls.objects.filter(paypal_txn_id=paypal_txn_id).first()
            if existing:
                return existing, False
        for _ in range(10):
            code = cls.generate_code(prefix=prefix)
            if not cls.objects.filter(code=code).exists():
                break
        obj = cls.objects.create(
            app_key=app_key,
            email=email.lower().strip(),
            code=code,
            paypal_txn_id=paypal_txn_id or None,
            paypal_payer_id=paypal_payer_id or '',
            amount=amount,
            currency=currency or 'USD',
            metadata=metadata or {},
            valid_until=valid_until,
        )
        return obj, True

    def is_currently_valid(self):
        if self.status != 'active':
            return False
        if self.valid_until and timezone.now() > self.valid_until:
            return False
        return True


class FamilyChain(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]

    name = models.CharField(max_length=120)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    owner_admin_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='family_chains',
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} (owner={self.owner_admin_user_id})'


class FamilyMember(models.Model):
    RELATION_CHOICES = [
        ('Self', 'Self'), ('Spouse', 'Spouse'), ('Child', 'Child'),
        ('Parent', 'Parent'), ('Sibling', 'Sibling'), ('Family', 'Family'),
        ('Friend', 'Friend'), ('Other', 'Other'),
    ]
    ROLE_CHOICES = [('admin', 'Admin'), ('member', 'Member'), ('viewer', 'Viewer')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='family_members')
    name = models.CharField(max_length=100)
    relation = models.CharField(max_length=20, choices=RELATION_CHOICES, default='Other')
    email = models.EmailField(blank=True, null=True)
    is_registered = models.BooleanField(default=False)
    send_reports = models.BooleanField(default=False)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='member')
    can_view_all = models.BooleanField(default=False)
    family_chain_id = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_admin = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.relation})"


class Expense(models.Model):
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='expenses')
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.CharField(max_length=50, default='Other')
    category_id = models.IntegerField(null=True, blank=True)
    family_chain_id = models.IntegerField(null=True, blank=True)
    date = models.DateTimeField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.description} - ${self.amount}"


class Mile(models.Model):
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='miles')
    description = models.CharField(max_length=200)
    miles = models.DecimalField(max_digits=8, decimal_places=2)
    purpose = models.CharField(max_length=50, default='Other')
    category_id = models.IntegerField(null=True, blank=True)
    family_chain_id = models.IntegerField(null=True, blank=True)
    date = models.DateTimeField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.description} - {self.miles} miles"


class Hour(models.Model):
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='hours')
    description = models.CharField(max_length=200)
    hours = models.DecimalField(max_digits=6, decimal_places=2)
    activity = models.CharField(max_length=50, default='Other')
    family_chain_id = models.IntegerField(null=True, blank=True)
    date = models.DateTimeField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.description} - {self.hours} hours"


class Income(models.Model):
    SOURCE_CHOICES = [
        ('Salary', 'Salary'), ('Business', 'Business'), ('Investment', 'Investment'),
        ('Rental', 'Rental'), ('Other', 'Other'),
    ]
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='incomes')
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='Other')
    family_chain_id = models.IntegerField(null=True, blank=True)
    date = models.DateTimeField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.description} - ${self.amount}"


class Deduction(models.Model):
    CATEGORY_CHOICES = [
        ('Medical', 'Medical'), ('Charitable', 'Charitable'), ('Education', 'Education'),
        ('Business', 'Business'), ('Home Office', 'Home Office'), ('Other', 'Other'),
    ]
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='deductions')
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='Other')
    date = models.DateTimeField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.description} - ${self.amount}"


class Depreciation(models.Model):
    METHOD_CHOICES = [
        ('MACRS', 'MACRS'), ('Straight-Line', 'Straight-Line'),
        ('Section 179', 'Section 179'), ('Bonus Depreciation', 'Bonus Depreciation'),
        ('Other', 'Other'),
    ]
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='depreciations')
    asset_name = models.CharField(max_length=200)
    original_cost = models.DecimalField(max_digits=12, decimal_places=2)
    purchase_date = models.DateTimeField()
    method = models.CharField(max_length=30, choices=METHOD_CHOICES, default='Straight-Line')
    useful_life_years = models.IntegerField()
    current_year_depreciation = models.DecimalField(max_digits=10, decimal_places=2)
    accumulated_depreciation = models.DecimalField(max_digits=12, decimal_places=2)
    book_value = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    synced = models.BooleanField(default=True)

    class Meta:
        ordering = ['-purchase_date']

    def __str__(self):
        return f"{self.asset_name} - {self.method}"
