from django.urls import path
from .views import PredictionsView, StatisticsView

urlpatterns = [
   path('statistics', StatisticsView.as_view(), name='statistics'),
   path('statistics/predictions', PredictionsView.as_view(), name='predictions'),
]
