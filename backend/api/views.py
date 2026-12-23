from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db.models import Sum, Q
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
import json
from .web_unlock import get_app_configs, get_app_config, make_unlock_token, load_unlock_token
try:
    import pandas as pd
    import openpyxl
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    pd = None
    openpyxl = None

from io import BytesIO, StringIO
import csv
import json
from datetime import datetime, timedelta
from .models import (
    PasswordResetCode,
    FamilyChain,
    FamilyMember,
    Expense,
    Mile,
    Hour,
    Income,
    Deduction,
    Depreciation,
)
from .serializers import (
    UserSerializer,
    FamilyChainSerializer,
    FamilyMemberSerializer, ExpenseSerializer,
    MileSerializer, HourSerializer, IncomeSerializer, DeductionSerializer,
    DepreciationSerializer, UserRegistrationSerializer
)
from .email_service import EmailService
from .chain_utils import get_user_chain, require_user_chain, assign_chain_to_user_records
from django.conf import settings as django_settings
from django.views.decorators.csrf import csrf_exempt
from decimal import Decimal, InvalidOperation
from .models import WebUnlockCode


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    return Response({'status': 'ok'})


def try_login(username=None, email=None, password=None):
    if username:
        user = authenticate(username=username, password=password)
        if user:
            return user
    if email:
        try:
            user_obj = User.objects.get(email=email)
            return authenticate(username=user_obj.username, password=password)
        except User.DoesNotExist:
            pass
    return None



def _web_unlock_apps():
    return get_app_configs()


def _get_web_unlock_app(app_key):
    return get_app_config(app_key)


def _paypal_verify_ipn(raw_body):
    """Verify IPN with PayPal. Returns True/False/None (None = could not verify)."""
    from urllib.request import Request, urlopen
    from urllib.error import URLError

    verify_url = getattr(django_settings, 'PAYPAL_IPN_VERIFY_URL', 'https://ipnpb.paypal.com/cgi-bin/webscr')
    try:
        req = Request(
            verify_url,
            data=b'cmd=_notify-validate&' + raw_body,
            headers={'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': 'FamilyBookkeeping-IPN-Verifier'},
            method='POST',
        )
        with urlopen(req, timeout=15) as resp:
            body = resp.read().decode('utf-8', errors='ignore').strip()
        if body == 'VERIFIED':
            return True
        if body == 'INVALID':
            return False
        return None
    except Exception:
        return None


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def paypal_web_unlock_ipn(request):
    """
    PayPal IPN endpoint. Configure this URL in PayPal IPN settings.
    Works as a shared rule for any app_key configured in WEB_UNLOCK_APPS.
    """
    raw_body = request.body or b''
    params = request.POST.dict()
    if not params:
        # Some clients send urlencoded body without POST parsing.
        from urllib.parse import parse_qs
        params = {k: v[0] for k, v in parse_qs(raw_body.decode('utf-8', errors='ignore')).items()}

    verified = _paypal_verify_ipn(raw_body)
    if verified is False:
        return HttpResponse('INVALID', status=400)
    if verified is None:
        # Don't issue codes when verification is unavailable; PayPal will retry.
        return HttpResponse('VERIFY_FAILED', status=503)

    payment_status = (params.get('payment_status') or '').strip().lower()
    txn_id = (params.get('txn_id') or '').strip()
    receiver_email = (params.get('receiver_email') or params.get('business') or '').strip().lower()
    payer_email = (params.get('payer_email') or '').strip().lower()
    payer_id = (params.get('payer_id') or '').strip()
    currency = (params.get('mc_currency') or '').strip().upper()
    amount_raw = (params.get('mc_gross') or params.get('mc_gross_1') or params.get('mc_amount3') or '').strip()
    item_number = (params.get('item_number') or params.get('custom') or '').strip()

    # item_number/custom carries app_key (recommended). Fallback to single configured app.
    apps = _web_unlock_apps()
    app_key = item_number if item_number in apps else (next(iter(apps.keys())) if len(apps) == 1 else '')
    app = _get_web_unlock_app(app_key)
    if not app:
        return HttpResponse('IGNORED_UNKNOWN_APP', status=200)

    if payment_status != 'completed':
        return HttpResponse('IGNORED_STATUS', status=200)
    if not txn_id or not payer_email:
        return HttpResponse('MISSING_FIELDS', status=200)

    receivers = [r.lower() for r in (app.get('receivers') or []) if r]
    if receivers and receiver_email not in receivers:
        return HttpResponse('IGNORED_RECEIVER', status=200)

    expected_currency = (app.get('currency') or 'USD').upper()
    if currency and currency != expected_currency:
        return HttpResponse('IGNORED_CURRENCY', status=200)

    expected_amount = str(app.get('amount') or '').strip()
    if expected_amount and amount_raw:
        try:
            if Decimal(amount_raw) < Decimal(expected_amount):
                return HttpResponse('IGNORED_AMOUNT', status=200)
        except (InvalidOperation, ValueError):
            return HttpResponse('BAD_AMOUNT', status=200)

    period_days = int(app.get('period_days') or 31)
    billing = (app.get('billing') or 'monthly').lower()
    valid_until = timezone.now() + timedelta(days=period_days) if billing in ('monthly', 'subscription', 'recurring') else None

    unlock, created = WebUnlockCode.create_for_payment(
        app_key=app_key,
        email=payer_email,
        prefix=app.get('code_prefix', 'WEB'),
        paypal_txn_id=txn_id,
        paypal_payer_id=payer_id,
        amount=Decimal(amount_raw) if amount_raw else None,
        currency=currency or expected_currency,
        metadata={'receiver_email': receiver_email, 'raw_payment_status': payment_status, 'billing': billing, 'period_days': period_days},
        valid_until=valid_until,
    )

    # Email on first creation; also allow re-send when an existing code has no sent marker? keep simple: send on create.
    if created:
        EmailService.send_web_unlock_code(
            payer_email,
            unlock.code,
            app_name=app.get('name', app_key),
            app_url=app.get('app_url', ''),
        )
    return HttpResponse('OK', status=200)


