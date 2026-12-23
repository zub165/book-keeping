import os
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from api.models import FamilyMember, FamilyChain


REVIEWER_EMAIL = os.environ.get(
    'FB_REVIEWER_EMAIL', 'reviewer.familybookkeeping@yahoo.com'
)
REVIEWER_PASSWORD = os.environ.get('FB_REVIEWER_PASSWORD', 'ReviewFB2026!')
REVIEWER_NAME = os.environ.get('FB_REVIEWER_NAME', 'Demo Parent')


class Command(BaseCommand):
    help = 'Create or reset the Play/App Store reviewer demo account'

    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(
            username='fb_reviewer',
            defaults={
                'email': REVIEWER_EMAIL,
                'first_name': 'Demo',
                'last_name': 'Parent',
                'is_active': True,
            },
        )
        user.email = REVIEWER_EMAIL
        user.set_password(REVIEWER_PASSWORD)
        user.save()

        chain, _ = FamilyChain.objects.get_or_create(
            owner_admin_user=user,
            defaults={'name': 'Reviewer Demo Family', 'status': 'active'},
        )

        member, member_created = FamilyMember.objects.get_or_create(
            user=user,
            email=REVIEWER_EMAIL,
            defaults={
                'name': REVIEWER_NAME,
                'relation': 'Self',
                'role': 'admin',
                'can_view_all': True,
                'is_admin': True,
                'is_registered': True,
                'family_chain_id': chain.id,
                'created_at': timezone.now(),
                'updated_at': timezone.now(),
            },
        )
        if not member_created:
            member.name = REVIEWER_NAME
            member.family_chain_id = chain.id
            member.role = 'admin'
            member.is_admin = True
            member.can_view_all = True
            member.updated_at = timezone.now()
            member.save()

        action = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(f'{action} reviewer account'))
        self.stdout.write(f'  Email: {REVIEWER_EMAIL}')
        self.stdout.write(f'  Password: {REVIEWER_PASSWORD}')
        self.stdout.write(f'  Family chain: {chain.name} (id={chain.id})')
