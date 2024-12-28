from django.contrib import admin
from .forms import TwoFactorAdminForm
from ft_transcendence.services import CURRENT
from .models import User

class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'email', 'username','first_name', 'last_name', 'is_staff', 'is_active',
                    'date_joined', 'is_superuser', 'last_login', 'image_url',
                     'location')
    search_fields = ('id', 'email', 'username','first_name', 'last_name', 'is_staff', 'is_active',
                     'date_joined', 'is_superuser', 'last_login',
                     'image_url',  'location')
    readonly_fields = ('id', 'date_joined', 'last_login')
    filter_horizontal = ()
    list_filter = ()
    fieldsets = ()

    def has_delete_permission(self, request, obj=None):
        # Tables of other services point at the user, and this service can't change those.
        return CURRENT is None and super().has_delete_permission(request, obj)

admin.site.register(User, UserAdmin)
admin.site.login_form = TwoFactorAdminForm
