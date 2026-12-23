import os
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from api.models import FamilyMember, FamilyChain
from api.chain_utils import assign_chain_to_user_records


DEMO_EMAIL = os.environ.get('FB_DEMO_EMAIL', 'demo@familybookkeeping.app')
DEMO_USERNAME = os.environ.get('FB_DEMO_USERNAME', 'demo')
DEMO_PASSWORD = os.environ.get('FB_DEMO_PASSWORD', 'Demo123!')
DEMO_NAME = os.environ.get('FB_DEMO_NAME', 'Demo Account')


class Command(BaseCommand):
    help = 'Create or reset the simple demo account (username demo)'

    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(
            username=DEMO_USERNAME,
            defaults={
                'email': DEMO_EMAIL,
                'first_name': 'Demo',
                'last_name': 'Account',
                'is_active': True,
            },
        )
        user.email = DEMO_EMAIL
        user.set_password(DEMO_PASSWORD)
        user.save()

        chain, _ = FamilyChain.objects.get_or_create(
            owner_admin_user=user,
            defaults={'name': 'Demo Family', 'status': 'active'},
        )

        member, member_created = FamilyMember.objects.get_or_create(
            user=user,
            relation='Self',
            defaults={
                'name': DEMO_NAME,
                'email': DEMO_EMAIL,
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
            member.name = DEMO_NAME
            member.email = DEMO_EMAIL
            member.family_chain_id = chain.id
            member.role = 'admin'
            member.is_admin = True
            member.can_view_all = True
            member.updated_at = timezone.now()
            member.save()

        assign_chain_to_user_records(user, chain)

        action = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(f'{action} demo account'))
        self.stdout.write(f'  Username: {DEMO_USERNAME}')
        self.stdout.write(f'  Email: {DEMO_EMAIL}')
        self.stdout.write(f'  Password: {DEMO_PASSWORD}')
        self.stdout.write(f'  Family chain: {chain.name} (id={chain.id})')