@api_view(['POST'])
@permission_classes([AllowAny])
def verify_web_unlock_code(request):
    """Verify a server-issued unlock code for an app. Does not consume the code."""
    app_key = (request.data.get('app_key') or '').strip()
    code = (request.data.get('code') or '').strip().upper()
    if not app_key or not code:
        return Response({'status': 'error', 'message': 'app_key and code are required'}, status=status.HTTP_400_BAD_REQUEST)
    if not _get_web_unlock_app(app_key):
        return Response({'status': 'error', 'message': 'Unknown app'}, status=status.HTTP_400_BAD_REQUEST)
    unlock = WebUnlockCode.objects.filter(app_key=app_key, code=code, status='active').first()
    if not unlock:
        return Response({'status': 'error', 'message': 'Invalid unlock code'}, status=status.HTTP_404_NOT_FOUND)
    if not unlock.is_currently_valid():
        return Response({'status': 'error', 'message': 'This unlock code has expired. Please renew your subscription.'}, status=status.HTTP_402_PAYMENT_REQUIRED)
    return Response({'status': 'success', 'data': {
        'valid': True,
        'app_key': app_key,
        'valid_until': unlock.valid_until.isoformat() if unlock.valid_until else None,
        'token': make_unlock_token(app_key, unlock.code),
        'storage_key': app.get('storage_key'),
    }})


