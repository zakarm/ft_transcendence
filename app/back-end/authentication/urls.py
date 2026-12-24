from django.urls import path, re_path
from .views import (RefreshView, SignIn2Fa, SignInView, SocialAuthExchangeView,
                    SocialAuthProvidersView, SocialAuthRedirectView, SignUpView, SignOutView, 
                    VerifyTokenView, Control2Fa)

urlpatterns = [
    path("sign-up", SignUpView.as_view(), name="sign-up"),
    path("sign-in", SignInView.as_view(), name="sign-in"),
    path("sign-out", SignOutView.as_view(), name="sign-out"),
    path("control-2fa", Control2Fa.as_view(), name="control-2fa"),
    path('two-fa', SignIn2Fa.as_view(), name="two-fa"),
    path("refresh", RefreshView.as_view(), name="token_refresh"),
    path('verify', VerifyTokenView.as_view(), name="verify"),
    path("social", SocialAuthProvidersView.as_view(), name="social-providers"),
    re_path(r'^social/(?P<platform>(github|42|google))/redirect$',
            SocialAuthRedirectView.as_view(), name='social-redirect'),
    re_path(r'^social/(?P<platform>(github|42|google))/callback$',
            SocialAuthExchangeView.as_view(), name='social-callback'),

]
