from django.urls import path
from . import views

urlpatterns = [
    path('health/', views.health, name='health'),
    # Auth
    path('auth/register/', views.register, name='auth-register'),
    path('auth/login/', views.login, name='auth-login'),
    path('auth/forgot-password/', views.forgot_password, name='auth-forgot-password'),
    path('auth/reset-password/', views.reset_password, name='auth-reset-password'),
    path('auth/refresh/', views.refresh_token, name='auth-refresh'),
    path('auth/profile/', views.user_profile, name='auth-profile'),
    path('auth/user/', views.user_profile, name='auth-user'),
    path('users/me/', views.delete_my_account, name='users-me-delete'),

    # Family chain (household scope for hybrid sync)
    path('chains/', views.chains, name='chains'),
    path('chains/status/', views.chain_status, name='chain-status'),
    path('chains/<int:pk>/', views.chain_detail, name='chain-detail'),

    # Family Members
    path('family-members/', views.FamilyMemberListCreateView.as_view(), name='family-members-list'),
    path('family-members/<int:pk>/', views.FamilyMemberDetailView.as_view(), name='family-members-detail'),

    # Expenses
    path('expenses/', views.ExpenseListCreateView.as_view(), name='expenses-list'),
    path('expenses/<int:pk>/', views.ExpenseDetailView.as_view(), name='expenses-detail'),

    # Miles
    path('miles/', views.MileListCreateView.as_view(), name='miles-list'),
    path('miles/<int:pk>/', views.MileDetailView.as_view(), name='miles-detail'),

    # Hours
    path('hours/', views.HourListCreateView.as_view(), name='hours-list'),
    path('hours/<int:pk>/', views.HourDetailView.as_view(), name='hours-detail'),

    # Incomes
    path('incomes/', views.IncomeListCreateView.as_view(), name='incomes-list'),
    path('incomes/<int:pk>/', views.IncomeDetailView.as_view(), name='incomes-detail'),

    # Deductions
    path('deductions/', views.DeductionListCreateView.as_view(), name='deductions-list'),
    path('deductions/<int:pk>/', views.DeductionDetailView.as_view(), name='deductions-detail'),

    # Depreciations
    path('depreciations/', views.DepreciationListCreateView.as_view(), name='depreciations-list'),
    path('depreciations/<int:pk>/', views.DepreciationDetailView.as_view(), name='depreciations-detail'),

    # Statistics & Reports
    path('statistics/', views.statistics, name='statistics'),
    path('export/', views.ExportTransactionsView.as_view(), name='export-transactions'),
    path('import/', views.import_transactions, name='import-transactions'),
    path('tax-report/', views.tax_report, name='tax-report'),

    # Email
    path('email/family-report/', views.send_family_report, name='send-family-report'),
    path('email/welcome/', views.send_welcome_email, name='send-welcome-email'),
    path('email/monthly-summary/', views.send_monthly_summary, name='send-monthly-summary'),
    path('email/test/', views.test_email, name='test-email'),

    # Multi-User Family
    path('family/user-profile/', views.get_user_family_member, name='get-user-family-member'),
    path('family/all-data/', views.get_all_family_data, name='get-all-family-data'),
    path('family/member-data/<int:member_id>/', views.get_family_member_data, name='get-family-member-data'),

    # Web unlock (shared across apps via app_key; PayPal IPN -> code emailed automatically)
    path('web/paypal-ipn/', views.paypal_web_unlock_ipn, name='web-paypal-ipn'),
    path('web/unlock/verify/', views.verify_web_unlock_code, name='web-unlock-verify'),
    path('web/unlock/issue/', views.issue_web_unlock_code, name='web-unlock-issue'),
    path('web/unlock/redeem/', views.redeem_web_unlock, name='web-unlock-redeem'),
    path('web/config/<str:app_key>/', views.web_unlock_config, name='web-unlock-config'),
    path('web/pay.html', views.web_unlock_pay_page, name='web-unlock-pay-page'),
    path('web/gate.js', views.web_unlock_gate_js, name='web-unlock-gate-js'),
]