@api_view(['POST'])
@permission_classes([AllowAny])
def issue_web_unlock_code(request):
    """
    Manual/admin fallback to issue and email a code.
    Protected by WEB_UNLOCK_ADMIN_SECRET (header X-Unlock-Secret or body.secret).
    """
    secret = request.headers.get('X-Unlock-Secret') or request.data.get('secret') or ''
    expected = getattr(django_settings, 'WEB_UNLOCK_ADMIN_SECRET', '')
    if not expected or secret != expected:
        return Response({'status': 'error', 'message': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    app_key = (request.data.get('app_key') or '').strip()
    email = (request.data.get('email') or '').strip().lower()
    paypal_txn_id = (request.data.get('paypal_txn_id') or '').strip() or None
    amount = request.data.get('amount')
    app = _get_web_unlock_app(app_key)
    if not app or not email:
        return Response({'status': 'error', 'message': 'app_key and valid email are required'}, status=status.HTTP_400_BAD_REQUEST)

    period_days = int(app.get('period_days') or 31)
    billing = (app.get('billing') or 'monthly').lower()
    valid_until = timezone.now() + timedelta(days=period_days) if billing in ('monthly', 'subscription', 'recurring') else None
    unlock, created = WebUnlockCode.create_for_payment(
        app_key=app_key,
        email=email,
        prefix=app.get('code_prefix', 'WEB'),
        paypal_txn_id=paypal_txn_id,
        amount=Decimal(str(amount)) if amount else None,
        currency=app.get('currency', 'USD'),
        metadata={'issued_manually': True, 'billing': billing, 'period_days': period_days},
        valid_until=valid_until,
    )
    sent, msg = EmailService.send_web_unlock_code(email, unlock.code, app_name=app.get('name', app_key), app_url=app.get('app_url', ''))
    return Response({'status': 'success', 'data': {'code': unlock.code, 'created': created, 'email_sent': sent, 'email_message': msg}})


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def web_unlock_config(request, app_key):
    """Public config for a configured GitHub/web app (no secrets)."""
    app = get_app_config(app_key)
    if not app:
        return Response({'status': 'error', 'message': 'Unknown app'}, status=status.HTTP_404_NOT_FOUND)
    public = {k: v for k, v in app.items() if k not in ('receivers',)}
    return Response({'status': 'success', 'data': public})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def redeem_web_unlock(request):
    """Exchange a signed unlock token from the shared pay page for browser-local access."""
    app_key = (request.data.get('app_key') or '').strip()
    token = (request.data.get('token') or '').strip()
    data = load_unlock_token(token)
    if not data or data.get('app_key') != app_key:
        return Response({'status': 'error', 'message': 'Invalid or expired unlock link'}, status=status.HTTP_400_BAD_REQUEST)
    app = get_app_config(app_key)
    if not app:
        return Response({'status': 'error', 'message': 'Unknown app'}, status=status.HTTP_404_NOT_FOUND)
    unlock = WebUnlockCode.objects.filter(app_key=app_key, code=data.get('code'), status='active').first()
    if not unlock or not unlock.is_currently_valid():
        return Response({'status': 'error', 'message': 'This unlock code has expired. Please renew your subscription.'}, status=status.HTTP_402_PAYMENT_REQUIRED)
    return Response({'status': 'success', 'data': {
        'valid': True,
        'app_key': app_key,
        'storage_key': app.get('storage_key'),
        'valid_until': unlock.valid_until.isoformat() if unlock.valid_until else None,
    }})


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def web_unlock_pay_page(request):
    """One shared PayPal subscription + unlock-code page for all configured apps."""
    app_key = (request.GET.get('app') or '').strip()
    apps = get_app_configs()
    app = apps.get(app_key)
    if not app and len(apps) == 1:
        app_key, app = next(iter(apps.items()))
    if not app:
        return HttpResponse('Unknown app. Add ?app=<app_key> or configure WEB_UNLOCK_APPS on the backend.', status=400)
    return render(request, 'web/pay.html', {'app': app})


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def web_unlock_gate_js(request):
    """One shared gate script for any static/GitHub Pages app.

    Usage in the app's index.html (before Flutter/app bootstrap):
      <script src="https://api.mywaitime.com/family-api/web/gate.js"
              data-app="myapp"
              data-pay="https://api.mywaitime.com/family-api/web/pay.html?app=myapp"></script>
    """
    api_base = request.build_absolute_uri('/family-api').rstrip('/')
    js = r"""(function () {
  var script = document.currentScript;
  var app = (script && script.getAttribute('data-app')) || '';
  var pay = (script && script.getAttribute('data-pay')) || '';
  if (!app || !pay) return;
  var storageKey = (script && script.getAttribute('data-storage-key')) || ('web_unlock_paid_v1_' + app);
  var maxDemo = parseInt((script && script.getAttribute('data-max-demo')) || '3', 10);
  var apiBase = '__API_BASE__';
  var sep = pay.indexOf('?') === -1 ? '?' : '&';
  function goPay(reason) {
    location.replace(pay + sep + reason + '&app=' + encodeURIComponent(app));
  }
  function allow() {
    try { localStorage.setItem('flutter.web_paid', 'true'); } catch (e) {}
  }
  function redeem(token) {
    fetch(apiBase + '/web/unlock/redeem/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ app_key: app, token: token })
    }).then(function (r) { return r.json().catch(function () { return {}; }).then(function (b) { return { ok: r.ok, b: b }; }); })
      .then(function (res) {
        var d = (res.b && res.b.data) || {};
        if (res.ok && res.b && res.b.status === 'success') {
          try {
            localStorage.setItem(storageKey, '1');
            localStorage.setItem('flutter.web_paid', 'true');
            if (d.valid_until) localStorage.setItem('flutter.web_paid_until', d.valid_until);
            else localStorage.removeItem('flutter.web_paid_until');
          } catch (e) {}
          var url = new URL(location.href);
          url.searchParams.delete('fbk_unlock');
          history.replaceState({}, '', url.toString());
          location.reload();
        } else {
          goPay((res.b && res.b.message && res.b.message.indexOf('expired') !== -1) ? 'expired=1' : 'paid=1');
        }
      }).catch(function () { goPay('paid=1'); });
    return true;
  }
  try {
    var params = new URLSearchParams(location.search);
    var token = params.get('fbk_unlock');
    if (token) return redeem(token);
    if (localStorage.getItem(storageKey) === '1') {
      var until = localStorage.getItem('flutter.web_paid_until');
      var expired = until && (Date.parse(until) || 0) < Date.now();
      if (!expired) { allow(); return; }
      localStorage.removeItem('flutter.web_paid');
      return goPay('expired=1');
    }
    localStorage.removeItem('flutter.web_paid');
    var uses = parseInt(localStorage.getItem('flutter.demo_login_uses') || '0', 10) || 0;
    if (uses < maxDemo) return;
  } catch (e) {}
  goPay('demo=used');
})();"""
    js = js.replace('__API_BASE__', api_base)
    return HttpResponse(js, content_type='application/javascript; charset=utf-8')


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        display_name = f"{user.first_name} {user.last_name}".strip() or user.username
        if not FamilyMember.objects.filter(user=user, relation='Self').exists():
            FamilyMember.objects.create(
                user=user,
                name=display_name,
                relation='Self',
                email=user.email or '',
                role='admin',
                can_view_all=True,
                is_admin=True,
                is_registered=True,
                created_at=timezone.now(),
                updated_at=timezone.now(),
            )
        if not FamilyChain.objects.filter(owner_admin_user=user, status='active').exists():
            chain = FamilyChain.objects.create(
                owner_admin_user=user,
                name=f"{display_name}'s Family",
                status='active',
            )
            assign_chain_to_user_records(user, chain)
        refresh = RefreshToken.for_user(user)
        return Response({
            'status': 'success',
            'data': {
                'user': UserSerializer(user).data,
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            }
        }, status=status.HTTP_201_CREATED)
    return Response({
        'status': 'error',
        'message': 'Validation failed',
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    username = request.data.get('username')
    email = request.data.get('email')
    password = request.data.get('password')

    if (not username and not email) or not password:
        return Response({
            'status': 'error',
            'message': 'Username/email and password required'
        }, status=status.HTTP_400_BAD_REQUEST)

    user = try_login(username=username, email=email, password=password)
    if user:
        refresh = RefreshToken.for_user(user)
        return Response({
            'status': 'success',
            'data': {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': UserSerializer(user).data,
            }
        })
    return Response({
        'status': 'error',
        'message': 'Invalid credentials'
    }, status=status.HTTP_401_UNAUTHORIZED)


@api_view(['POST'])
@permission_classes([AllowAny])
def forgot_password(request):
    """Request a password reset code by email (always returns generic success)."""
    email = (request.data.get('email') or '').strip().lower()
    if not email:
        return Response({
            'status': 'error',
            'message': 'Email is required',
        }, status=status.HTTP_400_BAD_REQUEST)

    generic_success = {
        'status': 'success',
        'message': 'If an account exists for that email, a reset code was sent.',
    }

    try:
        user = User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        return Response(generic_success)

    reset = PasswordResetCode.create_for_user(user)
    recipient_name = user.first_name or user.username or 'User'
    success, message = EmailService.send_password_reset_email(
        user.email,
        recipient_name,
        reset.code,
    )
    if not success:
        return Response({
            'status': 'error',
            'message': 'Could not send reset email. Try again later.',
        }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    return Response(generic_success)


@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    """Confirm password reset with email, 6-digit code, and new password."""
    email = (request.data.get('email') or '').strip().lower()
    code = (request.data.get('code') or '').strip()
    new_password = request.data.get('new_password') or request.data.get('password')

    if not email or not code or not new_password:
        return Response({
            'status': 'error',
            'message': 'Email, reset code, and new password are required',
        }, status=status.HTTP_400_BAD_REQUEST)

    if len(new_password) < 8:
        return Response({
            'status': 'error',
            'message': 'Password must be at least 8 characters',
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        user = User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        return Response({
            'status': 'error',
            'message': 'Invalid reset code or email',
        }, status=status.HTTP_400_BAD_REQUEST)

    reset = PasswordResetCode.objects.filter(
        user=user,
        code=code,
        used=False,
    ).order_by('-created_at').first()

    if reset is None or not reset.is_valid():
        return Response({
            'status': 'error',
            'message': 'Invalid or expired reset code',
        }, status=status.HTTP_400_BAD_REQUEST)

    user.set_password(new_password)
    user.save(update_fields=['password'])
    reset.used = True
    reset.save(update_fields=['used'])
    PasswordResetCode.objects.filter(user=user, used=False).update(used=True)

    return Response({
        'status': 'success',
        'message': 'Password updated. You can sign in with your new password.',
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def refresh_token(request):
    refresh_token = request.data.get('refresh')
    if not refresh_token:
        return Response({'error': 'Refresh token required'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        refresh = RefreshToken(refresh_token)
        new_access = str(refresh.access_token)
        payload = {'access': new_access}
        try:
            payload['refresh'] = str(refresh)
        except Exception:
            pass
        return Response(payload)
    except Exception:
        return Response({'error': 'Invalid refresh token'}, status=status.HTTP_401_UNAUTHORIZED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    chain = get_user_chain(request.user)
    payload = UserSerializer(request.user).data
    payload['chain_configured'] = chain is not None
    if chain is not None:
        payload['chain_id'] = chain.id
        payload['chain_name'] = chain.name
    fm = FamilyMember.objects.filter(user=request.user, relation='Self').first()
    if fm is None:
        fm = FamilyMember.objects.filter(user=request.user).order_by('created_at').first()
    if fm is not None:
        payload['family_member_id'] = fm.id
        payload['familyMemberId'] = fm.id
    return Response({
        'status': 'success',
        'data': payload,
    })


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_my_account(request):
    """Delete the authenticated user and related bookkeeping data."""
    user = request.user
    user.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def chains(request):
    """List or create the authenticated user's family chain."""
    if request.method == 'GET':
        chain = get_user_chain(request.user)
        if chain is None:
            return Response({'count': 0, 'results': []})
        data = FamilyChainSerializer(chain).data
        return Response({'count': 1, 'results': [data]})

    existing = get_user_chain(request.user)
    if existing is not None:
        return Response(
            {
                'status': 'error',
                'message': 'Family chain already exists',
                'data': FamilyChainSerializer(existing).data,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    name = (request.data.get('name') or '').strip() or 'My Family'
    chain = FamilyChain.objects.create(
        name=name,
        owner_admin_user=request.user,
        status='active',
    )
    assign_chain_to_user_records(request.user, chain)
    return Response(FamilyChainSerializer(chain).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def chain_status(request):
    chain = get_user_chain(request.user)
    return Response({
        'configured': chain is not None,
        'chain': FamilyChainSerializer(chain).data if chain is not None else None,
    })


@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def chain_detail(request, pk):
    chain = FamilyChain.objects.filter(
        pk=pk,
        owner_admin_user=request.user,
        status='active',
    ).first()
    if chain is None:
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response(FamilyChainSerializer(chain).data)

    name = (request.data.get('name') or '').strip()
    if not name:
        return Response(
            {'name': ['This field is required.']},
            status=status.HTTP_400_BAD_REQUEST,
        )
    chain.name = name
    chain.save(update_fields=['name', 'updated_at'])
    return Response(FamilyChainSerializer(chain).data)


def get_family_member_id(request, data=None):
    data = data or request.data
    return data.get('familyMemberId') or data.get('family_member_id') or data.get('family_member')


def _model_has_chain_field(model):
    return any(f.name == 'family_chain_id' for f in model._meta.get_fields())


def _chain_scoped_transaction_queryset(view, model):
    chain = require_user_chain(view.request.user)
    qs = model.objects.filter(family_member__user=view.request.user)
    if _model_has_chain_field(model):
        qs = qs.filter(family_chain_id=chain.id)
    fm_id = (
        view.request.query_params.get('familyMemberId')
        or view.request.query_params.get('family_member_id')
    )
    if fm_id:
        qs = qs.filter(family_member_id=fm_id)
    return qs


def _chain_scoped_transaction_detail_queryset(view, model):
    chain = require_user_chain(view.request.user)
    qs = model.objects.filter(family_member__user=view.request.user)
    if _model_has_chain_field(model):
        qs = qs.filter(family_chain_id=chain.id)
    return qs


def _perform_chain_scoped_create(view, serializer):
    chain = require_user_chain(view.request.user)
    fm_id = get_family_member_id(view.request)
    family_member = FamilyMember.objects.get(
        id=fm_id,
        user=view.request.user,
        family_chain_id=chain.id,
    )
    now = timezone.now()
    save_kwargs = {
        'family_member': family_member,
        'created_at': now,
        'updated_at': now,
    }
    if _model_has_chain_field(serializer.Meta.model):
        save_kwargs['family_chain_id'] = chain.id
    serializer.save(**save_kwargs)


class FamilyMemberListCreateView(generics.ListCreateAPIView):
    serializer_class = FamilyMemberSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        chain = require_user_chain(self.request.user)
        return FamilyMember.objects.filter(
            user=self.request.user,
            family_chain_id=chain.id,
        )

    def perform_create(self, serializer):
        chain = require_user_chain(self.request.user)
        serializer.save(user=self.request.user, family_chain_id=chain.id)


class FamilyMemberDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FamilyMemberSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        chain = require_user_chain(self.request.user)
        return FamilyMember.objects.filter(
            user=self.request.user,
            family_chain_id=chain.id,
        )


class ExpenseListCreateView(generics.ListCreateAPIView):
    serializer_class = ExpenseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_queryset(self, Expense)

    def perform_create(self, serializer):
        _perform_chain_scoped_create(self, serializer)


class ExpenseDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ExpenseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_detail_queryset(self, Expense)


class MileListCreateView(generics.ListCreateAPIView):
    serializer_class = MileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_queryset(self, Mile)

    def perform_create(self, serializer):
        _perform_chain_scoped_create(self, serializer)


class MileDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_detail_queryset(self, Mile)


class HourListCreateView(generics.ListCreateAPIView):
    serializer_class = HourSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_queryset(self, Hour)

    def perform_create(self, serializer):
        _perform_chain_scoped_create(self, serializer)


class HourDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = HourSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_detail_queryset(self, Hour)


class IncomeListCreateView(generics.ListCreateAPIView):
    serializer_class = IncomeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_queryset(self, Income)

    def perform_create(self, serializer):
        _perform_chain_scoped_create(self, serializer)


class IncomeDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = IncomeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_detail_queryset(self, Income)


class DeductionListCreateView(generics.ListCreateAPIView):
    serializer_class = DeductionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_queryset(self, Deduction)

    def perform_create(self, serializer):
        _perform_chain_scoped_create(self, serializer)


class DeductionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = DeductionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_detail_queryset(self, Deduction)


class DepreciationListCreateView(generics.ListCreateAPIView):
    serializer_class = DepreciationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_queryset(self, Depreciation)

    def perform_create(self, serializer):
        _perform_chain_scoped_create(self, serializer)


class DepreciationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = DepreciationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _chain_scoped_transaction_detail_queryset(self, Depreciation)


def _member_statistics_queryset(family_member):
    return {
        'familyMemberId': family_member.id,
        'familyMemberName': family_member.name,
        'totalExpenses': float(
            Expense.objects.filter(family_member=family_member).aggregate(total=Sum('amount'))['total'] or 0
        ),
        'totalMiles': float(
            Mile.objects.filter(family_member=family_member).aggregate(total=Sum('miles'))['total'] or 0
        ),
        'totalHours': float(
            Hour.objects.filter(family_member=family_member).aggregate(total=Sum('hours'))['total'] or 0
        ),
        'totalIncome': float(
            Income.objects.filter(family_member=family_member).aggregate(total=Sum('amount'))['total'] or 0
        ),
        'totalDeductions': float(
            Deduction.objects.filter(family_member=family_member).aggregate(total=Sum('amount'))['total'] or 0
        ),
        'totalDepreciation': float(
            Depreciation.objects.filter(family_member=family_member).aggregate(
                total=Sum('current_year_depreciation')
            )['total'] or 0
        ),
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def statistics(request):
    fm_id = request.query_params.get('familyMemberId') or request.query_params.get('family_member_id')
    members = FamilyMember.objects.filter(user=request.user)
    if not members.exists():
        return Response({'error': 'No family members found'}, status=status.HTTP_404_NOT_FOUND)

    if fm_id:
        try:
            family_member = members.get(id=fm_id)
        except FamilyMember.DoesNotExist:
            return Response({'error': 'Family member not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response(_member_statistics_queryset(family_member))

    combined = {
        'totalExpenses': 0.0,
        'totalMiles': 0.0,
        'totalHours': 0.0,
        'totalIncome': 0.0,
        'totalDeductions': 0.0,
        'totalDepreciation': 0.0,
        'familyMemberCount': members.count(),
        'byMember': [],
    }
    for member in members:
        stats = _member_statistics_queryset(member)
        combined['byMember'].append(stats)
        for key in (
            'totalExpenses', 'totalMiles', 'totalHours',
            'totalIncome', 'totalDeductions', 'totalDepreciation',
        ):
            combined[key] += stats[key]
    return Response(combined)


def categorize_expense_for_tax(description, amount):
    description_lower = description.lower()
    business_keywords = ['office', 'supplies', 'computer', 'software', 'internet', 'phone', 'travel', 'meeting', 'client', 'business']
    if any(keyword in description_lower for keyword in business_keywords):
        return {'category': 'Business Expense', 'tax_deductible': True, 'confidence': 0.85, 'suggested_form': 'Schedule C'}
    medical_keywords = ['doctor', 'hospital', 'medicine', 'pharmacy', 'medical', 'health', 'dental', 'vision', 'prescription']
    if any(keyword in description_lower for keyword in medical_keywords):
        return {'category': 'Medical Expense', 'tax_deductible': amount > 0.075, 'confidence': 0.90, 'suggested_form': 'Schedule A'}
    education_keywords = ['school', 'tuition', 'education', 'college', 'university', 'books', 'student', 'learning']
    if any(keyword in description_lower for keyword in education_keywords):
        return {'category': 'Education Expense', 'tax_deductible': True, 'confidence': 0.80, 'suggested_form': 'Form 8863'}
    charity_keywords = ['donation', 'charity', 'church', 'nonprofit', 'foundation', 'relief', 'help']
    if any(keyword in description_lower for keyword in charity_keywords):
        return {'category': 'Charitable Contribution', 'tax_deductible': True, 'confidence': 0.85, 'suggested_form': 'Schedule A'}
    home_office_keywords = ['home office', 'office supplies', 'utilities', 'rent', 'mortgage']
    if any(keyword in description_lower for keyword in home_office_keywords):
        return {'category': 'Home Office Expense', 'tax_deductible': True, 'confidence': 0.75, 'suggested_form': 'Form 8829'}
    return {'category': 'Personal Expense', 'tax_deductible': False, 'confidence': 0.50, 'suggested_form': 'Not applicable'}


class ExportTransactionsView(APIView):
    """File download — use query param export_format (not format; DRF reserves format)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        format_type = request.query_params.get('export_format', 'excel')
        try:
            year = int(request.query_params.get('year', datetime.now().year))
        except (TypeError, ValueError):
            year = datetime.now().year
        family_members = FamilyMember.objects.filter(user=request.user)
        export_data = []
        columns = [
            'Date', 'Family Member', 'Type', 'Description', 'Amount',
            'Tax Category', 'Tax Deductible', 'Confidence', 'Suggested Form',
        ]

        for member in family_members:
            for expense in Expense.objects.filter(family_member=member, created_at__year=year):
                tax_info = categorize_expense_for_tax(expense.description, float(expense.amount))
                export_data.append({
                    'Date': expense.created_at.strftime('%Y-%m-%d'), 'Family Member': member.name,
                    'Type': 'Expense', 'Description': expense.description, 'Amount': float(expense.amount),
                    'Tax Category': tax_info['category'], 'Tax Deductible': tax_info['tax_deductible'],
                    'Confidence': tax_info['confidence'], 'Suggested Form': tax_info['suggested_form']
                })
            for mile in Mile.objects.filter(family_member=member, created_at__year=year):
                export_data.append({
                    'Date': mile.created_at.strftime('%Y-%m-%d'), 'Family Member': member.name,
                    'Type': 'Mile', 'Description': mile.description, 'Amount': float(mile.miles),
                    'Tax Category': 'Business Mileage', 'Tax Deductible': True, 'Confidence': 0.90,
                    'Suggested Form': 'Schedule C'
                })
            for hour in Hour.objects.filter(family_member=member, created_at__year=year):
                export_data.append({
                    'Date': hour.created_at.strftime('%Y-%m-%d'), 'Family Member': member.name,
                    'Type': 'Hour', 'Description': hour.description, 'Amount': float(hour.hours),
                    'Tax Category': 'Work Hours', 'Tax Deductible': False, 'Confidence': 0.70,
                    'Suggested Form': 'Not applicable'
                })
            for income in Income.objects.filter(family_member=member, created_at__year=year):
                export_data.append({
                    'Date': income.created_at.strftime('%Y-%m-%d'), 'Family Member': member.name,
                    'Type': 'Income', 'Description': income.description, 'Amount': float(income.amount),
                    'Tax Category': 'Income', 'Tax Deductible': False, 'Confidence': 1.0,
                    'Suggested Form': 'Schedule 1'
                })
            for deduction in Deduction.objects.filter(family_member=member, created_at__year=year):
                export_data.append({
                    'Date': deduction.created_at.strftime('%Y-%m-%d'), 'Family Member': member.name,
                    'Type': 'Deduction', 'Description': deduction.description, 'Amount': float(deduction.amount),
                    'Tax Category': deduction.category, 'Tax Deductible': True, 'Confidence': 0.95,
                    'Suggested Form': 'Schedule A'
                })
            for dep in Depreciation.objects.filter(family_member=member, created_at__year=year):
                export_data.append({
                    'Date': dep.created_at.strftime('%Y-%m-%d'), 'Family Member': member.name,
                    'Type': 'Depreciation', 'Description': dep.asset_name,
                    'Amount': float(dep.current_year_depreciation),
                    'Tax Category': 'Depreciation', 'Tax Deductible': True, 'Confidence': 0.95,
                    'Suggested Form': 'Form 4562'
                })

        if format_type == 'csv' or not PANDAS_AVAILABLE:
            buffer = StringIO()
            writer = csv.DictWriter(buffer, fieldnames=columns)
            writer.writeheader()
            if export_data:
                writer.writerows(export_data)
            response = HttpResponse(buffer.getvalue(), content_type='text/csv; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="family_transactions_{year}.csv"'
            return response

        df = pd.DataFrame(export_data)
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Transactions', index=False)
            tax_summary = df.groupby(['Tax Category', 'Tax Deductible']).agg({'Amount': 'sum', 'Confidence': 'mean'}).reset_index()
            tax_summary.to_excel(writer, sheet_name='Tax Summary', index=False)
            member_summary = df.groupby('Family Member').agg({'Amount': 'sum', 'Type': 'count'}).reset_index()
            member_summary.columns = ['Family Member', 'Total Amount', 'Transaction Count']
            member_summary.to_excel(writer, sheet_name='Family Summary', index=False)
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename="family_transactions_{year}.xlsx"'
        return response


export_transactions = ExportTransactionsView.as_view()


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def import_transactions(request):
    if 'file' not in request.FILES:
        return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)
    file = request.FILES['file']
    fm_id = get_family_member_id(request, request.data)
    if not fm_id:
        return Response({'error': 'familyMemberId is required'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        family_member = FamilyMember.objects.get(id=fm_id, user=request.user)
    except FamilyMember.DoesNotExist:
        return Response({'error': 'Family member not found'}, status=status.HTTP_404_NOT_FOUND)

    rows = []
    try:
        if file.name.lower().endswith('.csv'):
            decoded = file.read().decode('utf-8-sig')
            reader = csv.DictReader(StringIO(decoded))
            rows = list(reader)
        elif PANDAS_AVAILABLE:
            df = pd.read_excel(file)
            rows = df.to_dict(orient='records')
        else:
            return Response(
                {'error': 'Excel import requires pandas/openpyxl on server; use CSV format'},
                status=status.HTTP_400_BAD_REQUEST,
            )
    except Exception as exc:
        return Response({'error': f'Cannot process file: {exc}'}, status=status.HTTP_400_BAD_REQUEST)

    required_columns = ['Date', 'Description', 'Amount', 'Type']
    if rows:
        missing = [c for c in required_columns if c not in rows[0]]
        if missing:
            return Response({'error': f'Missing columns: {", ".join(missing)}'}, status=status.HTTP_400_BAD_REQUEST)

    imported_count = 0
    errors = []
    now = timezone.now()
    for index, row in enumerate(rows):
        try:
            raw_date = row['Date']
            if isinstance(raw_date, str):
                date = datetime.strptime(raw_date[:10], '%Y-%m-%d')
            else:
                date = raw_date
            t = str(row['Type']).lower()
            description = row['Description']
            amount = float(row['Amount'])
            common = {'family_member': family_member, 'created_at': date, 'updated_at': now}
            if t == 'expense':
                Expense.objects.create(description=description, amount=amount, category='Other', date=date, **common)
                imported_count += 1
            elif t == 'mile':
                Mile.objects.create(description=description, miles=amount, purpose='Other', date=date, **common)
                imported_count += 1
            elif t == 'hour':
                Hour.objects.create(description=description, hours=amount, activity='Other', date=date, **common)
                imported_count += 1
            elif t == 'income':
                Income.objects.create(description=description, amount=amount, source='Other', date=date, **common)
                imported_count += 1
            elif t == 'deduction':
                Deduction.objects.create(description=description, amount=amount, category='Other', date=date, **common)
                imported_count += 1
        except Exception as e:
            errors.append(f'Row {index + 1}: {str(e)}')

    return Response({'message': f'Imported {imported_count} transactions', 'imported': imported_count, 'errors': errors[:10]})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def tax_report(request):
    year = request.query_params.get('year', datetime.now().year)
    family_members = FamilyMember.objects.filter(user=request.user)
    tax_data = {'year': year, 'total_deductible': 0, 'categories': {}, 'recommendations': [], 'forms_needed': set()}

    for member in family_members:
        for expense in Expense.objects.filter(family_member=member, created_at__year=year):
            tax_info = categorize_expense_for_tax(expense.description, float(expense.amount))
            cat = tax_info['category']
            if cat not in tax_data['categories']:
                tax_data['categories'][cat] = {'total': 0, 'count': 0, 'deductible': 0, 'confidence': 0}
            tax_data['categories'][cat]['total'] += float(expense.amount)
            tax_data['categories'][cat]['count'] += 1
            tax_data['categories'][cat]['confidence'] += tax_info['confidence']
            if tax_info['tax_deductible']:
                tax_data['categories'][cat]['deductible'] += float(expense.amount)
                tax_data['total_deductible'] += float(expense.amount)
                tax_data['forms_needed'].add(tax_info['suggested_form'])

    for cat in tax_data['categories']:
        if tax_data['categories'][cat]['count'] > 0:
            tax_data['categories'][cat]['confidence'] /= tax_data['categories'][cat]['count']

    if tax_data['total_deductible'] > 0:
        tax_data['recommendations'].append(f"Total potential tax deductions: ${tax_data['total_deductible']:,.2f}")
    if 'Medical Expense' in tax_data['categories']:
        m = tax_data['categories']['Medical Expense']['deductible']
        if m > 0:
            tax_data['recommendations'].append(f"Medical expenses: ${m:,.2f} (may be deductible if > 7.5% of AGI)")
    if 'Business Expense' in tax_data['categories']:
        b = tax_data['categories']['Business Expense']['deductible']
        if b > 0:
            tax_data['recommendations'].append(f"Business expenses: ${b:,.2f} (Schedule C required)")
    tax_data['forms_needed'] = list(tax_data['forms_needed'])
    return Response(tax_data)


# Email Endpoints
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_family_report(request):
    try:
        data = request.data
        recipient_email = data.get('recipient_email')
        recipient_name = data.get('recipient_name')
        fm_id = data.get('familyMemberId') or data.get('family_member_id')
        report_type = data.get('report_type', 'monthly')
        if not all([recipient_email, recipient_name, fm_id]):
            return Response({'error': 'recipient_email, recipient_name, and familyMemberId required'}, status=status.HTTP_400_BAD_REQUEST)
        family_member = FamilyMember.objects.get(id=fm_id, user=request.user)
        expenses = Expense.objects.filter(family_member=family_member)
        miles = Mile.objects.filter(family_member=family_member)
        hours = Hour.objects.filter(family_member=family_member)
        incomes = Income.objects.filter(family_member=family_member)
        deductions = Deduction.objects.filter(family_member=family_member)
        report_data = {
            'summary': {
                'totalExpenses': float(expenses.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalMiles': float(miles.aggregate(Sum('miles'))['miles__sum'] or 0),
                'totalHours': float(hours.aggregate(Sum('hours'))['hours__sum'] or 0),
                'totalIncome': float(incomes.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalDeductions': float(deductions.aggregate(Sum('amount'))['amount__sum'] or 0),
            },
            'expenses': [{'description': e.description, 'amount': float(e.amount), 'created_at': e.created_at.isoformat()} for e in expenses[:10]]
        }
        success, message = EmailService.send_family_report(recipient_email, recipient_name, family_member.name, report_data, report_type)
        return Response({'message': message} if success else {'error': message}, status=status.HTTP_200_OK if success else status.HTTP_500_INTERNAL_SERVER_ERROR)
    except FamilyMember.DoesNotExist:
        return Response({'error': 'Family member not found'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_welcome_email(request):
    try:
        data = request.data
        recipient_email = data.get('recipient_email')
        recipient_name = data.get('recipient_name')
        if not all([recipient_email, recipient_name]):
            return Response({'error': 'recipient_email and recipient_name required'}, status=status.HTTP_400_BAD_REQUEST)
        success, message = EmailService.send_welcome_email(recipient_email, recipient_name)
        return Response({'message': message} if success else {'error': message}, status=status.HTTP_200_OK if success else status.HTTP_500_INTERNAL_SERVER_ERROR)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_monthly_summary(request):
    try:
        data = request.data
        fm_id = data.get('familyMemberId') or data.get('family_member_id')
        if not fm_id:
            return Response({'error': 'familyMemberId required'}, status=status.HTTP_400_BAD_REQUEST)
        family_member = FamilyMember.objects.get(id=fm_id, user=request.user)
        members_with_email = FamilyMember.objects.filter(user=request.user).exclude(Q(email__isnull=True) | Q(email=''))
        if not members_with_email.exists():
            return Response({'error': 'No family members with email'}, status=status.HTTP_400_BAD_REQUEST)
        expenses = Expense.objects.filter(family_member=family_member)
        miles = Mile.objects.filter(family_member=family_member)
        hours = Hour.objects.filter(family_member=family_member)
        summary_data = {
            'total_expenses': float(expenses.aggregate(Sum('amount'))['amount__sum'] or 0),
            'total_miles': float(miles.aggregate(Sum('miles'))['miles__sum'] or 0),
            'total_hours': float(hours.aggregate(Sum('hours'))['hours__sum'] or 0),
        }
        results = []
        for m in members_with_email:
            success, message = EmailService.send_monthly_summary(m.email, m.name, family_member.name, summary_data)
            results.append({'email': m.email, 'name': m.name, 'success': success, 'message': message})
        return Response({'message': 'Monthly summary processed', 'results': results})
    except FamilyMember.DoesNotExist:
        return Response({'error': 'Family member not found'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def test_email(request):
    try:
        test_email = request.data.get('test_email')
        if not test_email:
            return Response({'error': 'test_email required'}, status=status.HTTP_400_BAD_REQUEST)
        success, message = EmailService.send_welcome_email(test_email, 'Test User')
        return Response({'message': f'Test email sent to {test_email}'} if success else {'error': f'Failed: {message}'}, status=status.HTTP_200_OK if success else status.HTTP_500_INTERNAL_SERVER_ERROR)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Multi-User Family System Endpoints
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_family_member(request):
    try:
        family_members = FamilyMember.objects.filter(user=request.user)
        if not family_members.exists():
            return Response({'error': 'Family member profile not found'}, status=status.HTTP_404_NOT_FOUND)
        fm = family_members.filter(relation='Self').first() or family_members.first()
        return Response(FamilyMemberSerializer(fm).data)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_all_family_data(request):
    try:
        user_members = FamilyMember.objects.filter(user=request.user)
        if not user_members.exists():
            return Response({'error': 'No family member profile'}, status=status.HTTP_404_NOT_FOUND)
        admin_member = user_members.filter(relation='Self').first() or user_members.first()
        if not admin_member.can_view_all:
            return Response({'error': 'Access denied. Admin privileges required.'}, status=status.HTTP_403_FORBIDDEN)
        all_members = FamilyMember.objects.filter(user=request.user)
        all_expenses = Expense.objects.filter(family_member__in=all_members)
        all_miles = Mile.objects.filter(family_member__in=all_members)
        all_hours = Hour.objects.filter(family_member__in=all_members)
        all_incomes = Income.objects.filter(family_member__in=all_members)
        all_deductions = Deduction.objects.filter(family_member__in=all_members)
        all_depreciations = Depreciation.objects.filter(family_member__in=all_members)

        individual_stats = []
        for member in all_members:
            me = all_expenses.filter(family_member=member)
            mm = all_miles.filter(family_member=member)
            mh = all_hours.filter(family_member=member)
            mi = all_incomes.filter(family_member=member)
            md = all_deductions.filter(family_member=member)
            mdep = all_depreciations.filter(family_member=member)
            individual_stats.append({
                'family_member': FamilyMemberSerializer(member).data,
                'expenses': ExpenseSerializer(me, many=True).data,
                'miles': MileSerializer(mm, many=True).data,
                'hours': HourSerializer(mh, many=True).data,
                'incomes': IncomeSerializer(mi, many=True).data,
                'deductions': DeductionSerializer(md, many=True).data,
                'depreciations': DepreciationSerializer(mdep, many=True).data,
                'statistics': {
                    'totalExpenses': float(me.aggregate(Sum('amount'))['amount__sum'] or 0),
                    'totalMiles': float(mm.aggregate(Sum('miles'))['miles__sum'] or 0),
                    'totalHours': float(mh.aggregate(Sum('hours'))['hours__sum'] or 0),
                    'totalIncome': float(mi.aggregate(Sum('amount'))['amount__sum'] or 0),
                    'totalDeductions': float(md.aggregate(Sum('amount'))['amount__sum'] or 0),
                    'totalDepreciation': float(mdep.aggregate(Sum('current_year_depreciation'))['current_year_depreciation__sum'] or 0),
                }
            })

        return Response({
            'combined_statistics': {
                'totalExpenses': float(all_expenses.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalMiles': float(all_miles.aggregate(Sum('miles'))['miles__sum'] or 0),
                'totalHours': float(all_hours.aggregate(Sum('hours'))['hours__sum'] or 0),
                'totalIncome': float(all_incomes.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalDeductions': float(all_deductions.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalDepreciation': float(all_depreciations.aggregate(Sum('current_year_depreciation'))['current_year_depreciation__sum'] or 0),
                'familyMemberCount': all_members.count(),
            },
            'individualData': individual_stats,
            'allExpenses': ExpenseSerializer(all_expenses, many=True).data,
            'allMiles': MileSerializer(all_miles, many=True).data,
            'allHours': HourSerializer(all_hours, many=True).data,
            'allIncomes': IncomeSerializer(all_incomes, many=True).data,
            'allDeductions': DeductionSerializer(all_deductions, many=True).data,
            'allDepreciations': DepreciationSerializer(all_depreciations, many=True).data,
        })
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_family_member_data(request, member_id):
    try:
        user_members = FamilyMember.objects.filter(user=request.user)
        if not user_members.exists():
            return Response({'error': 'No family member profile'}, status=status.HTTP_404_NOT_FOUND)
        user_fm = user_members.filter(relation='Self').first() or user_members.first()
        target = FamilyMember.objects.get(id=member_id, user=request.user)
        if not user_fm.can_view_all and user_fm.id != target.id:
            return Response({'error': 'Access denied'}, status=status.HTTP_403_FORBIDDEN)
        expenses = Expense.objects.filter(family_member=target)
        miles = Mile.objects.filter(family_member=target)
        hours = Hour.objects.filter(family_member=target)
        incomes = Income.objects.filter(family_member=target)
        deductions = Deduction.objects.filter(family_member=target)
        depreciations = Depreciation.objects.filter(family_member=target)
        return Response({
            'family_member': FamilyMemberSerializer(target).data,
            'expenses': ExpenseSerializer(expenses, many=True).data,
            'miles': MileSerializer(miles, many=True).data,
            'hours': HourSerializer(hours, many=True).data,
            'incomes': IncomeSerializer(incomes, many=True).data,
            'deductions': DeductionSerializer(deductions, many=True).data,
            'depreciations': DepreciationSerializer(depreciations, many=True).data,
            'statistics': {
                'totalExpenses': float(expenses.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalMiles': float(miles.aggregate(Sum('miles'))['miles__sum'] or 0),
                'totalHours': float(hours.aggregate(Sum('hours'))['hours__sum'] or 0),
                'totalIncome': float(incomes.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalDeductions': float(deductions.aggregate(Sum('amount'))['amount__sum'] or 0),
                'totalDepreciation': float(depreciations.aggregate(Sum('current_year_depreciation'))['current_year_depreciation__sum'] or 0),
            }
        })
    except FamilyMember.DoesNotExist:
        return Response({'error': 'Family member not found'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
